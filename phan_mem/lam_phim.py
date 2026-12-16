# -*- coding: utf-8 -*-
"""
LÀM PHIM – xưởng phim hoạt hình đơn giản (bản 1.1)
Cách dùng:   python lam_phim.py du_an/hai_mat/kich_ban/tap1.txt
- Có VieNeu-TTS (pip install vieneu): giọng thật, miệng mấp máy theo giọng.
- Chưa có: ra bản XEM TRƯỚC không tiếng.
Cần: Python 3, Pillow, numpy, scipy, ffmpeg.
"""
import json, os, re, sys, math, subprocess, wave, hashlib, tempfile, argparse, time, unicodedata
from importlib.metadata import version, PackageNotFoundError
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter
from scipy import ndimage
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import am_thanh
import chuyen_dong

THU_MUC = os.path.dirname(os.path.abspath(__file__))
ANH = os.path.join(os.path.dirname(THU_MUC), "mau")

# ====== CÀI ĐẶT ==============================================================
RONG, CAO, FPS = 1280, 720, 25
CHE_DO = {"nhanh": (640, 360, 15), "720p": (1280, 720, 25), "1080p": (1920, 1080, 25)}
MAY_QUAY = {"xa", "toàn", "trung", "cận", "đặc tả", "tiến", "lùi", "trái", "phải"}
HIEU_UNG = {"mưa", "tắt mưa", "rung", "chớp"}
NHAC = {"bí ẩn", "căng thẳng", "ấm áp", "buồn", "tắt"}
BO_NHO_GIONG = Path(os.environ.get("PHIM_CACHE_GIONG", os.path.join(THU_MUC, "_cache_giong")))

# tư thế -> (ảnh ngậm miệng, ảnh mở miệng hoặc None, [cỡ so với dáng đứng]).  "đi" -> [bước A, bước B]
# tư thế dạng {"mat": ảnh} = cảnh cận khuôn mặt (cắt sang cận mặt, nền mờ)
NHAN_VAT = {
    "Hiền": {
        "mac_dinh": "hiền", "huong_di": "phải",
        "hiền": ("hien_hien_ngam.png", "hien_hien_mo.png"),
        "lạnh": ("hien_lanh_ngam.png", "hien_lanh_mo.png"),
        "nghe": ("hien_nghe_ngam.png", "hien_nghe_mo.png"),
        "nghe lạnh": ("hien_nghelanh_ngam.png", "hien_nghelanh_mo.png"),
        "túi": ("hien_tui.png", None),
        "ngồi": ("hien_bang_ngoi_1.png", None, 0.80),
        "ngồi lạnh": ("hien_bang_lanh_5.png", None, 0.80),
        "mặt lạnh": {"mat": "hien_bang_mat_2.png"},
        "mặt giận": {"mat": "hien_bang_mat_3.png"},
        "mặt hiền": {"mat": "hien_bang_mat_1.png"},
        "đi": ["hien_di_a.png", "hien_di_b.png"],
    },
    "Kẻ lạ": {
        "mac_dinh": "đứng", "huong_di": "trái",
        "đứng": ("kela_bang_1.png", "kela_dung_mo.png"),
        "thường": ("kela_ngam.png", "kela_mo.png"),
        "mặt cười": {"mat": "kela_bang_mat_1.png"},
        "đi": ["kela_di_a.png", "kela_di_b.png"],
    },
}
# Bối cảnh: ảnh, chân (độ cao chân 0-1, hoặc danh sách (vị trí, độ cao chân, cỡ)), chiều cao người, khung máy quay, màu ánh sáng,
#           tien_canh = vùng đồ vật đứng TRƯỚC nhân vật (vd. cái bàn), toạ độ 0-1
BOI_CANH = {
    "pho_dem":    {"anh": "bg_pho_dem.png",
                   # vỉa hè: chân người nằm sau hàng cây/cột điện (gốc cây ở mép vỉa hè)
                   "chan": [(0, 0.778, 1.0), (0.3, 0.761, 0.97), (0.5, 0.731, 0.88), (0.7, 0.701, 0.74), (0.9, 0.675, 0.6), (1.0, 0.665, 0.55)], "cao_nv": 0.30, "khung": 0.56, "mau": (0.80, 0.74, 0.66), "am_nen": "pho_dem",
                   # thân cây và cột điện đứng TRƯỚC người đi trên vỉa hè
                   "tien_canh": [
                       [(0.176, 0.30), (0.193, 0.30), (0.186, 0.50), (0.180, 0.60), (0.177, 0.785), (0.162, 0.785), (0.163, 0.60), (0.170, 0.50)],
                       [(0.405, 0.0), (0.418, 0.0), (0.418, 0.765), (0.405, 0.765)],
                       [(0.515, 0.40), (0.532, 0.40), (0.526, 0.50), (0.523, 0.60), (0.522, 0.742), (0.511, 0.742), (0.513, 0.60), (0.516, 0.50)],
                       [(0.744, 0.17), (0.753, 0.17), (0.753, 0.705), (0.744, 0.705)],
                       [(0.8205, 0.50), (0.8265, 0.50), (0.826, 0.69), (0.819, 0.69), (0.8195, 0.57)],
                       [(0.901, 0.52), (0.908, 0.52), (0.909, 0.672), (0.900, 0.672)],
                       [(0.922, 0.30), (0.929, 0.30), (0.929, 0.668), (0.922, 0.668)]]},
    # bờ kè nhìn ngang: con đường chạy ngang trước lan can, sông ở phía sau
    "bo_ke":      {"anh": "nen_bo_ke_ngang.png", "chan": 0.90, "cao_nv": 0.55, "khung": 1.0,
                   "mau": (0.80, 0.78, 0.82), "am_nen": "pho_dem"},
    "van_phong":  {"anh": "nen_van_phong_trong.png",
                   "chan": [(0, 0.865, 1.0), (0.66, 0.865, 1.0), (0.78, 0.93, 1.03), (1.0, 0.95, 1.04)], "cao_nv": 0.50, "khung": 1.00, "mau": (1.00, 0.98, 0.95), "am_nen": "van_phong",
                   "tien_canh": [(0.115, 0.775), (0.20, 0.725), (0.40, 0.705), (0.625, 0.69), (0.625, 1.0), (0.115, 1.0)]},
}
# Giọng VieNeu cho từng vai (tên giọng có sẵn)
GIONG = {"Dẫn chuyện": "Thiện Minh", "Hiền": "Hải Đăng", "Hiền trẻ": "Hải Đăng", "Kẻ lạ": "Adam bựa", "Hắc": "Adam bựa",
         "Đàn em": "Quốc Tuấn", "Tuấn": "Quốc Tuấn", "Tùng": "Phạm Tuyên", "Lan": "Ngọc Huyền", "Bố": "Xuân Vĩnh",
         "Mẹ": "Đoan Trang", "Anh Tâm": "Thanh Bình", "Tâm": "Thanh Bình", "Thiếu tá Minh": "Minh Đức", "Minh": "Minh Đức",
         "Ngọc": "Trúc Ly", "Bống": "Quỳnh Anh", "Chủ xưởng": "Quang Sơn"}
THU_MUC_ANH = [ANH, os.path.join(os.path.dirname(THU_MUC), "kho", "tach"), os.path.join(THU_MUC, "anh_them"),
               os.path.join(os.path.dirname(THU_MUC), "kho", "goc")]
# =============================================================================

GIAY_MOI_TIENG, NGHI = 0.27, 0.6
TOC_DO_DI = 0.70      # chiều cao nhân vật / giây (≈1,8 bước/giây, mỗi bước ≈0,39 chiều cao)
NHIP_BUOC = 0.55      # giây mỗi bước chân (≈1,8 bước/giây)

