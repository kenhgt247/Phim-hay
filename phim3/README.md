# Phim Hay 4.1 · Xưởng phim

## Có gì mới ở 4.1

- **Kiểm tra máy trước:** chạy **KIEM_TRA_MAY.cmd** để biết máy có chạy được giọng Piper và VieNeu không. Máy thiếu lệnh AVX (ví dụ Pentium G4400) có thể không chạy được giọng AI.
- **Giọng đọc chạy riêng:** nếu bộ giọng làm sập, phần mềm không tắt mà báo "chọn bộ giọng khác".
- **Đạo diễn tự động:** mỗi cảnh hội thoại mở bằng toàn cảnh hai người, câu cảm xúc mạnh (tức giận, lo lắng, ngạc nhiên) dùng cận cảnh, người nói lâu thì đổi sang cận. Khổ dọc cũng có cảnh hai người. Muốn ép góc máy: `Mẹ (cận cảnh, lo lắng): ...`, `Bố (toàn cảnh): ...`.
- **Người nghe có phản ứng:** thở, gật đầu, nghiêng về phía người nói; mọi vai đều chớp mắt.
- **Thêm nhân vật không cần sửa mã:** bấm **+ Nhân vật** trên máy tính, tải ảnh lưới 3×3 tư thế, bấm vào miệng 9 ô và hai mắt, đặt tên, chọn giọng rồi lưu. Ảnh nền trắng được tự xóa nền. Nhân vật tự thêm lưu trong thư mục PhimHay3/nhan_vat.
- **Tên kênh trên phim** sửa được trong mục Giọng đọc và âm thanh.
- Bốn vai có sẵn nay nằm trong tệp `nhan_vat.json` thay vì viết cứng trong mã.

Giải nén toàn bộ thư mục trên máy Windows 64 bit có Python 3.12 hoặc 3.11. Giữ cửa sổ lệnh mở khi sử dụng. Cần Internet để cài thư viện và tải mô hình giọng lần đầu. Máy tính dựng và giữ phim. Điện thoại chỉ cần trình duyệt.

## Dựng từ điện thoại

1. Kết nối máy tính và điện thoại vào cùng Wi-Fi riêng tin cậy. Chạy **DIEN_THOAI.cmd** trên máy tính. Nếu được hỏi, chỉ cho phép kết nối mạng riêng. Trình duyệt máy tính mở tại http://127.0.0.1:8764.
2. Chọn **Ghép điện thoại** trên máy tính. Quét QR bằng camera trong hai phút. Nếu có nhiều địa chỉ hãy chọn địa chỉ Wi-Fi. Mỗi QR chỉ dùng được một lần. Nếu mạng chặn liên lạc giữa các thiết bị, hãy dùng trực tiếp trên máy tính.
3. Xóa mẫu, dán toàn bộ kịch bản vào ô soạn, chọn dọc hoặc ngang rồi bấm **Dựng phim MP4**. Khi hoàn tất, xem và bấm **Tải MP4**. Trên iPhone có thể mở phim trong Tệp và chọn Chia sẻ rồi Lưu video. Nếu điện thoại ngủ, mở lại trang để kiểm tra. Máy tính phải tiếp tục chạy.
4. Đóng cửa sổ lệnh để ngắt các thiết bị. Lần sau quét mã mới. Muốn chỉ dùng trên máy tính hãy chạy **MO_PHIM_HAY.cmd**.

Kết nối nội bộ HTTP không mã hóa. Không chia sẻ mã QR, không mở cổng Internet. Máy đã ghép có thể gửi yêu cầu dựng và xem phim mới nhất trong phiên chung. Bản nháp tự lưu trên trình duyệt của từng thiết bị. Phần mềm này không đưa kịch bản lên GitHub.

## Kịch bản và diễn xuất

Dán nội dung như trong MAU.txt. Mỗi dòng bắt đầu bằng tên vai, có thể kèm chỉ dẫn trong ngoặc rồi đến dấu hai chấm và lời nói. Dùng KỂ cho lời của Nam. Ghi CẢNH trước khi đổi bối cảnh. Dùng Nam [kéo vali] trên dòng riêng để thêm đoạn đi bộ. Khi dán, các dòng KHUNG, NHẠC, CHẤT LƯỢNG và PHỤ ĐỀ được chuyển sang cài đặt tương ứng.

Có 25 cảnh và 4 vai có sẵn, thêm vai mới bằng trang **+ Nhân vật**. Mỗi vai có 9 hình tư thế kết hợp 8 chuyển động. Chọn ảnh, biểu cảm và chuyển động rồi bấm chèn để thêm lời tại con trỏ. Hình minh họa phản ánh lựa chọn trong thư viện. Nhân vật là hoạt hình 2D. Miệng mở theo âm lượng.

## Chọn giọng

Piper dùng một mô hình tiếng Việt vais1000 đã điều chỉnh cao độ và tốc độ. Để dùng bốn giọng riêng, chạy **CAI_GIONG_RIENG.cmd**, đợi báo cài xong rồi mở phần mềm và chọn VieNeu. Chọn lần lượt ảnh từng vai để đổi giọng hoặc bấm nghe thử. Mặc định Mẹ dùng Đoan Trang, Bố dùng Xuân Vĩnh, Cô Tám dùng Ngọc Huyền, Nam dùng Hải Đăng. VieNeu tải thêm mô hình và cần nhiều tài nguyên hơn. Nếu máy yếu, chọn Piper. Kiểm tra điều kiện sử dụng mô hình trước khi khai thác thương mại.

## Lưu trữ và kiểm tra

Xuất H.264/AAC, 24 hình/giây. Cỡ 1080p phóng lớn từ 720p. Mỗi yêu cầu tối đa 8 MB, thời lượng tùy lời thoại, ổ đĩa và sức máy. Dữ liệu giữ trong thư mục PhimHay3 của tài khoản máy tính để dùng lại mô hình cũ. Video nằm ở video, bản dựng gần nhất ở last.json, các đoạn và giọng ở cache. Giữ cache để dựng tiếp khi bị gián đoạn bằng cách gửi lại cùng kịch bản và lựa chọn.

Trong mã nguồn GitHub, chạy từ thư mục phim3 trên nhánh phim-hay-4.1. Dùng python -m pip install -r requirements.txt rồi python studio.py --wifi. Kiểm tra bằng python -m unittest test_studio test_wifi test_41. Tệp DIEN_THOAI.txt và cloud.py là công cụ cũ của 3.4, không cần sửa chúng để chạy ứng dụng 4.1.
