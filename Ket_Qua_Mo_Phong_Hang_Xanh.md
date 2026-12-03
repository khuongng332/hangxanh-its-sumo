# BÁO CÁO KHẢO SÁT MÔ PHỎNG ITS — NGÃ TƯ HÀNG XANH (SUMO + TRACI)

- **Mạng lưới:** `hangxanh.net.xml` | **Luồng xe:** `hangxanh.rou.xml`
- **Edge khảo sát trục chính:** `E31` | **Bước tối đa:** `300`

## 1. Kết quả khảo sát từng kịch bản 

### Kịch bản: `baseline` — Kịch bản 1: Không phân luồng (0%)

- **Số bước chạy:** 300 | **Thời gian thực thi:** 28.86s | **Xe đổi lộ trình:** 0 | **Lượt chen/đổi làn:** 3039
- **Xe hoàn tất:** 848 | **TG đi TB:** 64.29s | **TG chờ TB:** 15.76s
- **Hàng đợi TB:** 15.2 xe | **Hàng đợi max:** 99 xe | **Vận tốc TB:** 15.1 km/h
- **Top edge hàng đợi lớn nhất:** `E43` (99 xe), `E32` (65 xe), `E14` (65 xe), `E31` (43 xe), `E9` (31 xe)

### Kịch bản: `reroute_30pct` — Kịch bản: Phân luồng bản đồ số (30%)

- **Số bước chạy:** 300 | **Thời gian thực thi:** 51.22s | **Xe đổi lộ trình:** 272 | **Lượt chen/đổi làn:** 7522
- **Xe hoàn tất:** 784 | **TG đi TB:** 66.78s | **TG chờ TB:** 18.06s
- **Hàng đợi TB:** 16.4 xe | **Hàng đợi max:** 98 xe | **Vận tốc TB:** 13.8 km/h
- **Top edge hàng đợi lớn nhất:** `E43` (98 xe), `E32` (81 xe), `E14` (80 xe), `E31` (48 xe), `E15` (28 xe)

### Kịch bản: `reroute_50pct` — Kịch bản: Phân luồng bản đồ số (50%)

- **Số bước chạy:** 300 | **Thời gian thực thi:** 55.84s | **Xe đổi lộ trình:** 481 | **Lượt chen/đổi làn:** 9242
- **Xe hoàn tất:** 764 | **TG đi TB:** 66.94s | **TG chờ TB:** 16.97s
- **Hàng đợi TB:** 17.9 xe | **Hàng đợi max:** 92 xe | **Vận tốc TB:** 13.4 km/h
- **Top edge hàng đợi lớn nhất:** `E43` (92 xe), `E32` (90 xe), `E14` (81 xe), `E31` (53 xe), `E11` (34 xe)

## 2. Bảng so sánh tổng hợp giữa các kịch bản

| Kịch bản | Bước | Chạy (s) | Xe hoàn tất | Đổi route | Chen làn | TG chờ TB (s) | Hàng đợi TB (xe) | Hàng đợi max (xe) | Vận tốc TB (km/h) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `baseline` | 300 | 28.86 | 848 | 0 | 3039 | 15.76 | 15.2 | 99 | 15.1 |
| `reroute_30pct` | 300 | 51.22 | 784 | 272 | 7522 | 18.06 | 16.4 | 98 | 13.8 |
| `reroute_50pct` | 300 | 55.84 | 764 | 481 | 9242 | 16.97 | 17.9 | 92 | 13.4 |

## 3. Chạy demo SUMO và đóng xuất kết quả

- **Trạng thái:** Đã mở SUMO-GUI chạy 100 bước với tỷ lệ 50% và tự đóng để xuất kết quả
- **Số bước demo:** 100 | **Thời lượng demo:** 16.65s
- **Xe hoàn tất trong demo:** 221 | **Xe đổi lộ trình:** 130 | **Hàng đợi max:** 66 xe

## 4. Hai sơ đồ khảo sát kết quả

![Ket_Qua_Mo_Phong_Hang_Xanh_so_do_1_bien_thien.png](Ket_Qua_Mo_Phong_Hang_Xanh_so_do_1_bien_thien.png)
![Ket_Qua_Mo_Phong_Hang_Xanh_so_do_2_so_sanh.png](Ket_Qua_Mo_Phong_Hang_Xanh_so_do_2_so_sanh.png)