# Nhân vật khác trong kho: tên trong kịch bản -> tiền tố tên ảnh
MA_NV = {"Lan": "lan", "Bố": "bo", "Mẹ": "me", "Đàn em": "danem", "Tuấn": "danem", "Tùng": "tung",
         "Anh Tâm": "tam", "Tâm": "tam", "Thiếu tá Minh": "minh", "Minh": "minh", "Ngọc": "ngoc", "Hiền trẻ": "hientre"}
TEN_KHAC = {"Hắc": "Kẻ lạ"}   # tên gọi khác của nhân vật đã khai báo
CANH_DEM = {"bo_ke": (0.80, 0.78, 0.82), "quan_nhau": (0.92, 0.82, 0.70), "phong_kin": (0.85, 0.75, 0.62)}

# ---------------- xưởng phim: hồ sơ từng phim (du_an/<phim>/phim.json) + kho nhân vật chung ----------------
GOC_DU_AN = os.path.dirname(THU_MUC)
def thu_vien_nv():
    try: return json.load(open(os.path.join(GOC_DU_AN, "xuong", "nhan_vat.json"), encoding="utf-8"))
    except (OSError, ValueError): return {}

def nap_phim(duong_kb):
    """Kịch bản nằm trong du_an/<phim>/kich_ban/ thì nạp danh sách vai và giọng của phim đó."""
    d = os.path.abspath(duong_kb).split(os.sep)
    if "du_an" not in d: return None
    thu_muc_phim = os.sep.join(d[:d.index("du_an") + 2])
    try: cf = json.load(open(os.path.join(thu_muc_phim, "phim.json"), encoding="utf-8"))
    except (OSError, ValueError): return None
    lib = thu_vien_nv()
    ten_goc = {"hien": "Hiền", "kela": "Kẻ lạ"}
    for ten, ma in cf.get("vai", {}).items():
        if ma in ten_goc:
            if ten != ten_goc[ma]: TEN_KHAC[ten] = ten_goc[ma]
        else:
            MA_NV[ten] = ma
        chuyen_dong.MA[ten] = ma
        if ten not in cf.get("giong", {}) and lib.get(ma, {}).get("giong"): GIONG[ten] = lib[ma]["giong"]
    GIONG.update(cf.get("giong", {}))
    return cf

def lay_nv(ten):
    if ten in TEN_KHAC: return lay_nv(TEN_KHAC[ten])
    if ten in NHAN_VAT: return NHAN_VAT[ten]
    p = MA_NV.get(ten)
    if not p: raise KeyError(f"Chưa có nhân vật '{ten}'. Có: {', '.join(list(NHAN_VAT) + list(MA_NV))}")
    NHAN_VAT[ten] = {"mac_dinh": "thường", "huong_di": "phải", "thường": (f"{p}_tao.png", None),
                     "đi": [f"{p}_bang_3.png", f"{p}_bang_4.png"]}
    return NHAN_VAT[ten]

_mo_ta = None
def mo_ta_tu_the():
    """Mô tả tư thế lấy từ danh_sach_hinh.txt (để biết tư thế nào là ngồi)."""
    global _mo_ta
    if _mo_ta is None:
        _mo_ta = {}
        try:
            sys.path.insert(0, os.path.join(os.path.dirname(THU_MUC), "cong_cu")); from ve_kho import doc_danh_sach
            for h in doc_danh_sach():
                m = re.search(r"Tư thế: (.*)$", h["lenh"])
                if m: _mo_ta[h["ten"]] = m.group(1).strip()
        except Exception: pass
    return _mo_ta

def ma_hoa(s):
    """Viết không dấu, chữ thường, nối bằng gạch dưới: "Bế cháu" -> "be_chau" (giống trang web)."""
    s = unicodedata.normalize("NFD", s.replace("đ", "d").replace("Đ", "D"))
    s = "".join(ch for ch in s if unicodedata.category(ch) != "Mn").lower()
    return re.sub(r"[^a-z0-9]+", "_", s).strip("_")

def tu_the_cua(cf, ten_tt, ten_nv=None):
    """Tư thế theo tên đặt sẵn, hoặc theo tên ảnh trong kho (vd. hien_bang_lanh_3).
    Tư thế viết bằng lời (vd. "bế cháu") thì tìm hình <mã nhân vật>_<tư thế không dấu> do nút "Làm hết" vẽ."""
    if ten_tt in cf: return cf[ten_tt]
    ten_anh = ten_tt.replace(".png", "")
    try: tim_file(ten_anh + ".png")
    except FileNotFoundError:
        ma = ma_nv(ten_nv) if ten_nv else None
        if not ma or not ma_hoa(ten_tt) or not co_anh(f"{ma}_{ma_hoa(ten_tt)}.png"): raise
        return (f"{ma}_{ma_hoa(ten_tt)}.png", None, 0.80 if ten_tt.strip().lower().startswith(("ngồi", "nằm")) else 1.0)
    if "_mat_" in ten_anh: return {"mat": ten_anh + ".png"}
    if ten_anh + ".png" in THAY_ANH and co_anh(THAY_ANH[ten_anh + ".png"]):
        return (THAY_ANH[ten_anh + ".png"], None, 0.80)
    mt = mo_ta_tu_the().get(ten_anh, "").lower()
    ngoi = "ngoi" in ten_anh or mt.startswith(("ngồi", "nằm")) or ten_anh in ("hien_bang_lanh_5", "kela_bang_5")
    return (ten_anh + ".png", None, 0.80 if ngoi else 1.0)

# ---------------- đối thoại: tự xoay 3/4 về phía người đối diện ----------------
MA_GOC = {"Hiền": "hien", "Kẻ lạ": "kela", "Hắc": "kela"}
THAY_ANH = {"hien_bang_ngoi_3.png": "hien_ngoi_ghe.png"}   # tư thế cũ lỗi (ngồi trên không) -> bản đã thêm ghế
TU_THE_THUONG = {"hiền", "lạnh", "thường", "đứng"}
# hình "đang nghe" của các nhân vật này còn quay thẳng ra máy quay -> tạm dùng dáng nói (đã xoay 3/4) khi nghe,
# bỏ khỏi danh sách khi Gemini vẽ lại hình nghe đúng góc
NGHE_TAM_DUNG_NOI = {"minh"}
def ma_nv(ten):
    ten = TEN_KHAC.get(ten, ten)
    return MA_GOC.get(ten) or MA_NV.get(ten)

_co_anh = {}
def co_anh(f):
    if f not in _co_anh:
        try: tim_file(f); _co_anh[f] = True
        except FileNotFoundError: _co_anh[f] = False
    return _co_anh[f]

def xoay_doi_thoai(ten, tu_the, ngam, dang_noi, x, x_ban):
    """Trả về (ảnh, lật, cỡ) nếu nên xoay 3/4 về phía người đối diện, không thì None."""
    ma = ma_nv(ten)
    if not ma or x_ban is None: return None
    cf = lay_nv(ten)
    ngoi = tu_the in ("ngồi", "ngồi lạnh")
    if ngoi:
        f = f"{ma}_34_ngoi.png"; co = 0.80
    elif tu_the in TU_THE_THUONG or tu_the == cf.get("mac_dinh") or ngam in (f"{ma}_tao.png",):
        f = f"{ma}_34_noi.png" if (dang_noi or ma in NGHE_TAM_DUNG_NOI) else f"{ma}_34_nghe.png"; co = 1.0
    else: return None
    if not co_anh(f): return None
    return f, x_ban < x, co

