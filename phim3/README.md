# Phim Hay 3.4 · Chuyện du học

Dán lời kể hoặc kịch bản, chọn khung dọc hay ngang rồi bấm **Dựng video MP4**. Nút **Nạp mẫu** đưa lại phim Vali của Nam. Trên máy tính, các lựa chọn xuất ở giao diện thay cho các dòng cấu hình điện thoại.

## Dựng từ điện thoại trên GitHub

**Kho công khai.** Kịch bản sẽ lưu công khai trong lịch sử Git kể cả sau khi sửa. Người có quyền đọc và đăng nhập có thể tải bản xuất. Chỉ dùng nội dung được phép công khai. Với hồ sơ, thông tin học viên hay bản thảo riêng, hãy dùng bản máy tính.

1. Đăng nhập tài khoản có quyền ghi, mở [sửa DIEN_THOAI.txt](https://github.com/kenhgt247/Phim-hay/edit/phim-hay-3.0/phim3/DIEN_THOAI.txt) trong Safari hoặc Chrome.
2. Thay mẫu bằng kịch bản mới. Giữ dòng KHUNG và chọn 9:16 hoặc 16:9. Chọn 720p hoặc 1080p. Có thể thêm PHỤ ĐỀ: tắt và NHẠC: tắt. Nhấn Commit changes và lưu thẳng vào nhánh phim-hay-3.0.
3. Mở [Actions](https://github.com/kenhgt247/Phim-hay/actions?query=branch%3Aphim-hay-3.0), chọn đúng lần chạy Phim Hay 3.4. Khi thành công, tải gói Phim-Hay trong Artifacts và giải nén lấy MP4. Tệp giữ 3 ngày. Giới hạn một lượt là 180 phút xử lý, phụ thuộc tài nguyên GitHub. Cảnh hoặc vai không hỗ trợ sẽ dừng lượt dựng. Xem nhật ký, sửa dòng đó rồi lưu lại.

## Mở trên máy tính

Windows 64-bit cần Python 3.11 hoặc 3.12 có pip và venv. Giải nén trọn gói và mở **MO_PHIM_HAY.cmd** trong thư mục vừa giải nén. Giữ cửa sổ lệnh mở. Trình duyệt tự mở http://127.0.0.1:8763 trên máy này. Nếu cổng bận, kiểm tra xem đã mở ứng dụng ở cửa sổ khác chưa.

Trên Linux với Python 3.12, chạy trong thư mục phim3 của kho.
```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python studio.py
```
Cần Internet để cài thư viện và tải giọng Piper vi_VN-vais1000-medium lần đầu. Gói này dùng FFmpeg từ imageio-ffmpeg. Nếu kho có nhạc MP3 trong nhac/, cần thêm ffmpeg trong PATH để bộ âm thanh cũ đọc được file. Giọng VieNeu tùy chọn cần cài vieneu vào môi trường .venv riêng, có thể cần tải thêm mô hình. Mặc định dùng giọng tổng hợp Piper đã chỉnh tốc độ như bản mẫu. Kiểm tra quyền sử dụng giọng và các thư viện trước khi phân phối thương mại.

## Kịch bản mẫu trên điện thoại

```text
KHUNG: 9:16
CHẤT LƯỢNG: 720p
NHẠC: ấm áp
TÊN: Vali của Nam
CẢNH: Sân bay B7
Nam [kéo vali]
Nam (vẫy tay): Mẹ ơi, con đến nơi rồi!
CẢNH: Phòng khách
Mẹ (điện thoại): Thế con mở vali chưa?
Bố (ngạc nhiên): Mẹ lại giấu gì trong đấy à?
Cô Tám (cười): Tôi chỉ gửi nhờ có một tí thôi!
CẢNH: Ký túc xá
Nam (bối rối): Một tí mà sao con tìm mãi chẳng thấy quần áo đâu?
```

Mỗi lời thoại một dòng. KỂ do Nam đọc. Có thể ghi “Mẹ (cười, gật đầu)” trước dấu hai chấm hoặc để máy chọn theo từ khóa. Nam có thêm cảnh đi bộ kéo vali. Tên phim xuất hiện trong đoạn đi bộ. Khung ngang có thể ghép hai vai cạnh nhau. 1080p phóng lớn từ 720p. Miệng mở theo âm lượng, chưa khớp từng âm vị. Bốn sắc giọng mặc định dùng chung một giọng Piper chỉnh cao độ và tốc độ. VieNeu là tùy chọn thử nghiệm riêng trên máy tính.

- 25 bối cảnh gồm Sân bay B7, Sân nhà, Phòng khách, Bếp nhà, Phòng ngủ, Băng chuyền hành lý, Máy bay, Đại học, Lớp học, Thư viện, Ký túc xá, Văn phòng du học, Căng tin, Chợ đêm, Nhà hàng, Bếp nhà hàng, Cửa hàng tiện lợi, Tàu điện, Đường phố, Bệnh viện, Ngân hàng, Công viên, Đón taxi, Lễ tốt nghiệp, Chợ Tết.
- 9 tư thế mỗi vai gồm bình thường, vẫy tay, chỉ tay, tức giận, lo lắng, ngạc nhiên, cười, điện thoại, suy nghĩ.
- 8 kiểu chuyển động gồm nhẹ nhàng, gật đầu, lắc đầu, nghiêng đầu, giật mình, nhún vai, cúi đầu, nhấn mạnh. Các chuyển động áp dụng lên cả lớp nhân vật. Có 36 hình tư thế ghép thành 288 tổ hợp.

## Phim dài và lưu dữ liệu

Mỗi đoạn được tạo riêng thành MKV tạm có tiếng PCM. FFmpeg nối các đoạn, trộn nhạc rồi ghi MP4 H.264/AAC 24 hình/giây. Thời lượng theo giọng đọc. Thời gian, dung lượng trống và khả năng xử lý của máy quyết định giới hạn thực tế. Bản máy tính không gửi kịch bản lên GitHub. Bản nháp nằm trong trình duyệt và cấu hình lần dựng mới nhất nằm ở PhimHay3/last.json dưới thư mục người dùng. Phim ở PhimHay3/video và giọng cùng các đoạn ở PhimHay3/cache. Giữ cache nếu muốn dựng tiếp. Sau gián đoạn hãy mở lại và bấm dựng cùng nội dung và lựa chọn. Đoạn dở sẽ dựng lại. Muốn giải phóng bộ nhớ đĩa có thể xóa cache khi đã đóng phần mềm, lần sau cần tải lại giọng.

Chạy python test_studio.py để thử trình phân tích và phụ đề. Bản này chạy cục bộ và sử dụng phan_mem/am_thanh.py từ kho gốc. Chưa tích hợp vào trang GitHub Pages hay nút Làm hết của nhánh main.
