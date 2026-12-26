# Balance Robot — Hệ thống Điều khiển & Giám sát Robot Tự Cân Bằng qua Wi-Fi

`Balance Robot` là dự án IoT toàn diện cho phép giám sát và điều khiển thời gian thực robot hai bánh tự cân bằng. Hệ thống bao gồm **ứng dụng di động Flutter**, **Backend Spring Boot**, **MQTT Broker (Eclipse Mosquitto)**, **Firmware ESP32 (ESP-IDF)** và cơ sở dữ liệu **PostgreSQL** để lưu trữ người dùng, thiết bị, dữ liệu telemetry và thông số bộ điều khiển PID.

Các chức năng chính gồm
- Đăng ký và đăng nhập tài khoản người dùng (xác thực JWT).
- Quản lý danh sách robot theo từng tài khoản.
- Cập nhật trạng thái và góc nghiêng của robot theo thời gian thực qua giao thức MQTT.
- Điều khiển robot từ ứng dụng di động với nhiều chế độ điều khiển.
- Lưu trữ và đồng bộ thông số bộ điều khiển PID theo từng `deviceId`.

---

## Video tháo lắp Orbit 17

[Hướng dẫn chỉnh cân bằng và PID](#chinh-can-bang) · [Cách chạy dự án](#hướng-dẫn-chạy-nhanh)

[![Xem cách tháo và lắp lại robot Orbit 17](./docs/media/orbit17-preview.webp)](./docs/media/orbit17-assembly.mp4)

**[Xem video trọn vẹn](./docs/media/orbit17-assembly.mp4)** · 4 phút 17 giây · 1080p · Chú thích tiếng Việt

Bấm vào ảnh để mở tệp MP4. Nếu GitHub không phát trực tiếp, chọn **Download raw file** để xem trên máy.

| Mốc thời gian | Thao tác |
| --- | --- |
| 00:17 | Tách giắc nguồn dưới vỏ trắng |
| 01:06 | Nhấc ESP32 khỏi các cữ kê |
| 01:42 | Tháo MPU6050 khỏi đế |
| 02:08 | Lắp lại từ khung đế |

[Hướng dẫn khung và dây nối Orbit 17](./Chassis/Orbit17/Ban_giu_vo/README.md)

[11 mẫu STL](./Chassis/Orbit17/STL/) · [Phiếu in 20 chi tiết](./Chassis/Orbit17/PHIEU_IN.txt) · [Mã dựng video](./render_output/HUONG_DAN.md)

---

## Các thành phần chính

### 1. Ứng dụng Di động (`RobotController` — Flutter)
Ứng dụng hỗ trợ các thao tác sau.
- Đăng ký, đăng nhập và chọn robot từ danh sách thiết bị đã đăng ký.
- Kết nối trực tiếp MQTT để nhận thông số trạng thái thời gian thực.
- Điều khiển chuyển động bằng cần điều khiển ảo, nút bấm hoặc cách nghiêng điện thoại.
- Tinh chỉnh thông số PID trực tiếp trên ứng dụng và tự động đồng bộ với Backend theo từng robot.

### 2. Backend (`robot_backend/` — Spring Boot)
Backend xử lý tài khoản, thiết bị và dữ liệu vận hành.
- Cung cấp các API xác thực người dùng dựa trên JWT.
- Quản lý thiết bị theo từng tài khoản người dùng.
- Lưu trữ hồ sơ cấu hình PID và API đồng bộ thông số PID đang hoạt động theo `deviceId`.
- Lắng nghe bản tin MQTT để cập nhật trạng thái hiện diện của thiết bị và lưu lịch sử telemetry, sự kiện hoạt động vào PostgreSQL.

### 3. MQTT Broker (`Eclipse Mosquitto`)
Mosquitto kết nối robot, backend và ứng dụng di động.
- Truyền dòng dữ liệu telemetry từ robot lên backend và ứng dụng di động.
- Gửi lệnh điều khiển di chuyển từ ứng dụng xuống robot.
- Phát thông số PID mới tới đúng topic của từng thiết bị.

### 4. Firmware (`Iot_robot` — ESP32 DevKit V1)
Firmware dùng ESP-IDF để điều khiển robot.
- Kết nối mạng Wi-Fi và giao thức MQTT.
- Đọc dữ liệu cảm biến quán tính **MPU6050** kết hợp bộ lọc Kalman để ước lượng góc nghiêng.
- Thực thi vòng lặp điều khiển **PID góc nghiêng** giữ robot tự cân bằng.
- Xuất xung điều khiển hai động cơ qua mạch driver **A4988**.
- Gửi định kỳ bản tin telemetry, heartbeat và sự kiện thiết bị lên MQTT.

---

## Công nghệ sử dụng

- **Backend** · Java 21, Spring Boot 3.3.6, Spring Security + JWT, Spring Data JPA, PostgreSQL, Swagger / OpenAPI
- **Ứng dụng di động** · Flutter, Dart, HTTP client, MQTT client, SharedPreferences, Google Fonts
- **Firmware và phần cứng** · ESP-IDF, ESP32 DevKit V1, cảm biến IMU MPU6050, driver động cơ A4988
- **Hạ tầng và đóng gói** · Docker, Docker Compose, Eclipse Mosquitto

---

## Luồng hoạt động tổng quan

1. Người dùng đăng nhập trên ứng dụng Flutter.
2. Ứng dụng gọi REST API tới Backend để xác thực và lấy danh sách thiết bị.
3. Ứng dụng kết nối tới MQTT Broker để nhận trạng thái robot theo thời gian thực.
4. Mạch ESP32 liên tục gửi dữ liệu góc nghiêng, heartbeat và sự kiện qua MQTT.
5. Backend lắng nghe các bản tin MQTT, cập nhật trạng thái online của robot và lưu trữ bản ghi telemetry đầy đủ từ topic `robot/state/full/{deviceId}`.
6. Khi người dùng điều chỉnh thông số PID trên ứng dụng, cấu hình được tự động lưu về Backend theo `deviceId`.
7. Khi nhấn `SEND`, ứng dụng gửi bộ P, I, D của bảng đang chỉnh qua MQTT. ESP32 cập nhật bộ điều khiển khi nhận được bản tin hợp lệ.

---

## Cấu trúc thư mục

```text
WiFi-Controlled-Self-Balancing-Robot/
├── Chassis/Orbit17/        # Bản lắp trong video, 11 mẫu STL và phiếu in
├── render_output/          # Mã Python và danh sách linh kiện dùng để dựng video
├── robot_backend/          # Backend Spring Boot + Docker Compose + cấu hình Mosquitto
├── Iot_robot/              # Firmware ESP32 DevKit V1 (ESP-IDF)
├── RobotController/        # Ứng dụng di động Flutter
├── docs/media/             # Video và ảnh động tháo lắp Orbit 17
└── README.md
```

---

## API và chủ đề MQTT chính

### REST API
- `POST /api/auth/register`
- `POST /api/auth/login`
- `GET /api/discovery`
- `GET /api/devices`
- `POST /api/devices/{deviceId}/control`
- `POST /api/devices`
- `GET /api/devices/{deviceId}/pid`
- `PUT /api/devices/{deviceId}/pid`
- `GET /api/telemetry/{deviceId}/latest`
- `GET /api/events/{deviceId}`

### MQTT Topics (9 Topics)
- `robot/state/angle/{deviceId}`
- `robot/state/speed/{deviceId}`
- `robot/state/sensors/{deviceId}`
- `robot/state/full/{deviceId}`
- `robot/heartbeat/{deviceId}`
- `robot/event/{deviceId}`
- `robot/control/move/{deviceId}`
- `robot/pid/angle/{deviceId}`
- `robot/pid/speed/{deviceId}`

---

## Hướng dẫn chạy nhanh

### 1. Khởi chạy backend, PostgreSQL và MQTT

Các lệnh ở mỗi mục bắt đầu từ thư mục gốc của dự án. Cần Docker Compose, Flutter và ESP-IDF để chạy đủ ba phần.

Với bản tải mới, chạy các lệnh sau trong PowerShell để tạo hai giá trị ngẫu nhiên riêng cho PostgreSQL và JWT. Lệnh giữ nguyên tệp `.env` nếu đã có. Cần Python 3 để tạo khóa.

```powershell
cd robot_backend
if (-not (Test-Path -LiteralPath .env)) {
    python -c "from pathlib import Path; import secrets; src=Path('.env.example').read_text(); Path('.env').open('x', encoding='utf-8').write(src.replace('POSTGRES_PASSWORD=', 'POSTGRES_PASSWORD='+secrets.token_hex(24)).replace('JWT_SECRET=', 'JWT_SECRET='+secrets.token_hex(48)))"
}
docker compose up --build -d
```

Trang Swagger chạy tại `http://localhost:8080/swagger-ui.html`. Spring Boot và Compose cùng đọc `robot_backend/.env`. Tệp này chỉ lưu trên máy. Nếu đã có volume PostgreSQL, giữ mật khẩu phù hợp với tài khoản trong database. Khi đổi mật khẩu, cập nhật tài khoản trong PostgreSQL rồi sửa `.env`. Thay `JWT_SECRET` sẽ yêu cầu đăng nhập lại sau khi khởi động lại backend.

**Kết nối từ điện thoại và ESP32**

Mặc định API và MQTT chỉ nghe trên máy chạy Docker. Trên mạng LAN tin cậy, đặt `API_BIND_ADDRESS`, `MQTT_BIND_ADDRESS` và `ROBOT_MQTT_CLIENT_HOST` thành địa chỉ IPv4 LAN của máy chủ trong `.env`, rồi chạy lại `docker compose up -d`. MQTT cho phép kết nối ẩn danh để thử nghiệm. Không mở cổng ra Internet. Khi triển khai trên mạng dùng chung, cấu hình xác thực, phân quyền và TLS cho broker cùng các thiết bị.

### 2. Khởi chạy ứng dụng Flutter
```bash
cd RobotController
flutter pub get
flutter run
```
*(Khi chạy trên điện thoại vật lý, nhập `Server IP / Host` là địa chỉ IP LAN của máy đang chạy backend. Nếu dùng máy ảo Android Emulator, có thể dùng `10.0.2.2`.)*

### 3. Biên dịch và nạp firmware ESP32

Trong môi trường ESP-IDF, mở `Balance Robot Firmware` bằng `idf.py menuconfig`. Nhập địa chỉ MQTT của máy chủ và thông tin Wi-Fi hoặc dùng SmartConfig. Các giá trị riêng nằm trong `Iot_robot/sdkconfig`. Có thể tạo `Iot_robot/sdkconfig.defaults.local` để đặt mặc định khi tạo lại cấu hình. Cả hai tệp đều được Git bỏ qua. Chỉ dùng `idf.py set-target esp32` khi cần đổi đích vì lệnh này tạo lại cấu hình.

```bash
cd Iot_robot
idf.py menuconfig
idf.py build flash monitor
```

---

<a id="chinh-can-bang"></a>

## Hướng dẫn chỉnh cân bằng và PID

Chỉnh khi robot **đứng yên**, không gửi lệnh tiến, lùi hoặc xoay. Ghi lại bộ P, I, D và góc bù đang dùng trước khi thử. Mỗi lần chỉ đổi một giá trị để biết thay đổi nào có tác dụng.

> **Cẩn thận khi cấp nguồn.** Đặt robot trên giá chắc chắn để bánh quay tự do khi kiểm tra chiều động cơ. Giữ tay, tóc và dây điện xa bánh xe. Firmware mặc định ngắt truyền động khi góc nghiêng đạt 45° và có thể tự chạy lại khi thân về gần thẳng đứng. Ngắt nguồn trước khi chỉnh dây, gá hoặc bánh.

### 1. Lấy mốc thẳng đứng và kiểm tra chiều bánh

1. Lắp pin đúng vị trí sử dụng, cố định MPU6050 và dựng thân robot thẳng đứng. Giữ yên từ lúc bật nguồn đến khi thấy `Calibration complete` trong `idf.py monitor`. ESP32 dùng tư thế lúc này làm mốc 0°. Nếu bật nguồn khi thân nghiêng, hãy dựng thẳng và khởi động lại.
2. Chọn đúng robot trong ứng dụng, kết nối MQTT rồi mở **PID → BALANCE TRIM**. Xem `ANGLE` khi nghiêng nhẹ thân về trước và sau. Góc phải thay đổi theo hai chiều và trở về gần 0° khi dựng thẳng. Nếu góc chỉ đổi rõ khi nghiêng sang bên, kiểm tra cách gắn MPU6050 và tùy chọn `Use roll axis for balance instead of pitch`.
3. Chờ `armed=1` trong dòng `BAL` của `idf.py monitor`. Khi thân nghiêng về trước, cả hai bánh phải quay theo chiều đưa đế về trước để đỡ thân. Thử tương tự khi nghiêng về sau. Nếu chỉ một bánh sai chiều, kiểm tra `Invert left motor direction` hoặc `Invert right motor direction`. Nếu cả hai cùng phản ứng ngược, kiểm tra `Invert balance angle sign`.

Các tùy chọn trục và chiều quay nằm trong `idf.py menuconfig` → **Balance Robot Firmware**. Sau khi thay đổi, nạp lại firmware và kiểm tra trên giá trước khi chỉnh PID.

### 2. Chỉnh ANGLE PID

Đặt robot trên nền phẳng, thoáng, có giá hoặc dây đỡ chống đổ cho phép bánh lăn. Mở **PID → ANGLE PID**, chạm vào ô số, nhập số thập phân bằng dấu chấm, bấm **Luu** rồi **SEND** ngay dưới bảng này. Mở **WAVE** để xem dao động góc sau mỗi lần thử.

| Hiện tượng | Cách chỉnh |
| --- | --- |
| Bánh quay đúng chiều nhưng đỡ thân quá chậm | Nếu chưa có bộ thông số ổn định, bắt đầu với I và D bằng 0. Tăng P từng bước nhỏ. Nếu thân bắt đầu lắc liên tục, lùi về mức P trước đó. |
| Thân vượt qua điểm thẳng đứng rồi lắc qua lại | Tăng D từng bước nhỏ để giảm lắc. Nếu bánh giật nhanh hoặc rung mạnh hơn, giảm D và kiểm tra độ chắc của cảm biến. |
| Thân đã ổn định nhưng robot cứ bò về một phía | Chỉnh góc bù ở bước 3 trước khi thử tăng I. |
| Góc đo vẫn lệch góc mục tiêu sau khi đã chỉnh cơ khí và góc bù | Thử tăng I rất ít. Giảm lại nếu xuất hiện dao động chậm, kéo dài. Có thể giữ I bằng 0 nếu robot đã ổn định. |

**Dừng thử nếu bánh tăng tốc liên tục hoặc thân lắc mạnh.** Ngắt nguồn, kiểm tra lại mốc 0° và chiều bánh. Khi thử lại, nhập bộ thông số tốt gần nhất rồi bấm **SEND**.

Trạng thái `Saved` cho biết ứng dụng đã lưu cấu hình. Thông báo gửi thành công chỉ xác nhận thao tác gửi MQTT. Kiểm tra trên **WAVE** xem các đỉnh dao động có nhỏ dần và góc có trở về gần giá trị `TRIM` khi không có lệnh di chuyển hay không.

### 3. Chỉnh góc bù khi robot bị trôi

Trong **BALANCE TRIM**, xem `ANGLE` (góc đo) và `TRIM` (góc bù). Nhấn **+0.2 deg** một lần rồi quan sát. Nếu robot trôi nhanh hơn, nhấn **-0.2 deg** để quay về mức cũ, sau đó thử thêm một bước theo chiều âm. Các nút này gửi lệnh ngay. Kiểm tra `TRIM` đã thay đổi trước khi bấm tiếp.

- **CAPTURE CURRENT** lấy góc thân hiện tại làm góc bù. Chỉ dùng khi thân đang ổn định ở tư thế muốn giữ.
- **RESET 0 deg** đưa góc bù về 0°. Muốn lấy lại mốc cảm biến, khởi động lại robot ở tư thế thẳng đứng.

### 4. Giữ thông số sau khi khởi động lại

| Nguồn thông số | P | I | D |
| --- | ---: | ---: | ---: |
| Firmware mặc định khi tạo cấu hình mới ở chế độ Manual | 13.5 | 0 | 0 |
| Nút **RESET DEFAULT** của ứng dụng | 15.0 | 0.5 | 8.0 |

Hai bộ trên là giá trị mặc định trong mã nguồn. Robot đã nạp có thể dùng bộ khác. **RESET DEFAULT** đặt lại cả hai bảng PID trong ứng dụng. Để áp dụng lên robot, bấm **SEND** ở bảng tương ứng.

ESP32 khởi động với các giá trị đã biên dịch. Bạn có thể gửi lại PID đã lưu và chỉnh lại góc bù qua ứng dụng. Để đặt mặc định mới cho firmware, thực hiện các bước sau.

1. Trong `Iot_robot`, chạy `idf.py menuconfig`. Chọn **Balance Robot Firmware → Angle PID tuning mode → Manual Kp/Ki/Kd**. Tắt `Balance-only mode` nếu muốn dùng Wi-Fi và MQTT.
2. Nhập mỗi hệ số nhân 10 vào các trường `Default angle P x10`, `Default angle I x10`, `Default angle D x10` và `Balance trim x10 (deg)`. Ví dụ, P = 13.5 nhập `135`, góc bù −0.2° nhập `-2`. Các trường này chỉ lưu được bước 0.1.
3. Lưu, chạy `idf.py build flash monitor` và kiểm tra lại từ bước lấy mốc thẳng đứng.

Xem thêm [mã điều khiển cân bằng](./Iot_robot/main/balance_controller.c), [cấu hình ESP32](./Iot_robot/main/Kconfig.projbuild), [màn hình PID](./RobotController/lib/screens/pid_screen.dart) và [nguyên lý chỉnh PID của WPILib](https://docs.wpilib.org/en/2021/docs/software/advanced-controls/introduction/tuning-pid-controller.html).

---

## Tài liệu liên quan & Ghi chú kỹ thuật

- Backend đóng vai trò nguồn dữ liệu chuẩn (source of truth) cho thông số PID khi có kết nối mạng; ứng dụng di động vẫn duy trì bộ nhớ đệm cục bộ (local cache) để không mất cấu hình khi mạng gián đoạn tạm thời.
- Topic `robot/state/full/{deviceId}` được Backend sử dụng để lưu trữ đầy đủ lịch sử bản ghi telemetry vào PostgreSQL.
- Khi có lệnh tiến hoặc lùi, firmware dùng **SPEED PID** để điều chỉnh góc mục tiêu theo tốc độ ước tính từ lệnh động cơ. Robot chưa có encoder đo tốc độ bánh thực tế. Khi chỉnh cân bằng tại chỗ, giữ nguyên **SPEED PID**.
