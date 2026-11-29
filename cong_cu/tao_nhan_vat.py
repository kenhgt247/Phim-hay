# -*- coding: utf-8 -*-
"""Thêm một nhân vật mới vào kho chung của xưởng phim.

Ghi vào xuong/nhan_vat.json và thêm vào danh_sach_hinh.txt trọn bộ hình cần vẽ:
  dáng đứng chính diện (+ miệng mở), 6 tư thế chung, 6 khuôn mặt cận, 3 hình xoay 3/4 để đối thoại,
  5 hình miệng cho khuôn mặt cận đầu tiên. Dáng đi và nháy mắt do cong_cu/ve_chuyen_dong.py vẽ sau.
In ra danh sách tên hình (một dòng, cách nhau dấu phẩy) để workflow truyền cho ve_kho.py.

Cách dùng:
  python cong_cu/tao_nhan_vat.py --ten "Cô Hoa" --gioi nữ --giong "Ngọc Huyền" \
      --mo-ta "cô giáo làng khoảng 30 tuổi, tóc dài buộc thấp, áo dài trắng" [--phim hai_mat]
"""
import argparse, json, os, re, sys, unicodedata

GOC = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
THU_VIEN = os.path.join(GOC, "xuong", "nhan_vat.json")
DANH_SACH = os.path.join(GOC, "danh_sach_hinh.txt")

GIU = ("Vẽ lại ĐÚNG nhân vật trong ảnh mẫu: giữ nguyên khuôn mặt, kiểu tóc, quần áo, giày dép, màu sắc, tỷ lệ cơ thể và nét vẽ. "
       "Chỉ vẽ MỘT nhân vật, toàn thân từ đầu đến chân, đứng giữa khung, chừa khoảng trắng xung quanh, nền trắng trơn, không bóng đổ, không chữ. ")
XOAY = ("Nhân vật xoay người góc 3/4 sang PHẢI: thân và mặt hướng về phía bên phải khung hình (như đang nhìn một người đứng bên phải), "
        "vẫn thấy rõ cả hai mắt và khuôn mặt, vai bên phải hơi lùi ra sau. ")
MO = ("Giữ nguyên hoàn toàn nhân vật trong ảnh mẫu: cùng tư thế, khuôn mặt, quần áo, màu sắc, nét vẽ, kích thước và vị trí trong khung, nền trắng trơn. "
      "Chỉ thay đổi duy nhất cái miệng: miệng hé mở như đang nói chuyện. Không thay đổi gì khác.")
NGHE = ("Giữ nguyên hoàn toàn nhân vật trong ảnh mẫu: cùng góc xoay người 3/4, cùng hướng mặt và hướng nhìn, khuôn mặt, tóc, quần áo, màu sắc, nét vẽ, "
        "kích thước và vị trí trong khung, nền trắng trơn. Chỉ thay đổi: hạ bàn tay đang đưa ra xuống, buông tự nhiên dọc thân; miệng ngậm; "
        "nét mặt chăm chú lắng nghe người đối diện. Không thay đổi gì khác, không xoay người ra phía trước.")
MIENG = {
    "B": "miệng hé rất nhẹ, hai hàm răng gần khép lại, như đang nói phụ âm \"t\", \"đ\", \"s\"",
    "C": "miệng mở vừa phải, thấy hàng răng trên, khóe miệng hơi kéo ngang, như đang nói \"e\", \"ê\"",
    "D": "miệng mở to tự nhiên, thấy lưỡi và răng trên, như đang nói chữ \"a\"",
    "E": "môi tròn lại, miệng mở vừa thành hình chữ O, như đang nói \"o\", \"ô\"",
    "F": "môi chu lại tròn và nhỏ, chỉ hở một khe nhỏ, như đang nói \"u\", \"ư\"",
}

def ma_hop_le(s):
    s = unicodedata.normalize("NFD", s.replace("đ", "d").replace("Đ", "D")).encode("ascii", "ignore").decode().lower()
    s = re.sub(r"[^a-z0-9]+", "", s.replace("đ", "d"))   # không dấu cách/gạch dưới: kho hình nhóm theo phần trước dấu "_"
    return s[:16]

