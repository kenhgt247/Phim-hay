"""Sprite animation v2. Optional, validated packs; old images remain compatible."""
from pathlib import Path
from functools import lru_cache
import json, math, hashlib
import numpy as np
from PIL import Image
from scipy.ndimage import uniform_filter1d

ROOT = Path(__file__).resolve().parents[1] / "kho" / "chuyen_dong"
MA = {"Hiền": "hien", "Kẻ lạ": "kela", "Hắc": "kela", "Lan": "lan", "Bố": "bo", "Mẹ": "me",
      "Tuấn": "danem", "Đàn em": "danem", "Tùng": "tung", "Hiền trẻ": "hientre", "Minh": "minh",
      "Thiếu tá Minh": "minh", "Tâm": "tam", "Anh Tâm": "tam", "Ngọc": "ngoc"}

def la_frame(f):
    return isinstance(f, str) and f.startswith("anim_") and Path(f).name == f and f.endswith(".png")

@lru_cache(maxsize=32)
def pack(ten):
    ma = MA.get(ten)
    if not ma: return {}
    try:
        data = json.loads((ROOT / (ma + ".json")).read_text(encoding="utf-8"))
        if data.get("version") != 1: return {}
        return data
    except (OSError, ValueError, AttributeError):
        return {}

@lru_cache(maxsize=64)
def frames(ten, kieu):
    p = pack(ten).get(kieu, {})
    if not isinstance(p, dict): return []
    fs = p.get("frames", [])
    if not isinstance(fs, list) or not fs or not all(la_frame(f) and (ROOT / f).is_file() for f in fs):
        return []
    return fs

NHUN_DI = (0.0, -0.010, 0.0, 0.008, 0.0, -0.010, 0.0, 0.008)  # tiếp đất, hạ, lướt, nâng (tỷ lệ chiều cao)

def chuan_hoa_di(im, ten_file):
    """Căn frame đi bộ: thân người luôn ở giữa khung (không xô tới lui),
    cùng chiều cao, chỉ nhấp nhô nhẹ theo nhịp bước (≤1%)."""
    try: i = int(ten_file.rsplit("_", 1)[1].split(".")[0]) % 8
    except (ValueError, IndexError): return im
    a = np.asarray(im)[..., 3] > 20
    ys, xs = np.nonzero(a)
    if len(ys) == 0: return im
    top, bot = ys.min(), ys.max(); h = bot - top + 1
    band = a[top + int(h * .22): top + int(h * .40)]
    cols = np.nonzero(band.any(0))[0]
    cx = (cols.min() + cols.max()) / 2 if len(cols) else im.width / 2
    H, W = im.height, im.width
    muc_tieu = H * 0.97 * (1 + NHUN_DI[i])
    k = muc_tieu / h
    body = im.crop((0, top, W, bot + 1)).resize((max(1, round(W * k)), max(1, round(h * k))), Image.Resampling.LANCZOS)
    out = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    out.alpha_composite(body, (round(W / 2 - cx * k), H - body.height))
    return out

CHU_KY_DI = 1.10  # giây cho 2 bước (8 frame) = 2 × NHIP_BUOC, khớp TOC_DO_DI để chân không trượt

def frame_di(ten, cu, huong_cu, huong, t, nhip):
    fs = frames(ten, "walk")
    if len(fs) == 8:
        i = int(max(0, t) / CHU_KY_DI * len(fs)) % len(fs)
        return fs[i], huong != pack(ten)["walk"].get("direction", "phải")
    return cu[int(max(0, t) / nhip) % len(cu)], huong != huong_cu

def frame_dung(ten, pose, fallback, t, muc, noi):
    p = pack(ten).get("idle", {})
    fs = frames(ten, "idle")
    if len(fs) != 4 or p.get("pose") != pose: return fallback
    if noi and muc: return fs[min(3, 1 + muc)]
    phase = (t + int(hashlib.sha256(ten.encode()).hexdigest()[:4], 16) / 65535 * 3) % 4.3
    return fs[1] if 3.6 <= phase < 3.76 else fs[0]

def muc_mieng(rms):
    if len(rms) == 0: return np.zeros(1, dtype=np.uint8)
    env = uniform_filter1d(np.asarray(rms, dtype=float), size=3, mode="nearest")
    ref = max(float(np.percentile(env, 90)), 0.04)
    return np.where(env < max(.035, ref*.12), 0, np.where(env < ref*.60, 1, 2)).astype(np.uint8)

