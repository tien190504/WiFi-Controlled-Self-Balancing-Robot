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
7. Khi nhấn `SEND`, ứng dụng phát thông số PID hiện tại lên các MQTT topic tương ứng để robot áp dụng ngay lập tức.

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

## Tài liệu liên quan & Ghi chú kỹ thuật

- Backend đóng vai trò nguồn dữ liệu chuẩn (source of truth) cho thông số PID khi có kết nối mạng; ứng dụng di động vẫn duy trì bộ nhớ đệm cục bộ (local cache) để không mất cấu hình khi mạng gián đoạn tạm thời.
- Topic `robot/state/full/{deviceId}` được Backend sử dụng để lưu trữ đầy đủ lịch sử bản ghi telemetry vào PostgreSQL.
- Thông số `speed PID` đã được đồng bộ xuyên suốt giữa Backend và ứng dụng di động để sẵn sàng mở rộng, dù phiên bản phần cứng ESP32 v1 hiện tại chưa sử dụng vòng PID tốc độ do chưa lắp encoder.
