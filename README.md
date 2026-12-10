# Báo cáo Mô phỏng Phân luồng Giao thông Ngã tư Hàng Xanh (SUMO)

Dự án mô phỏng và đánh giá hiệu quả giải pháp phân luồng giao thông qua bản đồ số tại khu vực ngã tư Hàng Xanh bằng phần mềm **SUMO (Simulation of Urban MObility)** kết hợp Python (`TraCI`).

---

## 1. Cấu trúc tệp dự án

* `simulate_hangxanh_v5.py`: Kịch bản Python điều khiển mô phỏng qua TraCI, thu thập dữ liệu theo chu kỳ và xuất báo cáo/biểu đồ.
* `hangxanh.sumocfg`: Tệp cấu hình chính của SUMO.
* `hangxanh.net.xml`: Mạng lưới đường bộ khu vực Hàng Xanh.
* `hangxanh.rou.xml`: Dữ liệu luồng phương tiện và lộ trình di chuyển.

---

## 2. Yêu cầu môi trường & Lệnh thực thi

### Yêu cầu môi trường
* **SUMO** đã được cài đặt và cấu hình biến môi trường `SUMO_HOME` (`sumo`, `sumo-gui`).
* **Python 3** cùng các thư viện: `traci`, `sumolib`, `matplotlib`.

### Lệnh chạy mô phỏng (PowerShell)
Mở PowerShell tại thư mục chứa dự án và chạy lệnh:

```powershell
& "C:\Users\Admin\AppData\Local\Python\bin\python.exe" simulate_hangxanh_v5.py --cfg hangxanh.sumocfg --net hangxanh.net.xml --rou hangxanh.rou.xml --focus-edge E31 --ratios 0.3 0.5 --max-steps 300 --sample-interval 2 --gui --gui-step-delay 0 --format both --charts --out-prefix Ket_Qua_Mo_Phong_Hang_Xanh
```

### Bảng tham số cấu hình

| Tham số | Giá trị | Ý nghĩa |
| :--- | :--- | :--- |
| `--cfg` | `hangxanh.sumocfg` | Tệp cấu hình chính của SUMO |
| `--net` | `hangxanh.net.xml` | Mạng lưới giao thông khu vực Hàng Xanh |
| `--rou` | `hangxanh.rou.xml` | Dữ liệu lưu lượng và lộ trình phương tiện |
| `--focus-edge` | `E31` | Trục đường trọng điểm theo dõi biến thiên hàng đợi |
| `--ratios` | `0.3 0.5` | Tỷ lệ phân luồng bản đồ số (`30%`, `50%`) đối chiếu với gốc (`0%`) |
| `--max-steps` | `300` | Thời gian mô phỏng mỗi kịch bản (`300` giây) |
| `--sample-interval` | `2` | Chu kỳ lấy mẫu dữ liệu chuỗi thời gian (mỗi `2` giây) |
| `--gui` / `--gui-step-delay 0` | Bật / `0` | Hiển thị mô phỏng trực quan qua `sumo-gui` với độ trễ `0` ms |
| `--format` / `--charts` | `both` / Bật | Xuất dữ liệu `.json`, `.csv` và tự động vẽ biểu đồ `.png` |
| `--out-prefix` | `Ket_Qua_Mo_Phong_Hang_Xanh` | Tiền tố đặt tên cho toàn bộ tệp đầu ra |

---

## 3. Kết quả và Phân tích đánh giá mô phỏng

### 3.1. Bảng tổng hợp chỉ số hiệu quả các kịch bản

| Kịch bản khảo sát | Hàng đợi TB toàn mạng (xe) | Vận tốc TB toàn mạng (km/h) | Hàng đợi cuối chu kỳ trên `E31` (xe) |
| :--- | :---: | :---: | :---: |
| **KB1: Không phân luồng (`0%`)** | `8.5` | `20.7` | `~26` |
| **KB2: Phân luồng bản đồ số (`30%`)** | `13.1` | `21.2` | `~34` |
| **KB3: Phân luồng bản đồ số (`50%`)** | `8.9` | `21.3` | `~22` |

---

### 3.2. Nhận xét Sơ đồ 1: Biến thiên hàng đợi trên trục chính (`E31`)
*(Tệp biểu đồ: `Ket_Qua_Mo_Phong_Hang_Xanh_so_do_1_bien_thien.png`)*

