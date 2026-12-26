# Orbit 17 • Video tháo lắp

[Xem ngay video 1080p](../docs/media/orbit17-assembly.mp4) · [Bản lắp và hướng dẫn đi dây](../Chassis/Orbit17/Ban_giu_vo/README.md)

Kho Git chứa video đã nén trong `docs/media`, mã dựng, dữ liệu hình học và kết quả kiểm tra STEP. Các video gốc, mục lục, trang xem tương tác và ảnh trung gian trong thư mục này được tạo bằng các lệnh bên dưới.

Sau khi dựng cả hai video và tạo trang xem, mở `render_output/Xem_thao_lap.html` trong Chrome hoặc Edge. Giữ hai video MP4 cùng thư mục với trang xem. Nếu nhận bản ZIP, giải nén cả gói trước khi mở. Có thể phát trực tiếp từng MP4 trên điện thoại hoặc máy tính.

| Tệp | Nội dung |
|---|---|
| `Orbit17_final.mp4` | 1920 × 1080, 30 hình/giây, H.264, 04:16,8 |
| `Orbit17_preview.mp4` | 1280 × 720, 24 hình/giây, H.264, dài khoảng 04:12 |
| `Xem_thao_lap.html` | Tìm theo tên, chuyển qua lại cùng linh kiện, chọn tốc độ và lặp cảnh |
| `parts_manifest.json` | 233 khối, tâm và kích thước hộp bao, trục CAD và trục cảnh |
| `shots_final.json` | Danh sách khung hình 3D trước khi thêm khoảng dừng và phần lắp ngược |
| `Orbit17_final_chapters.json` | Điểm vào và ra của từng chương theo dòng thời gian video hoàn chỉnh |
| `verification.json` | Kết quả kiểm tra video và mã SHA-256 |

## Cách xem

Trong bản 1080p, đoạn tháo bắt đầu bằng vít nắp ở giây 03. Cụm vỏ trắng được nâng ở giây 14,3. Hai bánh bắt đầu ở giây 31,1 và phần tách linh kiện bên trong ở giây 38,4. Phần lắp bắt đầu lúc 02:08,4. Tại trang xem, chọn “Lắp” hoặc “Tháo” để lọc mục lục. Chọn “Xem cách lắp” khi đang tháo để chuyển đến cùng linh kiện ở chiều ngược lại.

Dấu trục trên phim theo hệ tọa độ đã xoay 180° quanh Z so với CAD. Mặt trước hướng +Y. Các cụm ở vị trí ngoài khung nhìn được đưa về góc cận riêng khi cần tháo tiếp. Màu sáng đánh dấu nhóm đang thao tác. Một số chi tiết che khuất được hạ độ đục còn 20%. Video không có âm thanh.

## Giới hạn của mô hình

- Nắp trên che khay pin. Mặt trước gồm hai mắt trang trí. Không bổ sung loa, đèn LED hoặc OLED.
- Khay và ba viên pin thuộc một khối. Viền cam đúc liền sàn điện tử. Hai bánh đường kính 80 mm chỉ có vai trò minh họa lắp ráp. Gói này không thay đổi thiết kế in.
- Dây nguồn được mô phỏng theo 16 tư thế CAD và chiều dài đường tâm. Những dây khác rút dần dọc tuyến để người xem thấy đường đi dây. Dây rút được ẩn khi cắt và hiện lại khi lắp mới. Vòng quay vít chỉ biểu thị thao tác vặn. Ren thật, lẫy, keo, khóa khớp bánh và dụng cụ không được mô phỏng chi tiết.
- Kiểm tra giao khối dùng STEP ở các tư thế rời rạc. Mô hình chưa kiểm chứng dung sai chế tạo, khoảng trống cho tay và dụng cụ hoặc biến dạng dây thật. Khi thao tác, ngắt nguồn, đỡ chắc các cụm và xác nhận loại khóa, đầu nối thực tế.

## Chạy lại

Dùng Python 3, Blender 4.3.2 và FFmpeg 8.1.2 có ffprobe, libx264, drawtext. Máy đã thử dùng EEVEE Next, font `C:/Windows/Fonts/segoeuib.ttf`. Mở PowerShell tại thư mục chứa `Chassis` và `render_output`. Nếu Blender chưa có trong PATH, thêm `--blender "đường dẫn tới blender.exe"` hoặc đặt biến `BLENDER_EXE`.

```powershell
python render_output/render_disassembly.py --preview
python render_output/render_disassembly.py --final
python render_output/make_player.py
python render_output/verify_video.py
```

Có thể chạy Blender trực tiếp nếu có trong PATH.

```powershell
blender -b --factory-startup --python-exit-code 1 -P render_output/render_disassembly.py -- --preview
```

Mặc định dùng `Chassis/Orbit17/Ban_giu_vo/lap.glb`, `checks.json` và `opening.json`. Nếu di chuyển bộ dữ liệu, truyền `--input "đường dẫn tới lap.glb"`. Script kiểm tra SHA-256 với bản đã duyệt. Để dùng mẫu CAD khác, cần kiểm tra và xây dựng lại ánh xạ thao tác. File STEP trong gói phục vụ kiểm tra giao khối.

- `--preview --proof --output render_output/proof` tạo ba hình mỗi cảnh để kiểm tra bố cục.
- `--preview --only lift_78 release_plug stow_plug --output render_output/detail` tạo riêng các khung hình khi tháo giắc.
- `--frames-only` tách bước dựng hình. Sau đó thêm `--encode-only` vào lệnh cùng cấu hình để ghép phim.
- `--font` nhận đường dẫn tệp TTF hỗ trợ tiếng Việt. `--output` đặt thư mục xuất khác.
- Chạy lại cùng cấu hình để tiếp tục từ bộ nhớ đệm. Khi đổi mã hình học, thiết lập render hoặc mẫu đầu vào, chọn thư mục xuất mới. Kiểm tra JPEG lỗi nếu lần chạy trước bị ngắt giữa lúc ghi một ảnh.
- Để mã hóa từng nhóm cảnh như bản giao, dùng `python render_output/encode_blocks.py final` và `python render_output/encode_blocks.py preview` sau khi có các khung hình. Chương trình có thể chờ các nhóm khung hình tiếp theo trong lúc Blender chạy.

## Kiểm tra hình học

Các tệp `collision_24.json`, `collision_30.json`, `flex_24.json` và `flex_30.json` ghi kết quả. Để chạy lại, dùng môi trường Python có NumPy và cadquery-ocp-novtk 7.9.3.1.1. Các phụ thuộc này chỉ cần cho bước kiểm tra STEP.

```powershell
foreach ($fps in 24,30) {
    python render_output/check_motion.py --fps $fps --report "render_output/collision_$fps.json"
    python render_output/check_lead.py --fps $fps --report "render_output/flex_$fps.json"
}
```

Bộ kiểm tra dùng hộp bao để chọn những cặp cần xét, sau đó tính thể tích phần chung của khối STEP, ngưỡng 0,00001 mm³. Mỗi tốc độ có 58 thao tác cứng, cộng kiểm tra riêng cho vỏ và dây nguồn khi nâng, tách và hạ giắc. Các cảnh rút dây dọc tuyến cố định và cắt dây rút là hình minh họa. Phần lắp dùng chính các tư thế đã kiểm tra theo thứ tự ngược.