_mo = {}
def mo_cua(ngam):
    """Tự tìm ảnh mở miệng: <tên>_mo.png trong kho (nếu có)."""
    if ngam not in _mo:
        try: tim_file(ngam[:-4] + "_mo.png"); _mo[ngam] = ngam[:-4] + "_mo.png"
        except FileNotFoundError: _mo[ngam] = None
    return _mo[ngam]

def lay_canh(ten):
    if ten in BOI_CANH: return BOI_CANH[ten]
    ten_anh = ten if ten.startswith(("nen_", "bg_")) else "nen_" + ten
    try: tim_file(ten_anh + ".png")
    except FileNotFoundError:
        # bối cảnh viết bằng lời (vd. "sân nhà bố buổi chiều") -> nen_san_nha_bo_buoi_chieu
        if not ma_hoa(ten): raise
        if ma_hoa(ten) in BOI_CANH: return BOI_CANH[ma_hoa(ten)]
        ten_anh = "nen_" + ma_hoa(ten); tim_file(ten_anh + ".png")
    k = ten_anh.replace("nen_", "")
    BOI_CANH[ten] = {"anh": ten_anh + ".png", "chan": 0.93, "cao_nv": 0.55, "khung": 1.0,
                     "mau": CANH_DEM.get(k, (1.0, 0.98, 0.95)), "am_nen": "pho_dem" if k in ("bo_ke", "quan_nhau") else None}
    return BOI_CANH[ten]

def vi_tri_x(n, tt):
    x = n["x"]
    for a, b, x0, x1 in n["di"]:
        if tt >= b: x = x1
        elif tt >= a: x = x0 + (x1 - x0) * (tt - a) / (b - a)
    return x

def theo_vi_tri(chan, x):
    """Trả về (độ cao chân, hệ số cỡ) tại vị trí x."""
    if not isinstance(chan, list): return chan, 1.0
    xs = [p[0] for p in chan]
    return float(np.interp(x, xs, [p[1] for p in chan])), float(np.interp(x, xs, [p[2] for p in chan]))

def tim_font(co):
    for p in ["C:/Windows/Fonts/arialbd.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"]:
        if os.path.exists(p): return ImageFont.truetype(p, co)
    return ImageFont.load_default()

def chu_phu_de(s): return re.sub(r"\[[^\]]*\]\s*", "", s).strip()
def im_lang(s): return not chu_phu_de(s).strip(". …")

# ---------------- đọc kịch bản ----------------
def doc_kich_ban(p):
    ds, canh, cho = [], None, []
    for so_dong, dong in enumerate(Path(p).read_text(encoding="utf-8-sig").splitlines(), 1):
        dong = dong.strip()
        if not dong or dong.startswith("#"): continue
        m = re.match(r"\[Cảnh:\s*([^|\]]+)\|?([^\]]*)\]", dong)
        if m:
            if cho and canh is not None:  # động tác cuối cảnh: giữ trong cảnh đó (một nhịp im lặng)
                canh["loi"].append({"ai": "Dẫn chuyện", "the": [], "noi": "", "dong_tac": cho}); cho = []
            nv = []
            for ph in [x.strip() for x in m.group(2).split(",") if x.strip()]:
                mm = re.match(r"(.+?)\s+(-?\d+)$", ph)
                nv.append((mm.group(1), float(mm.group(2)) / 100) if mm else (ph, 0.5))
            canh = {"nen": m.group(1).strip(), "nv": nv, "loi": []}; ds.append(canh); continue
        m = re.match(r"\*\s*([^:]+):\s*(.*)", dong)
        if m:
            if canh is None: raise ValueError(f"Dòng {so_dong}: động tác trước cảnh đầu tiên")
            for dt in [x.strip() for x in m.group(2).split(",") if x.strip()]:
                cho.append((m.group(1).strip(), dt))
            continue
        m = re.match(r"([^:(]+?)\s*(?:\(([^)]*)\))?\s*:\s*(.*)", dong)
        if m and canh is not None:
            the = [t.strip() for t in (m.group(2) or "").split(",") if t.strip()]
            canh["loi"].append({"ai": m.group(1).strip(), "the": the, "noi": m.group(3).strip(), "dong_tac": cho}); cho = []
            continue
        raise ValueError(f"Dòng {so_dong}: sai cú pháp: {dong}")
    if not ds: raise ValueError("Kịch bản không có cảnh")
    if cho and canh is not None: canh["loi"].append({"ai": "Dẫn chuyện", "the": [], "noi": "", "dong_tac": cho})
    for c in ds: dao_dien_tu_dong(c)
    return ds

def dao_dien_tu_dong(canh):
    """Cảnh không có lệnh '* Máy quay' nào thì tự chọn góc máy theo luật đạo diễn:
    mở cảnh toàn → người đi thì máy lùi theo → điện thoại rung thì đẩy máy vào →
    người nói thì trung cảnh, nói tiếp câu thứ hai thì cận → dẫn chuyện thì trả về khung tự động."""
    if any(ai == "Máy quay" for l in canh["loi"] for ai, _ in l["dong_tac"]): return
    truoc = None
    for i, l in enumerate(canh["loi"]):
        them = []
        dts = l["dong_tac"]
        if i == 0: them.append("toàn")
        if any(dt.startswith("đi tới") for _, dt in dts): them.append("xa")
        elif any(dt == "rung" for _, dt in dts): them.append("tiến")
        elif l["ai"] != "Dẫn chuyện" and not im_lang(l["noi"]) and "cận" not in l["the"]:
            them.append("cận" if truoc == l["ai"] else "trung")
        elif l["ai"] == "Dẫn chuyện" and truoc not in (None, "Dẫn chuyện") and i > 0: them.append("xa")
        l["dong_tac"] = dts + [("Máy quay", g) for g in them[-1:]] if i else dts + [("Máy quay", g) for g in them[:1]]
        if not im_lang(l["noi"]): truoc = l["ai"]

# ---------------- giọng ----------------
def wav_hop_le(p):
    try:
        with wave.open(str(p)) as w:
            return w.getnframes() > 0 and w.getsampwidth() in (2, 4) and w.getframerate() > 0
    except (OSError, EOFError, wave.Error):
        return False

def tao_giong(ds, tam, preview=False):
    """Cache theo nội dung, giọng và phiên bản TTS; chỉ tải model khi cache miss."""
    if preview:
        print(">> Xem trước: không tạo giọng nói."); return False
    try: phien_ban = version("vieneu")
    except PackageNotFoundError: phien_ban = "unknown"
    BO_NHO_GIONG.mkdir(parents=True, exist_ok=True)
    tts = None
    hit = miss = 0
    for c in ds:
        for l in c["loi"]:
            if im_lang(l["noi"]): continue
            text = l["noi"].replace("…", "...")
            g = GIONG.get(l["ai"])
            key = hashlib.sha256(repr(("v1", phien_ban, os.environ.get("PHIM_TTS_PROFILE", "default"), g, text)).encode("utf-8")).hexdigest()
            ra = BO_NHO_GIONG / (key + ".wav")
            if not wav_hop_le(ra):
                if tts is None:
                    from vieneu import Vieneu
                    tts = Vieneu()
                fd, tmp = tempfile.mkstemp(suffix=".wav", dir=BO_NHO_GIONG)
                os.close(fd)
                try:
                    audio = tts.infer(text, voice=g) if g else tts.infer(text)
                    tts.save(audio, tmp)
                    if not wav_hop_le(tmp): raise RuntimeError("TTS trả WAV không hợp lệ")
                    os.replace(tmp, ra)
                finally:
                    if os.path.exists(tmp): os.unlink(tmp)
                miss += 1
            else: hit += 1
            l["wav"] = str(ra)
    print(f">> Giọng: dùng lại {hit}, tạo mới {miss}", flush=True)
    return True

