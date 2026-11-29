# -*- coding: utf-8 -*-
"""Tách bảng tư thế trong kho/goc/ thành từng hình riêng (nền trong suốt) vào kho/tach/.
Hình loại 'đơn' được xóa nền, loại 'nền' giữ nguyên. Tạo thêm kho/xem_truoc.png để xem nhanh cả kho."""
import os, sys, re
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from scipy import ndimage

GOC = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(GOC, "cong_cu"))
from ve_kho import doc_danh_sach

KHO_GOC = os.path.join(GOC, "kho", "goc"); TACH = os.path.join(GOC, "kho", "tach")
os.makedirs(TACH, exist_ok=True)

def mat_na_nen(a):
    trang = (a.min(2) > 228) & ((a.max(2) - a.min(2)) < 22)
    nhan, _ = ndimage.label(trang)
    mep = set(np.unique(np.concatenate([nhan[0], nhan[-1], nhan[:, 0], nhan[:, -1]]))) - {0}
    return np.isin(nhan, list(mep))

def xoa_nen(im):
    a = np.asarray(im.convert("RGB")).astype(np.int16)
    alpha = ndimage.gaussian_filter((~mat_na_nen(a)).astype(np.float32), 0.8)
    out = Image.fromarray(np.dstack([a.astype(np.uint8), (alpha * 255).clip(0, 255).astype(np.uint8)]), "RGBA")
    return out

