# Orbit 17 · Bản lắp trong video tháo lắp

[Ảnh dựng từ bản lắp mới](Khop_mau.png) · [Trình xem 3D](Xem_Orbit17.html) · [Bản lắp STEP](Orbit17_Giu_vo.step)

Dùng bộ này khi cần lắp mạch và dây trong vỏ Orbit 17. Hình học và vị trí của cả 20 chi tiết in trùng với khung gốc. Vỏ trắng, đai cam, đáy than chì, mặt nạ, hai mắt trang trí, cửa USB, công tắc, nắp pin, khe thoáng và các lỗ vít giữ nguyên. Hai bánh Ø80 là vật tư có sẵn của bạn. Vân lốp và đường viền vành trong CAD mô phỏng bánh trên ảnh.

**Gửi xưởng [11 mẫu STL](../STL/) cùng [phiếu in](../PHIEU_IN.txt)**. Bản lắp STEP có cả linh kiện mua sẵn. Không in bánh, vít, dây hay mạch từ STEP. Nếu đã in khung V2.1, giữ lại các chi tiết đó.

## Cách xem

[Xem video tháo lắp Orbit 17 (MP4, 1080p)](../../../docs/media/orbit17-assembly.mp4) · Tháo giắc nguồn ở **00:17**, nhấc ESP32 ở **01:06** và bắt đầu lắp lại từ đế ở **02:08**.

Mở Xem_Orbit17.html bằng Chrome hoặc Edge có WebGL 2. Tệp hoạt động ngoại tuyến. Kéo để xoay, cuộn để phóng to và chọn Đặt lại để đóng vỏ.

- **Nguyên bộ** hiển thị ngoại hình theo ảnh, gồm cả đầu vít đen thấp. Màu vật liệu ở cửa USB và khe gió phụ thuộc linh kiện thực tế.
- **Ẩn vỏ** cho thấy đế mạch, gá động cơ, trụ, khay pin và các tuyến dây bên trong.
- **Dây nối** cho phép chọn từng tuyến, xem hai đầu và chiều dài đường tâm. Màu hỗ trợ nhận diện. Bản kín dùng dây bọc tối màu.
- **Ốc vít** cho phép lọc theo vít thân, vít nắp, tán, long đen và cữ kê.
- **Nhấc vỏ 78 mm · Tháo giắc** hiển thị tư thế bảo trì sau khi tháo bốn vít thân. Chọn “Bó nguồn tháo vỏ” để quan sát riêng đoạn dây uốn.

## Lắp để giữ mặt trên giống ảnh

| Vị trí | Phụ kiện trên mô hình | Lưu ý |
|---|---|---|
| Bốn góc thân | 4 vít đầu thấp đen M3 × 100, 4 tán M3, 4 long đen | Vít luồn từ trên qua cụm dày 95 mm. Long đen và tán nằm bên dưới |
| Nắp pin | 2 vít đầu thấp đen M3 × 40 và 2 tán trong thanh giữ | Lắp từ phía trên, đúng hai lỗ cũ |
| Hai mặt bích NEMA 17 | 8 vít M3 × 8 | Chừa 3 mm ăn ren sau bích 5 mm, đối chiếu động cơ thật |
| Hai chân gá | 8 vít M3 × 12, 8 tán và 8 long đen | Kiểm tra khe với bánh và khớp Ø5 |
| GY-521 | 2 vít M3 × 14, 2 cữ cao 4, 2 tán và 2 long đen | Đo hàng lỗ trên bo thật |
| ESP32, A4988 và LM2596 | 14 vít M3 × 16, 14 cữ cao 6, 14 tán và 14 long đen | Đối chiếu vị trí cọc và tâm lỗ trên các đế |

Ưu tiên bảng trên và [Phu_kien.csv](Phu_kien.csv) cho bản này. Bỏ phương án bốn ty ren có tán nhô lên mặt trên ở bản trước. Sáu đầu vít nhìn từ trên có kích thước mô phỏng Ø6 × 1,5 mm. Kiểm tra nguồn mua đầu thấp, chiều dài dưới đầu và phần ren cuối trước khi chốt. Thân ren được giản lược thành trụ Ø3. Không cần khoan hoặc khoét thêm vỏ.

## Đi dây và tháo vỏ