def doc_wav(p):
    with wave.open(p) as w:
        sr, n, ch, sw = w.getframerate(), w.getnframes(), w.getnchannels(), w.getsampwidth()
        d = np.frombuffer(w.readframes(n), dtype={2: np.int16, 4: np.int32}[sw]).astype(np.float32)
    if ch > 1: d = d.reshape(-1, ch).mean(1)
    return d / (np.abs(d).max() + 1e-9), sr

# ---------------- ảnh ----------------
def tim_file(f):
    if chuyen_dong.la_frame(f):
        p = chuyen_dong.ROOT / f
        if p.is_file(): return str(p)
    for d in THU_MUC_ANH:
        p = os.path.join(d, f)
        if os.path.exists(p): return p
    raise FileNotFoundError(f"Không tìm thấy ảnh {f}")

_cache = {}
def tach_nen(f):
    if f in _cache: return _cache[f]
    path = tim_file(f); goc = Image.open(path)
    if goc.mode == "RGBA" and np.asarray(goc)[..., 3].min() < 10:
        if chuyen_dong.la_frame(f):
            _cache[f] = chuyen_dong.chuan_hoa_di(goc.convert("RGBA"), f) if "_walk_" in f else goc
        else: _cache[f] = goc.crop(goc.getbbox())
        return _cache[f]
    im = goc.convert("RGB"); a = np.asarray(im).astype(np.int16)
    trang = (a.min(2) > 232) & ((a.max(2) - a.min(2)) < 18)
    nhan, _ = ndimage.label(trang)
    mep = set(np.unique(np.concatenate([nhan[0], nhan[-1], nhan[:, 0], nhan[:, -1]]))) - {0}
    alpha = ndimage.gaussian_filter((~np.isin(nhan, list(mep))).astype(np.float32), 0.8)
    rgba = Image.fromarray(np.dstack([np.asarray(im), (alpha * 255).clip(0, 255).astype(np.uint8)]), "RGBA")
    _cache[f] = rgba.crop(rgba.getbbox()); return _cache[f]

_cache2 = {}
def hinh_nv(f, cao_px, mau, lat):
    k = (f, int(cao_px), mau, lat)
    if k in _cache2: return _cache2[k]
    h = tach_nen(f); ti_le = cao_px / h.height
    h = h.resize((max(1, int(h.width * ti_le)), max(1, int(h.height * ti_le))), Image.LANCZOS)
    a = np.asarray(h).astype(np.float32); a[..., :3] *= np.array(mau, np.float32)
    h = Image.fromarray(a.clip(0, 255).astype(np.uint8), "RGBA")
    if lat: h = h.transpose(Image.FLIP_LEFT_RIGHT)
    _cache2[k] = h; return h

DO_SAU_PL = 0.20   # mức lệch nhiều lớp: 0 = phẳng
_pl_cache = {}
def nen_nhieu_lop(c, dx):
    """Dời từng điểm ảnh nền theo độ sâu: điểm gần trôi ngược hướng máy nhiều hơn điểm xa."""
    k = (id(c), dx)
    if k not in _pl_cache:
        if len(_pl_cache) > 48: _pl_cache.clear()
        a = c["nen_arr"]; Hh, Ww = a.shape[:2]
        if "pl_xs" not in c: c["pl_xs"] = np.arange(Ww, dtype=np.float32)[None, :]
        sx = np.clip(c["pl_xs"] + dx * c["pl"], 0, Ww - 1).astype(np.int32); sy = np.arange(Hh)[:, None]
        out = Image.fromarray(a[sy, sx]); tc = None
        if c.get("tc_mask") is not None:   # lớp che phía trước trượt cùng ảnh nền
            tc = out.convert("RGBA"); tc.putalpha(Image.fromarray(c["tc_mask"][sy, sx]))
        _pl_cache[k] = (out, tc)
    out, tc = _pl_cache[k]
    c["tien_canh_hien"] = tc
    return out.copy()

# ---------------- hình miệng theo âm (Rhubarb Lip Sync, 6 hình chuẩn A–F + X nghỉ) ----------------
RHUBARB = os.environ.get("RHUBARB") or None
def hinh_mieng(wav):
    """Trả về [(bắt đầu, kết thúc, hình)]; lưu kết quả cạnh file giọng để lần sau khỏi tính lại."""
    if not RHUBARB or not os.path.exists(RHUBARB): return None
    js = wav + ".mieng.json"
    if not os.path.exists(js):
        r = subprocess.run([RHUBARB, "-q", "-r", "phonetic", "-f", "json", "--extendedShapes", "GHX", "-o", js, wav],
                           capture_output=True, text=True)
        if r.returncode != 0 or not os.path.exists(js):
            print("Rhubarb lỗi:", r.stderr[-300:], flush=True); return None
    import json
    try: return [(m["start"], m["end"], m["value"]) for m in json.load(open(js, encoding="utf-8"))["mouthCues"]]
    except (OSError, ValueError, KeyError): return None

MUC_CUA_HINH = {"X": 0, "A": 0, "B": 1, "F": 1, "G": 1, "C": 1, "E": 1, "H": 1, "D": 2}
HINH_GAN = {"G": "B", "H": "C", "X": None, "A": None}   # hình mở rộng → hình cơ bản đã vẽ
def hinh_tai(loi, k):
    for a, b, v in loi.get("viseme") or []:
        if a <= k < b: return v
    return "X"

def mat_noi(mat, hinh):
    """Ảnh cận mặt với hình miệng tương ứng (nếu đã vẽ), không có thì dùng ảnh gốc."""
    hinh = HINH_GAN.get(hinh, hinh)
    if not hinh: return mat
    ten = mat[:-4] + "_m" + hinh + ".png"
    try: tim_file(ten); return ten
    except FileNotFoundError: return mat

_bong_cache = {}
def bong_chan(h, cnv):
    """Bóng tiếp đất: một vùng mờ rộng dưới cả hai chân + bóng đậm nhỏ dưới bàn chân đang chạm sàn."""
    k = (id(h), int(cnv))
    if k in _bong_cache: return _bong_cache[k]
    if len(_bong_cache) > 300: _bong_cache.clear()
    a = np.asarray(h)[..., 3] > 40
    hang = np.nonzero(a.any(1))[0]
    if len(hang) == 0:
        res = (Image.new("RGBA", (1, 1)), 0); _bong_cache[k] = res; return res
    day = hang[-1]; Hh = hang[-1] - hang[0] + 1
    vung_chan = a[max(0, day - int(Hh * 0.06)): day + 1].any(0)
    cham = a[max(0, day - max(2, int(Hh * 0.015))): day + 1].any(0)     # phần chạm sàn
    cot = np.nonzero(vung_chan)[0]
    pad = int(cnv * 0.08); cao = max(8, int(cnv * 0.07))
    img = Image.new("RGBA", (h.width + 2 * pad, cao), (0, 0, 0, 0)); d = ImageDraw.Draw(img)
    if len(cot):
        x0, x1 = cot[0], cot[-1]; w = (x1 - x0) * 0.62 + cnv * 0.05; xm = (x0 + x1) / 2 + pad
        d.ellipse((xm - w, cao / 2 - cnv * 0.016, xm + w, cao / 2 + cnv * 0.016), fill=(0, 0, 0, 70))
    c_ = np.nonzero(cham)[0]
    if len(c_):
        tach = np.split(c_, np.nonzero(np.diff(c_) > max(3, h.width * 0.03))[0] + 1)
        for r in tach:
            xm = (r[0] + r[-1]) / 2 + pad; w = (r[-1] - r[0]) * 0.62 + cnv * 0.012
            d.ellipse((xm - w, cao / 2 - cnv * 0.008, xm + w, cao / 2 + cnv * 0.009), fill=(0, 0, 0, 150))
    img = img.filter(ImageFilter.GaussianBlur(max(1, cnv * 0.006)))
    res = (img, -pad); _bong_cache[k] = res; return res