* **Tính chu kỳ theo pha đèn và ngưỡng kích hoạt (`12` xe):** Trong khoảng `0–70s`, hàng đợi trên `E31` gần như bằng `0`. Từ `70–130s`, cả 3 kịch bản đều vượt ngưỡng kích hoạt `12` xe và đạt đỉnh cục bộ khoảng `20` xe quanh mốc `95–100s` trước khi giải tỏa theo nhịp đèn.
* **Kịch bản phân luồng `30%` (đường cam) dao động mạnh nhất ở nửa sau:** Sau mốc `170s`, hàng đợi tăng cao lên đỉnh khoảng `32` xe (~`205–210s`), duy trì trên ngưỡng `12` xe suốt đoạn `230–300s` và đạt mức cao nhất khoảng `34` xe vào cuối mô phỏng. Điều này cho thấy ở mức điều hướng `30%`, trục chính `E31` vẫn chịu áp lực dồn ứ lớn vào cuối cao điểm.
* **Kịch bản phân luồng `50%` (đường xanh) kiểm soát cuối chu kỳ hiệu quả nhất:** Trong giai đoạn `230–300s`, hàng đợi trên `E31` của kịch bản `50%` thấp hơn rõ rệt so với mức `30%` và dừng ở khoảng `22` xe vào cuối chu kỳ (thấp hơn cả kịch bản gốc `0%` ở mức `26` xe).

---

### 3.3. Nhận xét Sơ đồ 2: So sánh hiệu quả trung bình giữa các kịch bản
*(Tệp biểu đồ: `Ket_Qua_Mo_Phong_Hang_Xanh_so_do_2_so_sanh.png`)*

* **Vận tốc trung bình cải thiện tỷ lệ thuận với mức phân luồng:** Vận tốc toàn mạng tăng đều từ `20.7 km/h` (`KB1: 0%`) lên `21.2 km/h` (`KB 30%`) và đạt cao nhất `21.3 km/h` (`KB 50%`), chứng minh việc điều hướng qua bản đồ số giúp dòng xe lưu thông thông thoát hơn.
* **Sự khác biệt về hàng đợi trung bình giữa mức `30%` và `50%`:** Hàng đợi trung bình tăng từ `8.5` xe (`0%`) lên `13.1` xe ở mức `30%` trước khi giảm mạnh về `8.9` xe ở mức `50%`. Hiện tượng này cho thấy ở ngưỡng `30%`, dòng xe rẽ hướng có thể phát sinh xung đột cục bộ tại các nhánh phụ/nút giao lân cận, trong khi tỷ lệ `50%` phân tán lưu lượng đồng đều và hiệu quả hơn.

---

### 3.4. Kết luận & Kiến nghị
* **Phương án tối ưu trong khảo sát:** **Kịch bản phân luồng `50%`** cho hiệu quả cân bằng tốt nhất khi vừa đạt vận tốc trung bình cao nhất (`21.3 km/h`), vừa giữ hàng đợi trung bình ở mức thấp (`8.9` xe) và giảm được độ dài hàng đợi cuối chu kỳ trên trục chính `E31` (`22` xe).
* **Hướng cải tiến tiếp theo:** Có thể tiếp tục khảo sát tinh chỉnh **ngưỡng kích hoạt bản đồ số** (hiện tại là `12` xe), thử nghiệm các tỷ lệ phân luồng cao hơn (`60%–70%`) hoặc kết hợp tối ưu chu kỳ đèn tín hiệu để triệt tiêu ùn ứ cục bộ trên `E31`.

---

## 4. Danh mục tệp kết quả đầu ra

* `Ket_Qua_Mo_Phong_Hang_Xanh.json`: Dữ liệu chuỗi thời gian và tổng hợp toàn bộ kịch bản.
* `Ket_Qua_Mo_Phong_Hang_Xanh_tong_hop.csv` / `Ket_Qua_Mo_Phong_Hang_Xanh_chi_tiet.csv`: Bảng số liệu phục vụ thống kê.
* `Ket_Qua_Mo_Phong_Hang_Xanh_so_do_1_bien_thien.png`: Biểu đồ biến thiên hàng đợi trên `E31`.
* `Ket_Qua_Mo_Phong_Hang_Xanh_so_do_2_so_sanh.png`: Biểu đồ so sánh hàng đợi TB và vận tốc TB.