1. Gắn gá NEMA và IMU ở tầng dưới. Luồn hai bó motor qua hai khe đáy và khe bên của sàn cam, bó I²C qua khe giữa. Kiểm tra đầu giắc trước khi chốt hai tầng. Nếu giắc lớn hơn khe, luồn trước khi gắn đầu giắc.
2. Đặt đế ESP32 30 chân quay cổng USB ra trước. Gắn hai đế A4988 và LM2596 thường. Cố định vùng gom dây phía sau bằng miếng dán cách điện dự kiến 20 × 8 × 0,8 mm. Khối PowerSplice chừa vùng 21 × 9 × 12,2 mm. Dùng đế màu tối và gen tối tại vị trí nhìn qua khe gió.
3. Bắt hai thanh giữ tán dưới sàn trên bằng hai dây rút đi qua các khe sẵn có cùng khung chặn và khay 3 cell. Cho dây khay qua cửa phía sau. Đặt nửa giắc cố định bên dưới sàn, phía sau khay, với đệm dán dự kiến 13 × 9 × 2 mm. Mỗi nửa giắc mô phỏng trong vùng 14 × 10 × 10 mm.
4. Nối hai nửa giắc. Gấp đoạn dây chừa về phía sau và bên trái theo Cable_Service, tránh mép vỏ, trụ và tụ. Hạ vỏ, kiểm tra đầu USB, sau đó luồn bốn vít dài từ trên và giữ tán bên dưới. Hai vít nắp pin độc lập với bốn vít thân.
5. Để tiếp cận khay chỉ cần tháo hai vít nắp. Khi cần mở toàn thân, ngắt nguồn, tháo bốn vít dài, giữ lại long đen và tán. Nâng thẳng cụm trên khi quan sát dây và giữ hai nửa giắc để tách. Không kéo vào dây. Kích thước nhấc 78 mm, hành trình tách 4 mm chỉ áp dụng cho giắc mô phỏng.

[Duong_day.csv](Duong_day.csv) ghi 15 tuyến và bó dây. Phần dây từ giắc đến điểm gom dài 137,8 mm theo đường tâm và có đường kính bao giả định 3,6 mm. Các số này chưa bù phần bấm đầu, tuốt dây hay sai lệch lắp thực. Đường nguồn và vị trí cọc chỉ mô tả bố trí cơ khí. Đây không phải sơ đồ đấu điện đã xác nhận. Cần đo giắc, độ cứng dây, bán kính uốn, khả năng tiếp cận chốt và độ bám đệm trên phần cứng thật.

## Kiểm tra

- [frame_check.json](frame_check.json) đối chiếu hình học B-rep và vị trí của 20 chi tiết in với Orbit17_frame.step gốc. Tất cả trùng khớp khi chuẩn hóa số thứ tự thực thể STEP.
- [checks.json](checks.json) lưu kết quả kiểm tra lắp kín, 233 khối và 27.028 cặp. Kiểm tra bằng hộp bao, sau đó tính giao thể tích các khối có khả năng cấn. Không thấy giao thể tích trên 0,00001 mm³. STEP được đọc lại với đủ 233 khối hợp lệ. Kích thước bao minh họa có cả trang trí bánh và vít là 193,98 × 181,3 × 195,7 mm.
- [opening.json](opening.json) ghi 14 vị trí nâng từ 0 đến 78 mm theo bước 6 mm, sau đó thêm hai vị trí rút giắc 2 và 4 mm. Dây được dựng lại cùng chiều dài trong cả 16 tư thế. Đây là kiểm tra rời rạc, chưa mô phỏng lực uốn, lực cắm rút, biến dạng hay dung sai chế tạo. Chưa lắp thử thực tế.

Mã dựng hình nằm trong [Source](Source/). [Khung in](../Orbit17_frame.step) dùng để đối chiếu với bản lắp 233 khối. Dùng môi trường Python 3.12 có cadquery-ocp-novtk 7.9.3.1.1, numpy, scipy, trimesh. Từ thư mục đã giải nén, chạy theo thứ tự `python Source/assembly.py`, `python Source/service.py`, `python Source/viewer.py`. Chạy `python Source/compare.py ../Orbit17_frame.step` để đối chiếu khung. Ảnh dựng bằng Blender 4.3.2 với `Source/render.py` trong thư mục /cad.
