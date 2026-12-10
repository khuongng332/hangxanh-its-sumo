# BÁO CÁO KHẢO SÁT MÔ PHỎNG ITS — NGÃ TƯ HÀNG XANH (SUMO + TRACI)

- **Mạng lưới:** `hangxanh.net.xml` | **Luồng xe:** `hangxanh.rou.xml`
- **Edge khảo sát trục chính:** `E31` | **Bước tối đa:** `300`

## 1. Kết quả khảo sát từng kịch bản 

### Kịch bản: `baseline` — Kịch bản 1: Không phân luồng (0%)

- **Số bước chạy:** 300 | **Thời gian thực thi:** 65.66s | **Xe đổi lộ trình:** 0 | **Lượt đổi làn thực tế:** 731 | **Lượt ép chen làn (TraCI):** 0
- **Xe hoàn tất:** 1058 | **TG đi TB:** 53.91s | **TG chờ TB:** 12.84s
- **Hàng đợi TB:** 8.5 xe | **Hàng đợi max:** 45 xe | **Vận tốc TB:** 20.7 km/h
- **Top edge hàng đợi lớn nhất:** `E32` (45 xe), `E14` (32 xe), `E11` (31 xe), `E31` (26 xe), `E26` (21 xe)

### Kịch bản: `reroute_30pct` — Kịch bản: Phân luồng bản đồ số (30%)

- **Số bước chạy:** 300 | **Thời gian thực thi:** 69.38s | **Xe đổi lộ trình:** 0 | **Lượt đổi làn thực tế:** 753 | **Lượt ép chen làn (TraCI):** 0
- **Xe hoàn tất:** 1067 | **TG đi TB:** 52.33s | **TG chờ TB:** 11.86s
- **Hàng đợi TB:** 13.1 xe | **Hàng đợi max:** 34 xe | **Vận tốc TB:** 21.2 km/h
- **Top edge hàng đợi lớn nhất:** `E31` (34 xe), `E32` (32 xe), `E14` (28 xe), `E9` (24 xe), `E11` (23 xe)

### Kịch bản: `reroute_50pct` — Kịch bản: Phân luồng bản đồ số (50%)

- **Số bước chạy:** 300 | **Thời gian thực thi:** 77.2s | **Xe đổi lộ trình:** 0 | **Lượt đổi làn thực tế:** 766 | **Lượt ép chen làn (TraCI):** 0
- **Xe hoàn tất:** 1076 | **TG đi TB:** 52.47s | **TG chờ TB:** 11.94s
- **Hàng đợi TB:** 8.9 xe | **Hàng đợi max:** 36 xe | **Vận tốc TB:** 21.3 km/h
- **Top edge hàng đợi lớn nhất:** `E11` (36 xe), `E14` (35 xe), `E32` (29 xe), `E29` (23 xe), `E31` (23 xe)

## 2. Bảng so sánh tổng hợp giữa các kịch bản

| Kịch bản | Bước | Chạy (s) | Xe hoàn tất | Đổi route | Đổi làn | TG chờ TB (s) | Hàng đợi TB (xe) | Hàng đợi max (xe) | Vận tốc TB (km/h) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `baseline` | 300 | 65.66 | 1058 | 0 | 731 | 12.84 | 8.5 | 45 | 20.7 |
| `reroute_30pct` | 300 | 69.38 | 1067 | 0 | 753 | 11.86 | 13.1 | 34 | 21.2 |
| `reroute_50pct` | 300 | 77.2 | 1076 | 0 | 766 | 11.94 | 8.9 | 36 | 21.3 |

## 4. Hai sơ đồ khảo sát kết quả

![Ket_Qua_Mo_Phong_Hang_Xanh_so_do_1_bien_thien.png](Ket_Qua_Mo_Phong_Hang_Xanh_so_do_1_bien_thien.png)
![Ket_Qua_Mo_Phong_Hang_Xanh_so_do_2_so_sanh.png](Ket_Qua_Mo_Phong_Hang_Xanh_so_do_2_so_sanh.png)