import functools
@functools.lru_cache(None)
def bong(rong, cao):
    im = Image.new("RGBA", (rong * 2, cao * 4), (0, 0, 0, 0))
    ImageDraw.Draw(im).ellipse((rong / 2, cao * 1.5, rong * 1.5, cao * 2.5), fill=(0, 0, 0, 120))
    return im.filter(ImageFilter.GaussianBlur(cao * 0.45))

# ---------------- dựng ----------------
def kiem_tra(ds):
    """Kiểm tra kịch bản trước khi dựng: bối cảnh, nhân vật, tư thế phải có trong kho."""
    loi = []
    for i, c in enumerate(ds, 1):
        try: lay_canh(c["nen"])
        except Exception as e: loi.append(f"Cảnh {i}: không có bối cảnh '{c['nen']}'")
        co_mat = {t for t, _ in c["nv"]}
        for t, _ in c["nv"]:
            try: lay_nv(t)
            except Exception: loi.append(f"Cảnh {i}: không có nhân vật '{t}'")
        for l in c["loi"]:
            for ai, dt in l["dong_tac"]:
                if ai in ("Máy quay", "Nhạc", "Hiệu ứng"):
                    tap = {"Máy quay": MAY_QUAY, "Nhạc": NHAC, "Hiệu ứng": HIEU_UNG}[ai]
                    if dt not in tap: loi.append(f"Cảnh {i}: lệnh {ai} không hợp lệ: '{dt}'")
                    continue
                if ai not in co_mat: loi.append(f"Cảnh {i}: '{ai}' có động tác nhưng chưa có trong dòng [Cảnh: ...]"); continue
                if dt.startswith("đi tới"):
                    if not re.fullmatch(r"đi tới\s*-?\d+", dt): loi.append(f"Cảnh {i}: vị trí đi không hợp lệ: '{dt}'")
                    else:
                        try:
                            for f_ in lay_nv(ai)["đi"]: tim_file(f_)
                        except Exception as e: loi.append(f"Cảnh {i}: thiếu ảnh đi của '{ai}': {e}")
                    continue
                if dt == "rung": continue
                try: tu_the_cua(lay_nv(ai), dt, ai)
                except Exception: loi.append(f"Cảnh {i}: '{ai}' không có tư thế '{dt}'")
    if loi:
        print("\n❌ KỊCH BẢN CÓ LỖI, chưa dựng được:\n  - " + "\n  - ".join(loi)); sys.exit(1)

def lam_phim(kb, preview=False, output=None):
    ds = doc_kich_ban(kb)
    kiem_tra(ds)
    with tempfile.TemporaryDirectory(prefix="phim-") as tam:
        return dung(ds, kb, tam, preview, output)