def tach(im, hang=2, cot=3):
    """Chia bảng thành lưới 2 hàng x 3 cột, mỗi ô lấy phần nhân vật lớn nhất, xóa nền."""
    rgba = xoa_nen(im); a = np.asarray(rgba); ket = []
    H, W = a.shape[:2]
    for r in range(hang):
        for c in range(cot):
            o = a[r * H // hang:(r + 1) * H // hang, c * W // cot:(c + 1) * W // cot].copy()
            vat = o[..., 3] > 40
            if vat.sum() < o.shape[0] * o.shape[1] * 0.01: continue
            nhan, n = ndimage.label(ndimage.binary_dilation(vat, iterations=4))
            if n > 1:
                dt = ndimage.sum(vat, nhan, range(1, n + 1)); giu = np.isin(nhan, [i + 1 for i in range(n) if dt[i] > dt.max() * 0.08])
                o[..., 3] = (o[..., 3] * giu).astype(np.uint8)
            h = Image.fromarray(o, "RGBA"); bb = h.getbbox()
            if bb: ket.append(h.crop(bb))
    return ket

def ghep_mieng(ten):
    """Hình miệng X_mB..F: chỉ lấy vùng miệng dán lên mặt gốc X để mặt không xê dịch khi đổi hình."""
    goc_p, moi_p = os.path.join(TACH, ten[:-3] + ".png"), os.path.join(TACH, ten + ".png")
    if not os.path.exists(goc_p): return
    bi, vi = Image.open(goc_p).convert("RGBA"), Image.open(moi_p).convert("RGBA")
    if vi.size != bi.size: vi = vi.resize(bi.size, Image.LANCZOS)
    b, v = np.asarray(bi).astype(float), np.asarray(vi).astype(float); H, W = b.shape[:2]
    d = np.abs(b[..., :3] - v[..., :3]).mean(2)
    y0, y1, x0, x1 = int(H * .45), int(H * .78), int(W * .3), int(W * .7)
    ys, xs = np.nonzero(d[y0:y1, x0:x1] > 35)
    if len(ys) < 20: return
    cy, cx = y0 + np.median(ys), x0 + np.median(xs)
    hy = min((ys.max() - ys.min()) / 2 + H * .04, H * .12); hx = min((xs.max() - xs.min()) / 2 + W * .05, W * .14)
    mk = Image.new("L", (W, H), 0); ImageDraw.Draw(mk).ellipse((cx - hx, cy - hy, cx + hx, cy + hy), fill=255)
    out = bi.copy(); out.paste(vi, (0, 0), mk.filter(ImageFilter.GaussianBlur(W * .012))); out.save(moi_p)
    print(f"- {ten}: đã ghép vùng miệng lên mặt gốc")

def lat(ten):
    for thu_muc in (TACH, KHO_GOC):
        p = os.path.join(thu_muc, ten + ".png")
        if os.path.exists(p): Image.open(p).transpose(Image.FLIP_LEFT_RIGHT).save(p)

def chinh_huong(ma):
    """Hình xoay 3/4 phải quay sang PHẢI (phần mềm tự lật khi cần quay trái)."""
    noi = os.path.join(TACH, ma + "_34_noi.png")
    if os.path.exists(noi):
        from ve_kho import hoi_huong
        h = hoi_huong(noi)
        print(f"- {ma}_34_noi: Gemini thấy quay {'phải' if h == 'phai' else 'trái' if h == 'trai' else '(không rõ)'}")
        if h == "trai":
            lat(ma + "_34_noi"); lat(ma + "_34_noi_mo")
    nghe = os.path.join(TACH, ma + "_34_nghe.png")
    if os.path.exists(nghe):
        from ve_kho import hoi_huong
        h = hoi_huong(nghe)
        print(f"- {ma}_34_nghe: Gemini thấy quay {'phải' if h == 'phai' else 'trái' if h == 'trai' else '(không rõ)'}")
        if h == "trai": lat(ma + "_34_nghe")

def hau_ky(moi):
    for ten in moi:
        if re.search(r"_m[B-H]$", ten): ghep_mieng(ten)
    for ma in {t.split("_34_")[0] for t in moi if "_34_" in t}: chinh_huong(ma)

def main():
    moi = []
    ds = {h["ten"]: h for h in doc_danh_sach()}
    for f in sorted(os.listdir(KHO_GOC)):
        if not f.endswith(".png"): continue
        ten = f[:-4]; loai = ds.get(ten, {}).get("loai", "đơn"); src = os.path.join(KHO_GOC, f)
        if loai == "nền": continue
        dau = os.path.join(TACH, ten + ".png")
        if os.path.exists(dau): continue   # đã tách rồi (có thể đã chỉnh tay) – chỉ tách hình mới hoặc vừa vẽ lại
        r = xoa_nen(Image.open(src)); a = np.asarray(r).copy()
        vat = a[..., 3] > 40
        nhan, n = ndimage.label(ndimage.binary_dilation(vat, iterations=4))
        if n > 1:
            dt = ndimage.sum(vat, nhan, range(1, n + 1))
            a[..., 3] = (a[..., 3] * np.isin(nhan, [i + 1 for i in range(n) if dt[i] > dt.max() * 0.08])).astype(np.uint8)
        r = Image.fromarray(a, "RGBA"); r.crop(r.getbbox()).save(dau); print(f"- {ten}: đã xóa nền")
        moi.append(ten)
    hau_ky(moi)
    # ảnh xem trước cả kho
    hinh = sorted(f for f in os.listdir(TACH) if f.endswith(".png"))
    if hinh:
        o = 220; cot = 8; W = Image.new("RGB", (cot * o, ((len(hinh) + cot - 1) // cot) * (o + 24)), (235, 235, 235)); d = ImageDraw.Draw(W)
        for i, f in enumerate(hinh):
            t = Image.open(os.path.join(TACH, f)); t.thumbnail((o - 10, o - 10))
            x, y = (i % cot) * o, (i // cot) * (o + 24)
            W.paste(t, (x + (o - t.width) // 2, y + (o - t.height) // 2), t); d.text((x + 6, y + o + 4), f[:-4], fill=(0, 0, 0))
        W.save(os.path.join(GOC, "kho", "xem_truoc.png"))

def danh_muc():
    """Ghi kho/danh_muc.json cho trang web: danh sách tư thế theo nhân vật và bối cảnh."""
    import json
    tach = sorted(f[:-4] for f in os.listdir(TACH) if f.endswith(".png") and not f.endswith("_mo.png") and not __import__("re").search(r"_m[A-H]\.png$", f))
    nen = sorted(f[:-4] for f in os.listdir(KHO_GOC) if f.startswith("nen_") and f.endswith(".png"))
    nv = {}
    for f in tach: nv.setdefault(f.split("_")[0], []).append(f)
    json.dump({"tu_the": nv, "nen": nen + ["pho_dem"]}, open(os.path.join(GOC, "kho", "danh_muc.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)

if __name__ == "__main__":
    main(); danh_muc()
