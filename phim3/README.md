# Phim Hay 3.0 · Nam ở sân bay B7

Dán kịch bản tiếng Việt, chọn dọc hoặc ngang và bấm **Dựng video MP4**. Nút **Nạp mẫu** đưa lại kịch bản Nam ở sân bay. Bản thử dùng một nhân vật, một phông nền, tám hình đi bộ và bốn dáng trò chuyện. Kịch bản khác vai sẽ có cảnh báo để bạn quyết định có cho Nam đọc thay hay không.

## Mở trên máy tính

Windows 64-bit cần Python 3.11 hoặc 3.12 có pip và venv. Giải nén trọn gói và mở **MO_PHIM_HAY.cmd** trong thư mục phim3. Giữ cửa sổ lệnh mở. Trình duyệt tự mở http://127.0.0.1:8763 trên máy này. Nếu cổng bận, kiểm tra xem đã mở ứng dụng ở cửa sổ khác chưa.

Trên Linux với Python 3.12, chạy trong thư mục phim3 của kho.
```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python studio.py
```
Cần Internet để cài thư viện và tải giọng Piper vi_VN-vais1000-medium lần đầu. Gói này dùng FFmpeg từ imageio-ffmpeg. Nếu kho có nhạc MP3 trong nhac/, cần thêm ffmpeg trong PATH để bộ âm thanh cũ đọc được file. Giọng VieNeu tùy chọn cần cài vieneu vào môi trường .venv riêng, có thể cần tải thêm mô hình. Mặc định dùng giọng tổng hợp Piper đã chỉnh tốc độ như bản mẫu. Kiểm tra quyền sử dụng giọng và các thư viện trước khi phân phối thương mại.

## Cách soạn
Có thể dán một đoạn lời kể hoặc theo mẫu sau.

```text
TÊN: Chuyến bay đầu tiên
CẢNH: Sân bay B7
Nam [kéo vali]
Nam (vẫy tay): Chào mọi người!
Nam: Mình là Nam.
Nam (gãi đầu): Sao mình không thấy vali đâu cả?
Nam (cười): Hóa ra mình đang kéo nó!
```

Đặt mỗi chỉ dẫn trên một dòng. Nam tự chọn tư thế theo từ khóa khi không có ngoặc. Dùng “vẫy tay”, “bối rối”, “gãi đầu”, “cười” hoặc lời bình thường. Tỷ lệ, độ phân giải, nhạc và phụ đề chọn ở giao diện. Tiêu đề hiện ở đoạn kéo vali. Tắt mở đầu nếu muốn nói ngay và bỏ dòng kéo vali. 1080p nội suy từ khung dựng 720p. Đồng bộ miệng dựa trên biên độ lời thoại.

## Phim dài và lưu dữ liệu

Mỗi đoạn được tạo riêng thành MKV tạm có tiếng PCM. FFmpeg nối các đoạn, trộn nhạc rồi ghi MP4 H.264/AAC 24 hình/giây. Thời lượng theo giọng đọc. Thời gian, dung lượng trống và khả năng xử lý của máy quyết định giới hạn thực tế. Phần mềm không gửi kịch bản lên GitHub. Bản nháp nằm trong trình duyệt và cấu hình lần dựng mới nhất nằm ở PhimHay3/last.json dưới thư mục người dùng. Phim ở PhimHay3/video và giọng cùng các đoạn ở PhimHay3/cache. Giữ cache nếu muốn dựng tiếp. Sau gián đoạn hãy mở lại và bấm dựng cùng nội dung và lựa chọn. Đoạn dở sẽ dựng lại. Muốn giải phóng bộ nhớ đĩa có thể xóa cache khi đã đóng phần mềm, lần sau cần tải lại giọng.

Chạy python test_studio.py để thử trình phân tích và phụ đề. Bản này chạy cục bộ và sử dụng phan_mem/am_thanh.py từ kho gốc. Chưa tích hợp vào trang GitHub Pages hay nút Làm hết của nhánh main.