def dung(ds, kb, tam, preview=False, output=None):
    bat_dau = time.monotonic()
    co_tieng = tao_giong(ds, tam, preview)
    H = int(CAO * 1.25)

    t = 0.0; nhac_sk, hu_sk = [], []
    for c in ds:
        bc = lay_canh(c["nen"])
        nen = Image.open(tim_file(bc["anh"])).convert("RGB")
        W = int(nen.width * H / nen.height)
        c["W"], c["bc"] = W, bc
        c["nen_img"] = nen.resize((W, H), Image.LANCZOS).filter(ImageFilter.GaussianBlur(1.1))
        c["nen_mo"] = nen.resize((RONG, CAO), Image.LANCZOS).filter(ImageFilter.GaussianBlur(9))
        c["nen_mo"] = Image.blend(Image.new("RGB", (RONG, CAO)), c["nen_mo"], 0.55)
        # bản đồ độ sâu (kho/do_sau) → hiệu ứng nhiều lớp: máy lia thì cảnh xa trượt chậm, cảnh gần trượt nhanh
        c["pl"] = None
        p_ds = os.path.join(os.path.dirname(THU_MUC), "kho", "do_sau", os.path.basename(bc["anh"]))
        if os.path.exists(p_ds):
            d_ = np.asarray(Image.open(p_ds).convert("L").resize((W, H), Image.BILINEAR), np.float32) / 255
            hang = int(min(H - 1, theo_vi_tri(bc["chan"], 0.5)[0] * H)) if bc.get("chan") is not None else int(H * 0.9)
            d_ref = float(np.median(d_[hang]))
            c["pl"] = ((d_ - d_ref) * DO_SAU_PL).astype(np.float32)
            c["nen_arr"] = np.asarray(c["nen_img"].convert("RGB"))
        c["tien_canh"] = None
        if bc.get("tien_canh"):
            mk = Image.new("L", (W, H), 0)
            ds_vung = bc["tien_canh"]
            if isinstance(ds_vung[0][0], (int, float)): ds_vung = [ds_vung]   # một vùng hoặc nhiều vùng
            for vung in ds_vung:
                ImageDraw.Draw(mk).polygon([(x * W, y * H) for x, y in vung], fill=255)
            mk = mk.filter(ImageFilter.GaussianBlur(1.5)); c["tc_mask"] = np.asarray(mk)
            tc_ = c["nen_img"].convert("RGBA"); tc_.putalpha(mk); c["tien_canh"] = tc_
        cao_nv = bc["cao_nv"] * H
        c["cao_nv"] = cao_nv
        # trạng thái nhân vật theo thời gian
        nvs = {}
        for ten, x in c["nv"]:
            cf = lay_nv(ten)
            nvs[ten] = {"x": x, "tu_the": [(-1, cf["mac_dinh"])], "di": [], "rung": []}
        c["nvs"] = nvs; c["t0"] = t; c["can"] = []; c["goc"] = []
        can = None
        for l in c["loi"]:
            l["t0"] = t
            for ai, dt in l["dong_tac"]:
                if ai == "Nhạc": nhac_sk.append((t, dt)); continue
                if ai == "Hiệu ứng": hu_sk.append((t, dt)); continue
                if ai == "Máy quay":
                    c["goc"].append((t, dt))
                    if dt == "xa": can = None; c["can"].append((t, None))
                    continue
                n = nvs[ai]
                m = re.match(r"đi tới\s*(-?\d+)", dt)
                if m:
                    x_moi = float(m.group(1)) / 100
                    x_cu = n["di"][-1][3] if n["di"] else n["x"]
                    dai = abs(x_moi - x_cu) * W / (TOC_DO_DI * cao_nv)
                    n["di"].append((t, t + dai, x_cu, x_moi))
                elif dt == "rung": n["rung"].append(t)
                else: n["tu_the"].append((t, dt))
            if "wav" in l:
                d, sr = doc_wav(l["wav"]); dai = len(d) / sr; cs = int(sr / FPS)
                rms = np.array([np.sqrt((d[i:i + cs] ** 2).mean() + 1e-12) for i in range(0, len(d), cs)])
                l["mieng"] = rms > max(0.05, rms.max() * 0.18)
                l["muc_mieng"] = chuyen_dong.muc_mieng(rms)
                l["viseme"] = hinh_mieng(l["wav"])
                if l["viseme"]:   # mức mở miệng theo hình âm thay cho độ to
                    l["muc_mieng"] = np.array([MUC_CUA_HINH.get(hinh_tai(l, i / FPS), 1) for i in range(len(rms))], np.uint8)
            elif im_lang(l["noi"]): dai = 1.6
            else: dai = len(chu_phu_de(l["noi"]).split()) * GIAY_MOI_TIENG + 0.3
            l["t1"] = t + dai
            if "cận" in l["the"]: can = l["ai"]; c["can"].append((t, can))
            elif l["ai"] in nvs and can is not None: can = None; c["can"].append((t, None))
            t += dai + NGHI
        het_di = max([d_[1] for n in nvs.values() for d_ in n["di"]] + [0])
        t = max(t, het_di + 0.3)
        c["t1"] = t + 0.5; t += 0.5
    tong = t

    # ---------------- âm thanh: giọng + nhạc nền + tiếng môi trường + tiếng động ----------------
    wav_ra = os.path.join(tam, "tieng.wav"); sr = am_thanh.SR; N = int(tong * sr) + sr
    giong = np.zeros(N, np.float32); dong = np.zeros(N, np.float32); moi_truong = np.zeros(N, np.float32); nhac_bg = np.zeros(N, np.float32)
    def them(buf, x, t0, am=1.0):
        i = int(t0 * sr)
        if i >= N or i + len(x) <= 0: return
        x = x[max(0, -i):]; i = max(i, 0); m = min(len(x), N - i); buf[i:i + m] += x[:m] * am
    for c in ds:
        for l in c["loi"]:
            if "wav" in l:
                d, s0 = doc_wav(l["wav"])
                if s0 != sr: d = np.interp(np.linspace(0, len(d), int(len(d) * sr / s0), endpoint=False), np.arange(len(d)), d).astype(np.float32)
                if "điện thoại" in l["the"]: d = am_thanh.qua_dien_thoai(d, sr)
                them(giong, d, l["t0"], 0.9)
        if c["bc"].get("am_nen"):
            som = 0.6 if c is not ds[0] else 0.0   # tiếng nền cảnh sau vào trước hình một chút (J-cut)
            x = am_thanh.nen_moi_truong(c["bc"]["am_nen"], c["t1"] - c["t0"] + som) * am_thanh.bao(c["t1"] - c["t0"] + som, 0.5, 0.4)
            them(moi_truong, x, c["t0"] - som)
        for n in c["nvs"].values():
            for r in n["rung"]: them(dong, am_thanh.rung_dien_thoai(), r)
            for (a, b, x0, x1) in n["di"]:
                k = a
                while k < b: them(dong, am_thanh.buoc_chan(), k, 0.7); k += NHIP_BUOC
    # nhạc: mỗi lệnh "* Nhạc: ..." chạy đến lệnh nhạc kế tiếp
    for i, (t0, kieu) in enumerate(nhac_sk):
        t1 = nhac_sk[i + 1][0] if i + 1 < len(nhac_sk) else tong
        if kieu.strip() == "tắt" or t1 - t0 < 1: continue
        them(nhac_bg, am_thanh.nhac(kieu.strip(), t1 - t0 + 1.5), t0)
    # mưa: chỉ trong cảnh có lệnh mưa, hết cảnh thì tắt
    for c in ds:
        mua_tu = None
        for t0, kieu in [x for x in hu_sk if c["t0"] <= x[0] < c["t1"]] + [(c["t1"], "tắt mưa")]:
            if kieu == "mưa" and mua_tu is None: mua_tu = t0
            elif kieu == "tắt mưa" and mua_tu is not None and t0 - mua_tu > 0.5:
                them(moi_truong, am_thanh.nen_moi_truong("mua", t0 - mua_tu) * am_thanh.bao(t0 - mua_tu, 1, 1), mua_tu); mua_tu = None
    # nhạc nhỏ đi khi có người nói
    co_noi = np.abs(giong) > 0.02
    w = int(0.25 * sr); co_noi = ndimage.uniform_filter1d(co_noi.astype(np.float32), size=w, mode="constant")
    tron = giong + dong * 0.9 + moi_truong * 0.35 + nhac_bg * (0.22 - 0.12 * np.clip(co_noi * 3, 0, 1))
    tron = np.tanh(tron * 1.1) * 0.9
    with wave.open(wav_ra, "w") as w_:
        w_.setnchannels(1); w_.setsampwidth(2); w_.setframerate(sr); w_.writeframes((tron * 32767).astype(np.int16).tobytes())

    ra = str(output or (os.path.splitext(kb)[0] + ("" if co_tieng else "_xem_truoc") + ".mp4"))
    Path(ra).parent.mkdir(parents=True, exist_ok=True)
    tmp_ra = ra + ".part.mp4"
    lenh = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{RONG}x{CAO}", "-r", str(FPS), "-i", "-"]
    lenh += ["-i", wav_ra, "-af", "loudnorm=I=-16:TP=-1.5:LRA=11", "-ar", "48000", "-c:a", "aac", "-b:a", "160k", "-shortest"]
    lenh += ["-vf", "eq=contrast=1.04:saturation=1.06:gamma=0.98"]
    lenh += ["-c:v", "libx264", "-preset", "veryfast", "-crf", "21", "-pix_fmt", "yuv420p", "-movflags", "+faststart", tmp_ra]
    ff = subprocess.Popen(lenh, stdin=subprocess.PIPE)
    font = tim_font(max(18, round(46 * CAO / 720)))
    ty_le = CAO / 720
    so_khung = int(tong * FPS); print(f">> Dựng {so_khung} khung hình ({tong:.0f} giây)...")
    cam = None; canh_truoc = None; goc_truoc = None
    # hiệu ứng hình: tối viền, mưa, rung khung, chớp sáng
    yy, xx = np.mgrid[0:CAO, 0:RONG]; r_ = np.sqrt(((xx - RONG / 2) / (RONG / 2)) ** 2 + ((yy - CAO / 2) / (CAO / 2)) ** 2)
    toi_vien = Image.fromarray((np.clip((r_ - 0.75) / 0.7, 0, 1) * 150).astype(np.uint8), "L")
    den = Image.new("RGB", (RONG, CAO))
    rnd = np.random.default_rng(3); giot = [(rnd.uniform(0, RONG), rnd.uniform(0, CAO), rnd.uniform(0.6, 1.0)) for _ in range(160)]
    def dang_mua(tt, t_canh):
        on = False
        for t0, k in hu_sk:
            if t_canh <= t0 <= tt and k in ("mưa", "tắt mưa"): on = (k == "mưa")
        return on

    try:
        for f in range(so_khung):
            tt = f / FPS
            c = next((x for x in ds if x["t0"] <= tt < x["t1"]), ds[-1])
            W, bc, cao_nv = c["W"], c["bc"], c["cao_nv"]
            tc, dai_canh = tt - c["t0"], c["t1"] - c["t0"]
            loi = next((l for l in c["loi"] if l["t0"] <= tt < l["t1"] + NGHI), None)
            c["tien_canh_hien"] = c["tien_canh"]
            if c["pl"] is not None and cam is not None and canh_truoc is c and abs(cam[0] - c["cam0"]) >= 1:
                the_gioi = nen_nhieu_lop(c, int(round(cam[0] - c["cam0"])))
                if c["tien_canh_hien"] is None: c["tien_canh_hien"] = c["tien_canh"]
            else:
                the_gioi = c["nen_img"].copy()
            vi_tri = {}; mat_shot = None; mat_ai = None
            def do_sau(item):
                _, n = item
                x = n["x"]
                for a, b, x0, x1 in n["di"]:
                    if tt >= b: x = x1
                    elif tt >= a: x = x0 + (x1 - x0) * (tt - a) / (b - a)
                return theo_vi_tri(bc["chan"], x)[0]
            for ten, n in sorted(c["nvs"].items(), key=do_sau):
                cf = lay_nv(ten)
                x, dang_di, huong = n["x"], None, None
                for (a, b, x0, x1) in n["di"]:
                    if tt >= b: x = x1
                    elif tt >= a:
                        p = (tt - a) / (b - a); x = x0 + (x1 - x0) * p; dang_di = tt - a
                        huong = "phải" if x1 > x0 else "trái"
                tu_the = [tt_ for (a, tt_) in n["tu_the"] if a <= tt][-1]
                co_tt = 1.0
                tte = tu_the_cua(cf, tu_the, ten)
                if dang_di is None and isinstance(tte, dict):
                    mat_shot = tte["mat"]; mat_ai = ten
                    if loi and loi["ai"] == ten and loi["t0"] <= tt < loi["t1"] and not im_lang(loi["noi"]):
                        k = tt - loi["t0"]
                        if loi.get("viseme"): mat_shot = mat_noi(mat_shot, hinh_tai(loi, k))
                        elif "muc_mieng" in loi:
                            m = loi["muc_mieng"]; mu = int(m[min(int(k * FPS), len(m) - 1)])
                            mat_shot = mat_noi(mat_shot, {0: "X", 1: "C", 2: "D"}[mu])
                        else: mat_shot = mat_noi(mat_shot, "XCDC"[int(k * 8) % 4])
                    continue
                if dang_di is not None:
                    f_, lat = chuyen_dong.frame_di(ten, cf["đi"], cf["huong_di"], huong, dang_di, NHIP_BUOC)
                    co_tt = 0.97
                    nhun = 0 if chuyen_dong.la_frame(f_) else -abs(math.sin(dang_di * math.pi / NHIP_BUOC)) * cao_nv * 0.006
                else:
                    ngam, mo = tte[0], tte[1]; f_ = ngam; lat = False; nhun = 0
                    # có người khác trong cảnh: xoay 3/4 về phía người gần nhất
                    x_ban = None
                    for t2, n2 in c["nvs"].items():
                        if t2 == ten: continue
                        x2 = vi_tri_x(n2, tt)
                        if x_ban is None or abs(x2 - x) < abs(x_ban - x): x_ban = x2
                    # vừa nói xong thì giữ dáng nói thêm một nhịp (miệng ngậm) rồi mới chuyển sang dáng nghe
                    dang_noi0 = any(l["ai"] == ten and not im_lang(l["noi"]) and l["t0"] <= tt < l["t1"] + 0.9 for l in c["loi"])
                    xd = xoay_doi_thoai(ten, tu_the, ngam, dang_noi0, x, x_ban)
                    if xd:
                        ngam, lat, co_x = xd; f_ = ngam; mo = None
                        tte = (ngam, None, co_x)
                    muc = 0
                    dang_noi = bool(loi and loi["ai"] == ten and tt < loi["t1"] and not im_lang(loi["noi"]))
                    if mo is None: mo = mo_cua(ngam)
                    if len(tte) > 2: co_tt = tte[2]
                    if dang_noi:
                        k = tt - loi["t0"]
                        if "muc_mieng" in loi:
                            m = loi["muc_mieng"]; muc = int(m[min(int(k * FPS), len(m) - 1)])
                        elif k < loi["t1"] - loi["t0"] - 0.3:
                            muc = (0, 1, 2, 1, 0)[int(k * 15) % 5]
                        if mo and muc: f_ = mo
                    f_ = chuyen_dong.frame_dung(ten, ngam, f_, tt, muc, dang_noi)
                cy_f, co = theo_vi_tri(bc["chan"], x); chan_y = cy_f * H; co = round(co * 50) / 50
                cnv = cao_nv * co; h = hinh_nv(f_, cnv * co_tt, bc["mau"], lat)
                cx = x * W
                h_goc = h
                if dang_di is None:
                    h = chuyen_dong.bien_dang(h, tt, ten, dang_noi)
                s, ox = bong_chan(h_goc, cnv)
                the_gioi.paste(s, (int(cx - h_goc.width / 2 + ox), int(chan_y - s.height / 2)), s)
                the_gioi.paste(h, (int(cx - h.width / 2), int(chan_y - h.height + nhun)), h)
                # điện thoại rung: người đứng yên, chỉ hiện vạch rung nhỏ cạnh túi quần (3 đợt rung)
                for r in n["rung"]:
                    k_r = tt - r
                    if 0 <= k_r < 2.4 and (k_r % 0.8) < 0.5:
                        dr = ImageDraw.Draw(the_gioi, "RGBA"); y_t = chan_y - cnv * 0.50
                        ben = 1 if lat else -1      # phía túi có tay đút vào
                        x_t = cx + ben * (cnv * 0.12 + 0.005 * cnv * math.sin(k_r * 90))
                        goc_a = (-45, 45) if ben > 0 else (135, 225)
                        for j in range(3):
                            rr = cnv * (0.03 + 0.022 * j); hop = [x_t - rr, y_t - rr, x_t + rr, y_t + rr]
                            dr.arc(hop, *goc_a, fill=(20, 20, 20, 210), width=max(3, int(cnv * 0.013)))
                            dr.arc(hop, *goc_a, fill=(255, 255, 255, 240), width=max(1, int(cnv * 0.0065)))
                vi_tri[ten] = (cx, chan_y, cnv)
            if c["tien_canh_hien"] is not None: the_gioi.paste(c["tien_canh_hien"], (0, 0), c["tien_canh_hien"])

            # máy quay
            can = None
            for (a, ai) in c["can"]:
                if a <= tt: can = ai
            if can in vi_tri:
                mx, cy0, cnv = vi_tri[can]; kh = cnv * 0.62; my = cy0 - cnv * 0.80
            else:
                kh = bc["khung"] * H * (1 - 0.05 * tc / dai_canh)
                trong = [v for v in vi_tri.values() if 0 <= v[0] <= W] or [(W / 2, bc["chan"] * H if not isinstance(bc["chan"], list) else H * 0.75, cao_nv)]
                mx = sum(v[0] for v in trong) / len(trong); my = sum(v[1] - v[2] * 0.5 for v in trong) / len(trong) + kh * 0.06
                if len(trong) > 1:  # lùi máy cho đủ mọi nhân vật trong khung
                    rong_can = max(v[0] for v in trong) - min(v[0] for v in trong) + max(v[2] for v in trong) * 0.9
                    kh = max(kh, rong_can * CAO / RONG)
                    cao_can = max(v[1] for v in trong) - min(v[1] - v[2] for v in trong)
                    kh = max(kh, cao_can * 1.25)
                    my = (max(v[1] for v in trong) + min(v[1] - v[2] for v in trong)) / 2 + kh * 0.06
            goc = next(((a, g) for a, g in reversed(c["goc"]) if a <= tt), None)
            # đổi cỡ cảnh = cắt dứt khoát (như dựng phim thật), chỉ tiến/lùi/đặc tả mới trượt máy
            cat = goc is not None and goc != goc_truoc and goc[1] in ("toàn", "trung", "cận", "xa")
            goc_truoc = goc
            ai_di = any(a_ <= tt < b_ for n_ in c["nvs"].values() for a_, b_, _, _ in n_["di"])
            if goc:
                a, g = goc; p = min(1.0, max(0.0, (tt - a) / 2.0))
                p = p * p * (3 - 2 * p)
                if g == "toàn": kh = max(kh, H)
                elif g in ("trung", "cận", "đặc tả"):
                    # khung theo người đang nói (hoặc người duy nhất trong cảnh)
                    ai_ = (loi["ai"] if loi and loi["ai"] in vi_tri else None) or (next(iter(vi_tri)) if len(vi_tri) == 1 else None)
                    if ai_:
                        mx_, cy_0, cnv_ = vi_tri[ai_]
                        # (chiều cao khung, tâm khung tính từ chân) – trung: từ gối, cận: từ ngực, đặc tả: mắt
                        k_kh, k_y = {"trung": (0.95, 0.58), "cận": (0.58, 0.74), "đặc tả": (0.30, 0.86)}[g]
                        q = 1.0 if g != "đặc tả" else p
                        # chừa khoảng trống phía trước mặt người nói (hướng về người đối diện)
                        khac = [v[0] for t_, v in vi_tri.items() if t_ != ai_]
                        if khac and g != "đặc tả":
                            ban = min(khac, key=lambda x_: abs(x_ - mx_))
                            mx_ = mx_ + (1 if ban > mx_ else -1) * cnv_ * k_kh * RONG / CAO * 0.14
                        kh = kh + (cnv_ * k_kh - kh) * q; mx = mx + (mx_ - mx) * q; my = my + (cy_0 - cnv_ * k_y - my) * q
                    else: kh *= {"trung": 0.83, "cận": 0.65, "đặc tả": 0.5}[g]
                elif g == "tiến": kh *= 1 - 0.18 * p
                elif g == "lùi": kh *= 1 + 0.18 * p
                elif g == "trái": mx -= W * 0.12 * p
                elif g == "phải": mx += W * 0.12 * p
                # giữ một góc quá 6 giây mà không ai đi: đẩy máy vào thật chậm cho khỏi "chết hình"
                if g in ("toàn", "trung", "cận", "xa") and not ai_di and tt - a > 6:
                    kh *= 1 - 0.07 * min(1.0, (tt - a - 6) / 5)
            # máy cầm tay: trôi rất nhẹ
            mx += math.sin(tt * 0.71) * kh * 0.003; my += math.sin(tt * 0.53 + 1.3) * kh * 0.002
            if cam is None or canh_truoc is not c or cat:
                if canh_truoc is not c: c["cam0"] = mx
                cam = [mx, my, kh]
            else:
                k_ = 1 - (1 - 0.07) ** (25 / FPS); cam = [cam[0] + (mx - cam[0]) * k_, cam[1] + (my - cam[1]) * k_, cam[2] + (kh - cam[2]) * k_]
            canh_truoc = c
            ch_ = min(cam[2], H); cw_ = ch_ * RONG / CAO
            if cw_ > W: cw_ = W; ch_ = cw_ * CAO / RONG
            cx_ = min(max(cam[0], cw_ / 2), W - cw_ / 2); cy_ = min(max(cam[1], ch_ / 2), H - ch_ / 2)
            khung = the_gioi.crop((int(cx_ - cw_ / 2), int(cy_ - ch_ / 2), int(cx_ + cw_ / 2), int(cy_ + ch_ / 2))).resize((RONG, CAO), Image.BILINEAR)
            if mat_shot:   # cắt sang cận khuôn mặt; "đặc tả" thì đẩy dần vào đôi mắt
                khung = c["nen_mo"].copy()
                zoom, p_dt = 1.0, 0.0
                if goc and goc[1] == "đặc tả":
                    p_dt = min(1.0, max(0.0, (tt - goc[0]) / 3.0)); p_dt = p_dt * p_dt * (3 - 2 * p_dt); zoom = 1 + 0.75 * p_dt
                fm = hinh_nv(mat_shot, CAO * 0.96, bc["mau"], False)
                fm = chuyen_dong.bien_dang(fm, tt, mat_ai or "", bool(loi and loi["ai"] == mat_ai and not im_lang(loi["noi"]) and loi["t0"] <= tt < loi["t1"]))
                if zoom > 1.001: fm = fm.resize((int(fm.width * zoom), int(fm.height * zoom)), Image.BILINEAR)
                y_mat = CAO - fm.height + (CAO / 2 - (CAO - fm.height + fm.height * 0.36)) * p_dt
                khung.paste(fm, ((RONG - fm.width) // 2, int(y_mat)), fm)

            for t0, k in hu_sk:
                if k == "rung" and 0 <= tt - t0 < 0.6:
                    bien = int(14 * (1 - (tt - t0) / 0.6)); dx_, dy_ = rnd.integers(-bien, bien + 1, 2)
                    khung = khung.transform(khung.size, Image.AFFINE, (1, 0, dx_, 0, 1, dy_), resample=Image.BILINEAR)
            if dang_mua(tt, c["t0"]):
                khung = Image.blend(khung, den, 0.12); dm = ImageDraw.Draw(khung, "RGBA")
                for (gx, gy, v) in giot:
                    y_ = (gy + tt * 1400 * v) % CAO; x_ = (gx - tt * 200 * v) % RONG
                    dm.line([(x_, y_), (x_ - 6 * v, y_ + 30 * v)], fill=(200, 210, 230, int(110 * v)), width=2)
            khung.paste(den, (0, 0), toi_vien)
            for t0, k in hu_sk:
                if k == "chớp" and 0 <= tt - t0 < 0.4: khung = Image.blend(khung, Image.new("RGB", khung.size, (255, 255, 255)), 0.85 * (1 - (tt - t0) / 0.4))
            if loi and not im_lang(loi["noi"]):
                d = ImageDraw.Draw(khung); dong, hang = [], ""
                for tu in chu_phu_de(loi["noi"]).split():
                    thu = (hang + " " + tu).strip()
                    if d.textlength(thu, font=font) > RONG * 0.86: dong.append(hang); hang = tu
                    else: hang = thu
                dong.append(hang); y0 = CAO - int(40 * ty_le) - len(dong) * int(56 * ty_le)
                for j, hh in enumerate(dong):
                    d.text(((RONG - d.textlength(hh, font=font)) / 2, y0 + j * int(56 * ty_le)), hh, font=font, fill=(255, 255, 255), stroke_width=max(2, int(4 * ty_le)), stroke_fill=(0, 0, 0))
            mo = min(1.0, tc / 0.35, (dai_canh - tc) / 0.35)
            if mo < 1: khung = Image.blend(Image.new("RGB", khung.size), khung, max(mo, 0))
            ff.stdin.write(khung.tobytes())
            if f % 250 == 0: print(f"   {f}/{so_khung}")
    except BaseException:
        ff.kill()
        ff.wait()
        if os.path.exists(tmp_ra): os.unlink(tmp_ra)
        raise
    ff.stdin.close()
    if ff.wait() != 0 or not os.path.isfile(tmp_ra) or os.path.getsize(tmp_ra) == 0:
        raise RuntimeError("FFmpeg không xuất được phim")
    os.replace(tmp_ra, ra)
    print(f">> Xong: {ra} ({time.monotonic() - bat_dau:.1f}s)", flush=True)
    return ra

if __name__ == "__main__":
    cli = argparse.ArgumentParser(description="Xưởng Phim Hay – render 1.2")
    cli.add_argument("kich_ban", nargs="?", default=os.path.join(GOC_DU_AN, "du_an", "hai_mat", "kich_ban", "tap1.txt"))
    cli.add_argument("--quality", choices=CHE_DO, default="720p")
    cli.add_argument("--preview", action="store_true", help="Không tạo giọng TTS; vẫn có nhạc/hiệu ứng")
    cli.add_argument("--output")
    cli.add_argument("--check", action="store_true", help="Chỉ kiểm tra kịch bản và tài nguyên")
    args = cli.parse_args()
    RONG, CAO, FPS = CHE_DO[args.quality]
    nap_phim(args.kich_ban)
    if args.check:
        kiem_tra(doc_kich_ban(args.kich_ban))
        print("Kịch bản hợp lệ")
    else:
        lam_phim(args.kich_ban, preview=args.preview, output=args.output)
