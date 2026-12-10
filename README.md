# Mô phỏng Phân luồng Giao thông Ngã tư Hàng Xanh (SUMO)

Dự án mô phỏng và đánh giá hiệu quả giải pháp phân luồng giao thông qua bản đồ số tại khu vực ngã tư Hàng Xanh bằng phần mềm **SUMO (Simulation of Urban MObility)** kết hợp Python (`TraCI`).

## 1. Cấu trúc tệp dự án

- `simulate_hangxanh_v5.py`: Kịch bản Python điều khiển mô phỏng qua TraCI, thu thập dữ liệu theo chu kỳ và xuất báo cáo/biểu đồ.
- `hangxanh.sumocfg`: Tệp cấu hình chính của SUMO.
- `hangxanh.net.xml`: Mạng lưới đường bộ khu vực Hàng Xanh.
- `hangxanh.rou.xml`: Dữ liệu luồng phương tiện và lộ trình di chuyển.

## 2. Yêu cầu môi trường

- **SUMO** đã được cài đặt và cấu hình biến môi trường `SUMO_HOME` (bao gồm `sumo` và `sumo-gui`).
- **Python 3** cùng các thư viện:
  - `traci`, `sumolib` (đi kèm SUMO hoặc cài qua `pip`)
  - `matplotlib` (dùng để xuất biểu đồ khi bật `--charts`)

## 3. Lệnh chạy mô phỏng (Phiên bản hiện tại)

Mở PowerShell tại thư mục chứa dự án và chạy lệnh sau:

```powershell
& "C:\Users\Admin\AppData\Local\Python\bin\python.exe" simulate_hangxanh_v5.py `
  --cfg hangxanh.sumocfg `
  --net hangxanh.net.xml `
  --rou hangxanh.rou.xml `
  --focus-edge E31 `
  --ratios 0.3 0.5 `
  --max-steps 300 `
  --sample-interval 2 `
  --gui `
  --gui-step-delay 0 `
  --format both `
  --charts `
  --out-prefix Ket_Qua_Mo_Phong_Hang_Xanh
```

*(Có thể chạy trên một dòng duy nhất trong PowerShell nếu không dùng dấu xuống dòng `` ` ``).*

### Ý nghĩa các tham số chính

| Tham số | Giá trị sử dụng | Mô tả |
| :--- | :--- | :--- |
| `--cfg` | `hangxanh.sumocfg` | Đường dẫn tệp cấu hình SUMO |
| `--net` | `hangxanh.net.xml` | Đường dẫn tệp mạng lưới giao thông |
| `--rou` | `hangxanh.rou.xml` | Đường dẫn tệp nhu cầu/lộ trình phương tiện |
| `--focus-edge` | `E31` | Cạnh (đoạn đường) trọng điểm cần theo dõi biến thiên hàng đợi |
| `--ratios` | `0.3 0.5` | Các tỷ lệ phân luồng bản đồ số khảo sát (30% và 50%) so với kịch bản gốc (0%) |
| `--max-steps` | `300` | Tổng thời gian mô phỏng mỗi kịch bản (giây) |
| `--sample-interval` | `2` | Chu kỳ lấy mẫu dữ liệu chuỗi thời gian (mỗi 2 giây) |
| `--gui` | *(bật)* | Chạy mô phỏng trực quan bằng giao diện `sumo-gui` (bỏ cờ này nếu muốn chạy ngầm nhanh hơn) |
| `--gui-step-delay` | `0` | Độ trễ giữa các bước trên giao diện GUI (ms) |
| `--format` | `both` | Định dạng xuất dữ liệu kết quả (`json` và `csv`) |
| `--charts` | *(bật)* | Tự động vẽ và lưu các sơ đồ phân tích `.png` |
| `--out-prefix` | `Ket_Qua_Mo_Phong_Hang_Xanh` | Tiền tố đặt tên cho toàn bộ tệp kết quả đầu ra |

## 4. Kết quả đầu ra sau khi chạy

Sau khi hoàn tất 3 kịch bản (**0% Không phân luồng**, **30% Phân luồng**, **50% Phân luồng**), chương trình sẽ xuất ra các tệp sau:

- `Ket_Qua_Mo_Phong_Hang_Xanh.json`: Toàn bộ dữ liệu tổng hợp và chuỗi thời gian của các kịch bản.
- `Ket_Qua_Mo_Phong_Hang_Xanh_tong_hop.csv` / `Ket_Qua_Mo_Phong_Hang_Xanh_chi_tiet.csv`: Bảng số liệu dạng CSV phục vụ thống kê.
- `Ket_Qua_Mo_Phong_Hang_Xanh_so_do_1_bien_thien.png`: Biểu đồ biến thiên hàng đợi trên trục chính `E31` theo thời gian mô phỏng (`0–300s`).
- `Ket_Qua_Mo_Phong_Hang_Xanh_so_do_2_so_sanh.png`: Biểu đồ cột so sánh **Hàng đợi trung bình (xe)** và **Vận tốc trung bình (km/h)** giữa 3 kịch bản (`0%`, `30%`, `50%`).