def khoi_hinh(ma, mo_ta):
    """Các mục danh_sach_hinh.txt cho một nhân vật mới, theo đúng thứ tự vẽ (ảnh mẫu luôn vẽ trước)."""
    m = [f"\n# ======================= NHÂN VẬT: {ma} =======================",
         f"## {ma}_tao | mẫu: | loại: đơn", f"{{TAO}} {mo_ta}", "",
         f"## {ma}_tao_mo | mẫu: {ma}_tao | loại: đơn", MO, "",
         f"## {ma}_bang | mẫu: {ma}_tao | loại: bảng", "{BANG} {BANG_CHUNG}", "",
         f"## {ma}_bang_mat | mẫu: {ma}_tao | loại: bảng",
         "{MAT} 1. Bình thường, hơi mỉm cười  2. Nghiêm nghị, lạnh lùng  3. Tức giận  4. Buồn, mắt rưng rưng  5. Ngạc nhiên  6. Lo lắng", "",
         f"## {ma}_34_noi | mẫu: {ma}_tao | loại: đơn",
         GIU + XOAY + "Đứng thẳng tự nhiên, đang nói chuyện: một tay hơi đưa ra phía trước ngang hông như đang giải thích, tay kia buông tự nhiên, miệng ngậm.", "",
         f"## {ma}_34_noi_mo | mẫu: {ma}_34_noi | loại: đơn", MO, "",
         f"## {ma}_34_nghe | mẫu: {ma}_34_noi | loại: đơn", NGHE, ""]
    for k, mo in MIENG.items():
        m += [f"## {ma}_bang_mat_1_m{k} | mẫu: {ma}_bang_mat_1 | loại: mặt",
              "Giữ nguyên hoàn toàn ảnh mẫu: cùng khuôn mặt, tóc, quần áo, ánh mắt, lông mày, biểu cảm, ánh sáng, màu sắc, nét vẽ, kích thước và vị trí trong khung, "
              "nền trắng trơn. Chỉ thay đổi duy nhất cái miệng: " + mo + ". Không thay đổi gì khác.", ""]
    ten = [f"{ma}_tao", f"{ma}_tao_mo", f"{ma}_bang", f"{ma}_bang_mat", f"{ma}_34_noi", f"{ma}_34_noi_mo", f"{ma}_34_nghe"] + \
          [f"{ma}_bang_mat_1_m{k}" for k in MIENG]
    return "\n".join(m) + "\n", ten

def main():
    cli = argparse.ArgumentParser()
    cli.add_argument("--ma", default="")
    cli.add_argument("--ten", required=True)
    cli.add_argument("--mo-ta", required=True)
    cli.add_argument("--gioi", default="nam")
    cli.add_argument("--giong", default="")
    cli.add_argument("--phim", default="")
    a = cli.parse_args()
    ma = ma_hop_le(a.ma or a.ten)
    if not ma: sys.exit("Tên nhân vật không hợp lệ")
    lib = json.load(open(THU_VIEN, encoding="utf-8")) if os.path.exists(THU_VIEN) else {}
    if ma in lib: sys.exit(f"Đã có nhân vật mã '{ma}' trong kho. Đặt mã khác.")
    giong = a.giong or ("Ngọc Huyền" if a.gioi.strip().lower() in ("nữ", "nu", "female") else "Quốc Tuấn")
    lib[ma] = {"ten": a.ten, "gioi": a.gioi, "giong": giong, "mau": ma + "_tao", "mo_ta": a.mo_ta.strip()}
    json.dump(lib, open(THU_VIEN, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    khoi, ten = khoi_hinh(ma, a.mo_ta.strip())
    if f"## {ma}_tao |" not in open(DANH_SACH, encoding="utf-8").read():
        open(DANH_SACH, "a", encoding="utf-8").write(khoi)
    if a.phim:
        p = os.path.join(GOC, "du_an", re.sub(r"[^a-z0-9_]", "", a.phim.lower()), "phim.json")
        if os.path.exists(p):
            cf = json.load(open(p, encoding="utf-8")); cf.setdefault("vai", {})[a.ten] = ma
            json.dump(cf, open(p, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(",".join(ten))

if __name__ == "__main__":
    main()