def tho(h, t, ten, noi=False):
    phase = (int(hashlib.sha256(ten.encode()).hexdigest()[:4], 16) % 100) / 100 * math.tau
    d = .004 * math.sin(t * 2.1 + phase)
    if noi: d += .0025 * math.sin(t * 5.2 + phase)
    ht = max(1, round(h.height * (1+d)))
    if ht == h.height: return h
    return h.resize((h.width, ht), Image.Resampling.BILINEAR)


# ---------------- uốn hình kiểu Live2D: thở bằng ngực, đầu gật/nghiêng khi nói ----------------
from scipy.ndimage import map_coordinates
_co_the = {}      # id ảnh -> (đỉnh đầu, cổ, hông, tâm đầu x)
_uon = {}

def _do_co_the(h):
    k = id(h)
    if k in _co_the: return _co_the[k]
    a = np.asarray(h)[..., 3] > 30
    H = a.shape[0]
    rong = a.sum(1).astype(np.float32)
    hang = np.nonzero(rong)[0]
    if len(hang) < 10:
        _co_the[k] = None; return None
    top = hang[0]; cao = hang[-1] - top + 1
    dau = rong[top + int(cao * .03): top + int(cao * .10) + 1]
    rong_dau = float(np.median(dau[dau > 0])) if (dau > 0).any() else rong.max() * .3
    co = None
    for y in range(top + int(cao * .08), top + int(cao * .55)):
        if rong[y] > rong_dau * 1.7: co = y; break
    if co is None: co = top + int(cao * .2)
    xs = np.nonzero(a[top + int(cao * .05)])[0]
    cx = float(xs.mean()) if len(xs) else h.width / 2
    hong = min(H - 1, co + int(cao * .35))
    _co_the[k] = (top, co, hong, cx)
    return _co_the[k]

def _smooth(x):
    x = np.clip(x, 0, 1); return x * x * (3 - 2 * x)

def bien_dang(h, t, ten, noi=False):
    """Thở: ngực-vai nâng nhẹ (chân đứng yên). Đầu: khi nói gật/nghiêng nhẹ, khi im đung đưa rất chậm."""
    ct = _do_co_the(h)
    if ct is None: return h
    top, co, hong, cx = ct
    seed = (int(hashlib.sha256(ten.encode()).hexdigest()[:6], 16) % 1000) / 1000 * math.tau
    chu_ky = 2.9 if noi else 3.8
    tho_ = 0.5 - 0.5 * math.cos(t / chu_ky * math.tau + seed)              # 0..1
    if noi: goc = 1.3 * math.sin(t * 3.4 + seed) + 0.6 * math.sin(t * 7.9 + 2 * seed)
    else:   goc = 0.55 * math.sin(t * 0.55 + seed)
    q_tho, q_goc = round(tho_ * 12), round(goc / 0.2)
    k = (id(h), q_tho, q_goc)
    if k in _uon: return _uon[k]
    if len(_uon) > 160: _uon.clear()
    H, W = h.height, h.width; cao = H - top
    R = min(H, hong + 2)                                               # chỉ uốn phần trên hông, chân giữ nguyên
    bien = 0.007 * cao * q_tho / 12                                    # độ nâng ngực (px)
    th = math.radians(q_goc * 0.2)
    yy, xx = np.mgrid[0:R, 0:W].astype(np.float32)
    w_tho = _smooth((hong - yy) / max(1, hong - co))                    # 0 ở hông → 1 từ cổ trở lên
    w_dau = _smooth((co + 0.03 * cao - yy) / (0.06 * cao))             # 1 ở đầu, 0 dưới cổ
    a_ = -th * w_dau
    px, py = xx - cx, yy - co
    sx = (cx + px * np.cos(a_) - py * np.sin(a_)).astype(np.float32)
    sy = (yy + bien * w_tho + (px * np.sin(a_) + py * np.cos(a_)) - py).astype(np.float32)
    src = np.asarray(h)
    tren = src[:R].astype(np.float32); al = tren[..., 3:4] / 255
    pre = np.concatenate([tren[..., :3] * al, tren[..., 3:4]], 2)
    try:
        import cv2
        out = cv2.remap(pre, sx, sy, cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=0)
    except ImportError:
        out = np.stack([map_coordinates(pre[..., c], [sy, sx], order=1, mode="constant", cval=0) for c in range(4)], 2)
    a2 = np.clip(out[..., 3:4], 1e-3, 255) / 255
    rgb = np.where(out[..., 3:4] > 0.5, out[..., :3] / a2, 0)
    tren2 = np.concatenate([np.clip(rgb, 0, 255), np.clip(out[..., 3:4], 0, 255)], 2).astype(np.uint8)
    res = Image.fromarray(np.concatenate([tren2, src[R:]], 0), "RGBA")
    _uon[k] = res
    return res
