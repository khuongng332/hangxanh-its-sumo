import argparse
import hashlib
import io
import json
import os
import sys
import time
import xml.etree.ElementTree as ET
from collections import defaultdict
from pathlib import Path

if "SUMO_HOME" in os.environ:
    tools_path = os.path.join(os.environ["SUMO_HOME"], "tools")
    if tools_path not in sys.path:
        sys.path.append(tools_path)
else:
    for candidate in (
        r"C:\Program Files (x86)\Eclipse\Sumo\tools",
        r"C:\Program Files (x86)\SUMO\tools",
        r"C:\Program Files\Eclipse\Sumo\tools",
    ):
        if os.path.isdir(candidate) and candidate not in sys.path:
            sys.path.append(candidate)
            break

import sumolib
import traci

try:
    import matplotlib.pyplot as plt
    import numpy as np
    HAS_MATPLOTLIB = True
except ImportError:
    HAS_MATPLOTLIB = False


def get_edge_ids_and_lengths(net_path: str) -> dict[str, float]:
    abs_net = os.path.abspath(net_path)
    raw_bytes = Path(abs_net).read_bytes()
    if not raw_bytes.strip():
        raise ValueError(f"File mang luoi rong: {abs_net}")

    try:
        net = sumolib.net.readNet(io.BytesIO(raw_bytes), withInternal=False)
        edges = {e.getID(): float(e.getLength()) for e in net.getEdges(withInternal=False)}
        if edges:
            return edges
    except Exception:
        pass

    root = ET.fromstring(raw_bytes)
    edges = {}
    for edge_elem in root.findall("edge"):
        eid = edge_elem.attrib.get("id", "")
        if not eid or eid.startswith(":"):
            continue
        lanes = edge_elem.findall("lane")
        length = float(lanes[0].attrib.get("length", "10.0")) if lanes else 10.0
        edges[eid] = length
    return edges


def deterministic_ratio_score(vid: str) -> float:
    digest = hashlib.md5(vid.encode("utf-8")).hexdigest()
    return (int(digest[:8], 16) % 1000) / 1000.0


def reroute_vehicle_compat(vid: str) -> None:
    """Dinh tuyen lai theo thoi gian di chuyen hien tai, tuong thich nhieu phien ban SUMO/TraCI.

    - SUMO cu/moi (>=1.2x): traci.vehicle.rerouteTraveltime(vid)
    - Mot so ban doi ten/viet hoa khac: rerouteTravelTime(vid)
    Khong truyen ten tham so (currentTravelTimes / currentEffort) vi ten da bi doi giua cac ban.
    """
    fn = getattr(traci.vehicle, "rerouteTraveltime", None) or getattr(traci.vehicle, "rerouteTravelTime", None)
    if fn is None:
        raise RuntimeError("Phien ban TraCI khong co ham rerouteTraveltime.")
    fn(vid)


def _lane_load(lane_id: str, cache: dict[str, float]) -> float:
    """Diem tai cua mot lan: cang cao cang dong/ket."""
    if lane_id not in cache:
        halting = traci.lane.getLastStepHaltingNumber(lane_id)
        count = traci.lane.getLastStepVehicleNumber(lane_id)
        cache[lane_id] = 1.5 * halting + 0.5 * count
    return cache[lane_id]


def try_lane_weave_if_blocked(
    vid: str,
    curr_edge: str,
    step: int,
    last_lane_change_step: dict[str, int],
    lane_load_cache: dict[str, float] | None = None,
    cooldown: int = 10,
    blocked_speed_mps: float = 3.0,
    min_dist_to_end: float = 10.0,
    min_gain: float = 2.0,
    min_load: float = 2.5,
    duration: float = 4.0,
    early_guidance: bool = False,
    strict_target: bool = True,
) -> bool:
    """
    Chuyen sang lan thoang hon khi xe bi can tro.

    So voi ban cu:
    - Cho phep xe dang nhich/cham (khong chi xe dang chay >= 1 m/s) doi lan neu lan ben canh thoang hon.
    - Chi chon lan CO THE TIEP TUC di dung tuyen (getBestLanes -> allowsContinuation),
      tranh day xe vao lan cut/lan re sai huong gay ket cung.
    - Kiem tra an toan bang couldChangeLane truoc khi doi.
    """
    if not curr_edge or curr_edge.startswith(":"):
        return False
    if (step - last_lane_change_step.get(vid, -cooldown)) < cooldown:
        return False
    if lane_load_cache is None:
        lane_load_cache = {}

    try:
        curr_lane = traci.vehicle.getLaneIndex(vid)
        if curr_lane < 0:
            return False
        lane_count = traci.edge.getLaneNumber(curr_edge)
        if lane_count <= 1:
            return False

        spd = traci.vehicle.getSpeed(vid)
        curr_lane_id = f"{curr_edge}_{curr_lane}"
        lane_len = traci.lane.getLength(curr_lane_id)
        if (lane_len - traci.vehicle.getLanePosition(vid)) < min_dist_to_end:
            return False

        leader = traci.vehicle.getLeader(vid, 12.0)
        has_close_leader = leader is not None and leader[1] < 6.0
        curr_load = _lane_load(curr_lane_id, lane_load_cache)
        if early_guidance:
            # Dan lan som: xe nghe theo ban do so chon lan thoang hon khi con xa vach dung.
            if curr_load < min_load:
                return False
        elif not (has_close_leader or (spd < blocked_speed_mps and curr_load >= min_load)):
            return False

        allow_cont = {b[0]: bool(b[4]) for b in traci.vehicle.getBestLanes(vid)}
        best_lane, best_load = None, curr_load
        for cand in (curr_lane - 1, curr_lane + 1):
            if cand < 0 or cand >= lane_count:
                continue
            cand_id = f"{curr_edge}_{cand}"
            if not allow_cont.get(cand_id, False):
                continue
            direction = 1 if cand > curr_lane else -1
            if not traci.vehicle.couldChangeLane(vid, direction):
                continue
            if strict_target:
                # Chi sang lan ben canh khi lan do that su thong: khong co xe dung va dang chay duoc.
                if traci.lane.getLastStepHaltingNumber(cand_id) > 0:
                    continue
                if traci.lane.getLastStepVehicleNumber(cand_id) > 0 and traci.lane.getLastStepMeanSpeed(cand_id) < 3.0:
                    continue
            load = _lane_load(cand_id, lane_load_cache)
            if load + min_gain <= best_load:   # lan ben canh phai thoang hon ro ret
                best_lane, best_load = cand, load

        if best_lane is not None:
            traci.vehicle.changeLane(vid, best_lane, duration)
            last_lane_change_step[vid] = step
            return True
    except traci.TraCIException:
        return False
    return False


def apply_guided_driver_profile(vid: str, strategic_boost: float = 2.0, cooperative_min: float = 1.0) -> None:
    """
    Tai xe nghe theo ban do so biet truoc tuyen phia truoc nen:
      - chuan bi lan som hon (lcStrategic tang) -> it phai chen gap sat nut giao,
      - hop tac nhuong/chen lan tot hon (lcCooperative).
    Chi thay doi tham so mo hinh doi lan cua SUMO, khong ep xe doi lan.
    """
    try:
        strat = float(traci.vehicle.getParameter(vid, "laneChangeModel.lcStrategic"))
        coop = float(traci.vehicle.getParameter(vid, "laneChangeModel.lcCooperative"))
        traci.vehicle.setParameter(vid, "laneChangeModel.lcStrategic", f"{min(strat * strategic_boost, 8.0):.2f}")
        traci.vehicle.setParameter(vid, "laneChangeModel.lcCooperative", f"{max(coop, cooperative_min):.2f}")
    except (traci.TraCIException, ValueError):
        pass


def _route_cost(edges: list[str], cost: dict[str, float]) -> float:
    return sum(cost.get(e, 0.0) for e in edges)


def try_digital_map_reroute(
    vid: str,
    edge_cost: dict[str, float],
    min_gain: float = 0.10,
    min_dist_to_end: float = 25.0,
) -> bool:
    """
    Xe nghe theo ban do so: dinh tuyen lai, nhung CHI GIU tuyen moi khi
      (1) chi phi uoc tinh thap hon tuyen cu it nhat `min_gain` va
      (2) xe van co duong chuyen lan hop le sang tuyen moi (khong bi ket sai lan).
    Neu khong dat -> khoi phuc tuyen cu. Tra ve True neu doi tuyen thanh cong.
    """
    old_route = list(traci.vehicle.getRoute(vid))
    idx = traci.vehicle.getRouteIndex(vid)
    if idx < 0 or idx >= len(old_route) - 1:
        return False
    old_rem = old_route[idx + 1:]

    reroute_vehicle_compat(vid)

    new_route = list(traci.vehicle.getRoute(vid))
    new_idx = max(0, traci.vehicle.getRouteIndex(vid))
    new_rem = new_route[new_idx + 1:]
    if new_rem == old_rem:
        return False
    if len(set(new_route[new_idx:])) != len(new_route[new_idx:]):
        # Tuyen moi di vong lap lai mot edge -> khong hop ly, tu choi va khoi phuc.
        try:
            traci.vehicle.setRoute(vid, old_route[idx:])
        except traci.TraCIException:
            pass
        return False

    gain_ok = _route_cost(new_rem, edge_cost) <= (1.0 - min_gain) * _route_cost(old_rem, edge_cost)

    lane_ok = True
    try:
        curr_lane_id = traci.vehicle.getLaneID(vid)
        dist_left = traci.lane.getLength(curr_lane_id) - traci.vehicle.getLanePosition(vid)
        cont = {b[0]: bool(b[4]) for b in traci.vehicle.getBestLanes(vid)}
        if not cont.get(curr_lane_id, False):
            # lan hien tai khong noi duoc sang tuyen moi: can du cho de doi lan
            lane_ok = dist_left >= min_dist_to_end and any(cont.values())
    except traci.TraCIException:
        lane_ok = False

    if gain_ok and lane_ok:
        return True

    try:
        traci.vehicle.setRoute(vid, old_route[idx:])
    except traci.TraCIException:
        pass
    return False


def init_live_markdown(md_path: Path, net_file: str, rou_file: str, focus_edge: str, max_steps: int) -> None:
    header = [
        "# BÁO CÁO KHẢO SÁT MÔ PHỎNG ITS — NGÃ TƯ HÀNG XANH (SUMO + TRACI)",
        "",
        f"- **Mạng lưới:** `{net_file}` | **Luồng xe:** `{rou_file}`",
        f"- **Edge khảo sát trục chính:** `{focus_edge}` | **Bước tối đa:** `{max_steps}`",
        "",
        "## 1. Kết quả khảo sát từng kịch bản ",
        "",
    ]
    md_path.write_text("\n".join(header) + "\n", encoding="utf-8")


def append_scenario_to_markdown(md_path: Path, r: dict) -> None:
    top_str = ", ".join(
        f"`{item['edge']}` ({item['max_xe']} xe)"
        for item in r.get("top_edge_hang_doi", [])
    ) or "Không ghi nhận"

    block = [
        f"### Kịch bản: `{r['kich_ban']}` — {r.get('ten_hien_thi', r['kich_ban'])}",
        "",
        f"- **Số bước chạy:** {r['so_buoc']} | **Thời gian thực thi:** {r['thoi_gian_chay_s']}s | **Xe đổi lộ trình:** {r['xe_doi_lo_trinh']} | **Lượt đổi làn thực tế:** {r.get('so_lan_doi_lan', 0)} | **Lượt ép chen làn (TraCI):** {r.get('so_lan_chen_lan', 0)}",
        f"- **Xe hoàn tất:** {r['xe_hoan_tat']} | **TG đi TB:** {r['thoi_gian_di_tb_s']}s | **TG chờ TB:** {r['thoi_gian_cho_tb_s']}s",
        f"- **Hàng đợi TB:** {r['hang_doi_tb_xe']} xe | **Hàng đợi max:** {r['hang_doi_max_xe']} xe | **Vận tốc TB:** {r['toc_do_tb_kmh']} km/h",
        f"- **Top edge hàng đợi lớn nhất:** {top_str}",
        "",
    ]
    with md_path.open("a", encoding="utf-8") as f:
        f.write("\n".join(block) + "\n")


def append_summary_and_charts_to_markdown(
    md_path: Path,
    results: list[dict],
    chart_files: list[str],
    demo_info: dict | None = None,
) -> None:
    lines = [
        "## 2. Bảng so sánh tổng hợp giữa các kịch bản",
        "",
        "| Kịch bản | Bước | Chạy (s) | Xe hoàn tất | Đổi route | Đổi làn | TG chờ TB (s) | Hàng đợi TB (xe) | Hàng đợi max (xe) | Vận tốc TB (km/h) |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for r in results:
        lines.append(
            f"| `{r['kich_ban']}` | {r['so_buoc']} | {r['thoi_gian_chay_s']} | {r['xe_hoan_tat']} | "
            f"{r['xe_doi_lo_trinh']} | {r.get('so_lan_doi_lan', 0)} | {r['thoi_gian_cho_tb_s']} | {r['hang_doi_tb_xe']} | "
            f"{r['hang_doi_max_xe']} | {r['toc_do_tb_kmh']} |"
        )

    if demo_info:
        lines.extend([
            "",
            "## 3. Chạy demo SUMO và đóng xuất kết quả",
            "",
            f"- **Trạng thái:** {demo_info['trang_thai']}",
            f"- **Số bước demo:** {demo_info['so_buoc']} | **Thời lượng demo:** {demo_info['thoi_gian_chay_s']}s",
            f"- **Xe hoàn tất trong demo:** {demo_info['xe_hoan_tat']} | **Xe đổi lộ trình:** {demo_info['xe_doi_lo_trinh']} | **Hàng đợi max:** {demo_info['hang_doi_max_xe']} xe",
        ])

    if chart_files:
        lines.extend(["", "## 4. Hai sơ đồ khảo sát kết quả", ""])
        for img in chart_files:
            lines.append(f"![{img}]({img})")

    with md_path.open("a", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")


def simulate_case(
    cfg_file: str | None,
    net_file: str,
    rou_file: str,
    mode: str,
    reroute_ratio: float = 0.5,
    max_steps: int = 300,
    speed_threshold: float = 4.0,
    reroute_interval: int = 15,
    reroute_cooldown: int = 45,
    use_gui: bool = False,
    sample_interval: int = 2,
    focus_edge: str = "E31",
    auto_close_gui: bool = False,
    gui_close_delay_s: float = 0.5,
    gui_step_delay_ms: int = 15,
    fast_traci: bool = True,
    force_weave: bool = False,
    seed: int = 42,
    guided_profile: bool = True,
    strategic_boost: float = 3.0,
) -> dict:
    t_start = time.perf_counter()
    binary = sumolib.checkBinary("sumo-gui" if use_gui else "sumo")
    abs_net = os.path.abspath(net_file)
    abs_rou = os.path.abspath(rou_file)

    cmd = [binary]
    if cfg_file and os.path.exists(os.path.abspath(cfg_file)):
        cmd += ["-c", os.path.abspath(cfg_file)]
    cmd += [
        "-n", abs_net,
        "-r", abs_rou,
        "--no-warnings", "true",
        "--ignore-route-errors", "true",
        "--duration-log.disable", "true",
        "--seed", str(seed),                 # cung seed -> 3 kich ban so sanh cong bang
        "--end", str(max_steps * 10),        # khong de SUMO tu cat ngan; vong lap while moi la gioi han that
    ]
    if use_gui:
        cmd.extend(["--start", "true", "--delay", str(max(0, gui_step_delay_ms))])
        if auto_close_gui:
            cmd.extend(["--quit-on-end", "true"])
        print(f"[DEMO SUMO] Đang mở {binary} (tối đa {max_steps} bước, chế độ={mode}, tỷ lệ={int(reroute_ratio*100)}%)...")

    edge_lengths = get_edge_ids_and_lengths(abs_net)
    monitored_edges = list(edge_lengths.keys())
    has_focus = focus_edge in edge_lengths

    traci.start(cmd)

    # Thoi gian di chuyen tu do + chi phi da lam muot (EMA) cua tung edge cho ban do so.
    free_tt: dict[str, float] = {}
    for eid, ln in edge_lengths.items():
        try:
            vmax = max(traci.lane.getMaxSpeed(f"{eid}_0"), 1.0)
        except traci.TraCIException:
            vmax = 13.89
        free_tt[eid] = ln / vmax
    edge_cost: dict[str, float] = dict(free_tt)

    depart_time: dict[str, float] = {}
    wait_time: dict[str, float] = defaultdict(float)
    speed_sum: dict[str, float] = defaultdict(float)
    speed_cnt: dict[str, int] = defaultdict(int)
    rerouted_ids: set[str] = set()
    last_reroute_step: dict[str, int] = {}
    last_lane_change_step: dict[str, int] = {}
    lane_weave_count = 0
    lane_change_count = 0
    last_lane_of: dict[str, str] = {}

    done_travel: list[float] = []
    done_wait: list[float] = []
    done_speed: list[float] = []
    max_queue_by_edge: dict[str, int] = defaultdict(int)

    queue_sum = 0.0
    queue_samples_cnt = 0
    speed_kmh_sum = 0.0
    speed_kmh_cnt = 0
    congestion_events = 0
    timeline: list[dict] = []

    # Tham so phan luong (lien tuc theo ty le, khong gan cung 30%/50%):
    #   ty le = phan tram tai xe NGHE THEO ban do so khi ban do goi y tuyen khac.
    eff_interval = max(5, min(reroute_interval, 10))
    eff_cooldown = max(20, reroute_cooldown)
    max_reroute_per_tick = max(4, int(24 * reroute_ratio))
    weave_interval = 3
    max_weave_per_tick = 25
    self_weave_prob = 0.04
    weave_cooldown = 10
    weave_gain = 2.0
    status = "ok"

    step = 0
    try:
        while step < max_steps:
            # Luon chay du max_steps buoc cho moi kich ban, khong dung som khi mang tam thoi vang xe.
            traci.simulationStep()
            now = traci.simulation.getTime()
            step += 1

            for vid in traci.simulation.getDepartedIDList():
                depart_time[vid] = now
                if guided_profile and mode == "reroute" and deterministic_ratio_score(f"{vid}_guided") < reroute_ratio:
                    apply_guided_driver_profile(vid, strategic_boost)

            active = traci.vehicle.getIDList()
            need_reroute_tick = (mode == "reroute") and (step >= 10) and (step % eff_interval == 0)
            need_sample_tick = (step % sample_interval == 0) or (step == max_steps)

            # Dem so lan doi lan THUC TE (SUMO tu doi lan + chuyen lan do TraCI yeu cau).
            for vid in active:
                try:
                    lid = traci.vehicle.getLaneID(vid)
                except traci.TraCIException:
                    continue
                if not lid or lid.startswith(":"):
                    last_lane_of.pop(vid, None)
                    continue
                prev_lid = last_lane_of.get(vid)
                if prev_lid and prev_lid != lid and prev_lid.rsplit("_", 1)[0] == lid.rsplit("_", 1)[0]:
                    lane_change_count += 1
                last_lane_of[vid] = lid

            if (not fast_traci) or need_sample_tick or need_reroute_tick:
                for vid in active:
                    spd = traci.vehicle.getSpeed(vid)
                    speed_sum[vid] += spd
                    speed_cnt[vid] += 1
                    speed_kmh_sum += spd * 3.6
                    speed_kmh_cnt += 1
                    w = traci.vehicle.getWaitingTime(vid)
                    if w > wait_time[vid]:
                        wait_time[vid] = w

            # Chuyen lan thong minh. Xe "nghe theo ban do so" (ty le = reroute_ratio, co dinh theo tung xe)
            # luon duoc danh gia lan thoang hon; xe tu lai (khong dung ban do) chi doi lan ngau nhien thua.
            if force_weave and step % weave_interval == 0:
                load_cache: dict[str, float] = {}
                weaved = 0
                for vid in active:
                    if weaved >= max_weave_per_tick:
                        break
                    guided = deterministic_ratio_score(f"{vid}_guided") < reroute_ratio
                    if not guided and deterministic_ratio_score(f"{vid}_{step // 16}") > self_weave_prob:
                        continue
                    try:
                        curr_edge = traci.vehicle.getRoadID(vid)
                    except traci.TraCIException:
                        continue
                    if try_lane_weave_if_blocked(
                        vid, curr_edge, step, last_lane_change_step, load_cache,
                        cooldown=weave_cooldown, min_gain=weave_gain,
                    ):
                        lane_weave_count += 1
                        weaved += 1

            congested = []
            step_queue = 0
            focus_queue = 0
            adapt_end = now + 2 * eff_interval

            for eid in monitored_edges:
                try:
                    veh_cnt = traci.edge.getLastStepVehicleNumber(eid)
                    if veh_cnt == 0:
                        observed = free_tt[eid]
                        mean_spd, halting = 0.0, 0
                    else:
                        mean_spd = traci.edge.getLastStepMeanSpeed(eid)
                        halting = traci.edge.getLastStepHaltingNumber(eid)
                        observed = min(edge_lengths[eid] / max(mean_spd, 0.5), free_tt[eid] * 10.0)
                        observed += 1.5 * halting      # phat them theo so xe dang dung
                except traci.TraCIException:
                    continue

                # EMA: tranh dao dong, va CAP NHAT CA EDGE VANG XE (ban cu bo qua -> thoi gian cu bi "dong bang").
                edge_cost[eid] = 0.5 * edge_cost[eid] + 0.5 * observed

                if veh_cnt == 0:
                    if need_reroute_tick:
                        try:
                            traci.edge.adaptTraveltime(eid, edge_cost[eid], now, adapt_end)
                        except traci.TraCIException:
                            pass
                    continue

                q_len = halting if halting > 0 else (
                    veh_cnt if (veh_cnt >= 5 and mean_spd < speed_threshold) else 0
                )
                if eid == focus_edge:
                    focus_queue = q_len
                if q_len > step_queue:
                    step_queue = q_len
                if q_len > max_queue_by_edge[eid]:
                    max_queue_by_edge[eid] = q_len
                if veh_cnt >= 4 and mean_spd < speed_threshold:
                    congested.append(eid)

                if need_reroute_tick:
                    try:
                        # Co han thoi gian hieu luc -> het ket thi gia tri tu het han.
                        traci.edge.adaptTraveltime(eid, edge_cost[eid], now, adapt_end)
                    except traci.TraCIException:
                        pass

            q_curr = focus_queue if has_focus else step_queue
            queue_sum += q_curr
            queue_samples_cnt += 1
            if congested:
                congestion_events += 1

            if need_reroute_tick and congested:
                congested_set = set(congested)
                rerouted_this_tick = 0
                for vid in active:
                    if rerouted_this_tick >= max_reroute_per_tick:
                        break
                    if (step - last_reroute_step.get(vid, -eff_cooldown)) < eff_cooldown:
                        continue
                    try:
                        curr_edge = traci.vehicle.getRoadID(vid)
                        if not curr_edge or curr_edge.startswith(":"):
                            continue
                        route = traci.vehicle.getRoute(vid)
                        idx = traci.vehicle.getRouteIndex(vid)
                        if idx < 0 or idx >= len(route) - 2:
                            continue
                        # Chi xet xe con it nhat 2 edge phia truoc, va tuyen phia truoc di qua diem ket.
                        if not any(e in congested_set for e in route[idx + 1:]):
                            continue
                        # Ty le tai xe nghe theo ban do so (on dinh theo tung xe, khong doi lien tuc).
                        if deterministic_ratio_score(f"{vid}_{step // 60}") >= reroute_ratio:
                            continue
                        last_reroute_step[vid] = step
                        if try_digital_map_reroute(vid, edge_cost):
                            rerouted_ids.add(vid)
                            rerouted_this_tick += 1
                    except (traci.TraCIException, RuntimeError):
                        continue

            for vid in traci.simulation.getArrivedIDList():
                if vid in depart_time:
                    done_travel.append(now - depart_time[vid])
                    done_wait.append(wait_time[vid])
                    cnt = speed_cnt.get(vid, 0)
                    done_speed.append((speed_sum.get(vid, 0.0) / cnt) if cnt else 0.0)
                    depart_time.pop(vid, None)
                    wait_time.pop(vid, None)
                    speed_sum.pop(vid, None)
                    speed_cnt.pop(vid, None)
                last_reroute_step.pop(vid, None)
                last_lane_change_step.pop(vid, None)
                last_lane_of.pop(vid, None)

            if need_sample_tick:
                timeline.append({
                    "giay": int(now),
                    "hang_doi_focus": q_curr,
                    "xe_dang_chay": len(active),
                    "xe_hoan_tat": len(done_travel),
                    "xe_doi_lo_trinh": len(rerouted_ids),
                    "so_lan_chen_lan": lane_weave_count,
                    "so_lan_doi_lan": lane_change_count,
                    "hang_doi_nhip": step_queue,
                    "so_edge_un_tac": len(congested),
                })

        if use_gui and auto_close_gui:
            if gui_close_delay_s > 0:
                time.sleep(gui_close_delay_s)
            print("[DEMO SUMO] Hoàn tất chạy SUMO, đang xuất dữ liệu...")
    except traci.exceptions.FatalTraCIError as exc:
        # SUMO bi dong dot ngot: khong de ca chuoi kich ban sap, ghi nhan buoc da chay duoc.
        status = f"SUMO dong som o buoc {step}: {exc}"
        print(f"[CANH BAO] {status}")
    finally:
        try:
            traci.close()
        except Exception:
            pass

    if step < max_steps:
        print(f"[CANH BAO] Kịch bản {mode} {int(reroute_ratio*100)}% chỉ chạy {step}/{max_steps} bước.")

    top_edges = sorted(max_queue_by_edge.items(), key=lambda x: x[1], reverse=True)[:5]
    avg_queue = round(queue_sum / queue_samples_cnt, 1) if queue_samples_cnt else 0.0
    avg_speed_kmh = round(speed_kmh_sum / speed_kmh_cnt, 1) if speed_kmh_cnt else 0.0
    elapsed_s = round(time.perf_counter() - t_start, 2)

    pct = int(round(reroute_ratio * 100))
    return {
        "kich_ban": "baseline" if mode == "baseline" else f"reroute_{pct}pct",
        "ten_hien_thi": (
            "Kịch bản 1: Không phân luồng (0%)"
            if mode == "baseline"
            else f"Kịch bản: Phân luồng bản đồ số ({pct}%)"
        ),
        "nhan_cot": "KB1: 0%\n(Không bản đồ)" if mode == "baseline" else f"KB ({pct}%)\n(Phân luồng {pct}%)",
        "so_buoc": step,
        "trang_thai": status,
        "thoi_gian_chay_s": elapsed_s,
        "xe_hoan_tat": len(done_travel),
        "xe_doi_lo_trinh": len(rerouted_ids),
        "so_lan_chen_lan": lane_weave_count,
        "so_lan_doi_lan": lane_change_count,
        "thoi_gian_di_tb_s": round(sum(done_travel) / len(done_travel), 2) if done_travel else 0.0,
        "thoi_gian_cho_tb_s": round(sum(done_wait) / len(done_wait), 2) if done_wait else 0.0,
        "toc_do_tb_kmh": avg_speed_kmh,
        "hang_doi_tb_xe": avg_queue,
        "hang_doi_max_xe": max(max_queue_by_edge.values()) if max_queue_by_edge else 0,
        "so_nhip_un_tac": congestion_events,
        "top_edge_hang_doi": [{"edge": eid, "max_xe": q} for eid, q in top_edges],
        "dien_bien_theo_thoi_gian": timeline,
    }


def generate_two_clear_survey_charts(
    results: list[dict],
    out_prefix: str,
    focus_edge: str = "E31",
    activation_threshold: float = 12.0,
) -> list[str]:
    if not HAS_MATPLOTLIB or not results:
        return []

    plt.rcParams["font.sans-serif"] = ["DejaVu Sans", "Arial"]
    plt.rcParams["axes.unicode_minus"] = False

    chart1_path = f"{out_prefix}_so_do_1_bien_thien.png"
    fig1, ax1 = plt.subplots(figsize=(9.5, 5.4))
    palette = ["#C0262D", "#EA7A15", "#1F8A3B", "#1D6FD6"]
    linestyles = ["-", "--", "-.", ":"]
    linewidths = [2.4, 2.0, 1.7, 1.7]
    alphas = [0.95, 0.90, 0.85, 0.85]

    max_y1 = activation_threshold
    for idx, r in enumerate(results):
        tl = r.get("dien_bien_theo_thoi_gian", [])
        if not tl:
            continue
        xs = np.array([pt["giay"] for pt in tl], dtype=float)
        ys = np.array([pt.get("hang_doi_focus", pt.get("hang_doi_nhip", 0)) for pt in tl], dtype=float)
        if len(ys) > 0:
            max_y1 = max(max_y1, float(np.max(ys)))

        col = palette[idx % len(palette)]
        ls = linestyles[idx % len(linestyles)]
        lw = linewidths[idx % len(linewidths)]
        al = alphas[idx % len(alphas)]

        ax1.plot(
            xs,
            ys,
            color=col,
            linestyle=ls,
            linewidth=lw,
            alpha=al,
            zorder=10 - idx,
            label=r.get("ten_hien_thi", r["kich_ban"]),
        )
        if idx == 0:
            ax1.fill_between(xs, ys, color=col, alpha=0.06)

    ax1.axhline(
        activation_threshold,
        color="#4B5563",
        linestyle="--",
        linewidth=1.3,
        zorder=2,
        label=f"Ngưỡng kích hoạt bản đồ số ({activation_threshold:g} xe)",
    )
    ax1.set_ylim(0, max(15.0, max_y1 * 1.15))
    ax1.set_title(f"Sơ đồ khảo sát 1: Biến thiên hàng đợi trên trục chính ({focus_edge})", fontsize=12, fontweight="bold", pad=12)
    ax1.set_xlabel("Thời gian mô phỏng (giây)", fontsize=10.5)
    ax1.set_ylabel("Số phương tiện dừng chờ (xe)", fontsize=10.5)
    ax1.grid(True, linestyle="--", linewidth=0.6, alpha=0.35)
    ax1.spines["top"].set_visible(False)
    ax1.spines["right"].set_visible(False)
    ax1.legend(loc="upper left", fontsize=9, frameon=True, facecolor="white", framealpha=0.95)
    fig1.tight_layout()
    fig1.savefig(chart1_path, dpi=200)
    plt.close(fig1)

    chart2_path = f"{out_prefix}_so_do_2_so_sanh.png"
    fig2, ax2 = plt.subplots(figsize=(8.8, 5.2))

    x_labels = [r.get("nhan_cot", r["kich_ban"]) for r in results]
    avg_queues = [r.get("hang_doi_tb_xe", 0.0) for r in results]
    avg_speeds = [r.get("toc_do_tb_kmh", 0.0) for r in results]

    x_pos = np.arange(len(results))
    width = 0.34

    bars_q = ax2.bar(
        x_pos - width / 2,
        avg_queues,
        width,
        color="#2563EB",
        edgecolor="#1E40AF",
        linewidth=0.8,
        label="Hàng đợi TB (xe)",
    )
    bars_v = ax2.bar(
        x_pos + width / 2,
        avg_speeds,
        width,
        color="#16A34A",
        edgecolor="#166534",
        linewidth=0.8,
        label="Vận tốc TB (km/h)",
    )

    ax2.set_title("Sơ đồ khảo sát 2: So sánh hiệu quả giữa các kịch bản", fontsize=12, fontweight="bold", pad=12)
    ax2.set_xticks(x_pos)
    ax2.set_xticklabels(x_labels, fontsize=9.5)
    ax2.set_ylabel("Giá trị trung bình", fontsize=10.5)
    ax2.grid(axis="y", linestyle="--", linewidth=0.6, alpha=0.35)
    ax2.spines["top"].set_visible(False)
    ax2.spines["right"].set_visible(False)
    ax2.legend(loc="upper right", fontsize=9, frameon=True, facecolor="white", framealpha=0.92)

    max_val = max(avg_queues + avg_speeds + [1.0])
    ax2.set_ylim(0, max_val * 1.2)

    for bar, val in zip(bars_q, avg_queues):
        ax2.text(
            bar.get_x() + bar.get_width() / 2,
            bar.get_height() + max_val * 0.018,
            f"{val:.1f}",
            ha="center",
            va="bottom",
            fontsize=9.5,
            fontweight="bold",
            color="#1E3A8A",
        )

    for bar, val in zip(bars_v, avg_speeds):
        ax2.text(
            bar.get_x() + bar.get_width() / 2,
            bar.get_height() + max_val * 0.018,
            f"{val:.1f}",
            ha="center",
            va="bottom",
            fontsize=9.5,
            fontweight="bold",
            color="#14532D",
        )

    fig2.tight_layout()
    fig2.savefig(chart2_path, dpi=200)
    plt.close(fig2)

    return [chart1_path, chart2_path]


def print_console_summary(results: list[dict]) -> None:
    print("\n" + "=" * 114)
    print(f"{'KICH BAN':<18} {'CHAY (s)':>9} {'HOAN TAT':>9} {'DOI ROUTE':>9} {'DOI LAN':>9} {'TG CHO (s)':>11} {'QUEUE TB':>10} {'VAN TOC':>10}")
    print("-" * 114)
    for r in results:
        print(
            f"{r['kich_ban']:<18} "
            f"{r['thoi_gian_chay_s']:>9} "
            f"{r['xe_hoan_tat']:>9} "
            f"{r['xe_doi_lo_trinh']:>9} "
            f"{r.get('so_lan_doi_lan', 0):>9} "
            f"{r['thoi_gian_cho_tb_s']:>11} "
            f"{r['hang_doi_tb_xe']:>10} "
            f"{r['toc_do_tb_kmh']:>10}"
        )
    print("=" * 114)



def validate_run_arguments(args: argparse.Namespace) -> None:
    """Kiểm tra đầu vào trước khi mở SUMO để tránh chạy thiếu kịch bản hoặc sai file."""
    required_files = {
        "SUMO config": args.cfg,
        "network": args.net,
        "route": args.rou,
    }
    missing = [f"{label}: {path}" for label, path in required_files.items()
               if not Path(path).is_file()]
    if missing:
        raise FileNotFoundError(
            "Không tìm thấy file đầu vào:\n  - " + "\n  - ".join(missing)
            + "\nHãy mở Terminal tại đúng thư mục dự án hoặc cung cấp đường dẫn đầy đủ."
        )

    if args.max_steps <= 0:
        raise ValueError("--max-steps phải lớn hơn 0.")
    if args.sample_interval <= 0:
        raise ValueError("--sample-interval phải lớn hơn 0.")
    if not args.ratios:
        raise ValueError("Cần có ít nhất một tỷ lệ phân luồng trong --ratios.")

    normalized = []
    for ratio in args.ratios:
        if not 0.0 < ratio < 1.0:
            raise ValueError(
                f"Tỷ lệ phân luồng không hợp lệ: {ratio}. "
                "Kịch bản 0% đã được chạy tự động; --ratios chỉ nhận giá trị từ 0 đến 1."
            )
        if not any(abs(ratio - old) < 1e-9 for old in normalized):
            normalized.append(ratio)
    args.ratios = normalized

    if args.reroute_interval <= 0 or args.reroute_cooldown < 0:
        raise ValueError("--reroute-interval phải > 0 và --reroute-cooldown phải >= 0.")

    # Kiểm tra edge khảo sát tồn tại trong mạng SUMO trước khi bắt đầu mô phỏng.
    net_root = ET.parse(args.net).getroot()
    available_edges = {
        edge.get("id") for edge in net_root.findall("edge")
        if edge.get("id") and not edge.get("id", "").startswith(":")
    }
    if args.focus_edge not in available_edges:
        raise ValueError(
            f"Không tìm thấy edge '{args.focus_edge}' trong {args.net}. "
            f"Vui lòng kiểm tra --focus-edge."
        )


def main() -> None:
    t_total = time.perf_counter()
    parser = argparse.ArgumentParser(description="Khảo sát ITS Hàng Xanh, ghi .md nối tiếp, xuất 2 sơ đồ & demo SUMO tự đóng")
    parser.add_argument("--cfg", default="hangxanh.sumocfg")
    parser.add_argument("--net", default="hangxanh.net.xml")
    parser.add_argument("--rou", default="hangxanh.rou.xml")
    parser.add_argument("--ratios", nargs="+", type=float, default=[0.3, 0.5])
    parser.add_argument("--max-steps", type=int, default=300)
    parser.add_argument("--sample-interval", type=int, default=2)
    parser.add_argument("--focus-edge", default="E31")
    parser.add_argument("--threshold", type=float, default=12.0)
    parser.add_argument("--reroute-interval", type=int, default=15)
    parser.add_argument("--reroute-cooldown", type=int, default=45)
    parser.add_argument("--format", choices=["md", "json", "both"], default="both")
    parser.add_argument("--charts", action="store_true")
    parser.add_argument("--demo-sumo", action="store_true")
    parser.add_argument("--demo-first", action="store_true", help="Mở SUMO-GUI demo chạy trước rồi mới chạy các kịch bản nền")
    parser.add_argument("--demo-steps", type=int, default=100)
    parser.add_argument("--gui-close-delay", type=float, default=0.5)
    parser.add_argument("--gui-step-delay", type=int, default=15)
    parser.add_argument("--no-fast-traci", action="store_true")
    parser.add_argument("--gui", action="store_true")
    parser.add_argument("--seed", type=int, default=42, help="Seed SUMO, giữ cố định để 3 kịch bản so sánh công bằng")
    parser.add_argument("--force-weave", action="store_true", help="Bật ép đổi làn qua TraCI khi bị cản (mặc định TẮT vì làm giảm tốc độ chung)")
    parser.add_argument("--strategic-boost", type=float, default=3.0, help="Hệ số chuẩn bị làn sớm của xe nghe theo bản đồ số")
    parser.add_argument("--no-guided-profile", action="store_true", help="Tắt hồ sơ lái xe nghe theo bản đồ số")
    parser.add_argument("--out-prefix", default="Ket_Qua_Mo_Phong_Hang_Xanh")
    args = parser.parse_args()
    validate_run_arguments(args)

    print("\n[THIET LAP] Chuỗi kịch bản sẽ chạy theo thứ tự:")
    print("  1) 0%  - Không phân luồng (baseline)")
    for index, ratio in enumerate(args.ratios, start=2):
        print(f"  {index}) {ratio * 100:g}% - Phân luồng bản đồ số")
    if args.gui:
        print("[SUMO-GUI] GUI được bật cho TỪNG kịch bản; mỗi lần chạy xong cửa sổ sẽ đóng.")
        print(f"[SUMO-GUI] Độ trễ mỗi bước: {max(0, args.gui_step_delay)} ms")

    fast_traci = not args.no_fast_traci
    md_path = Path(f"{args.out_prefix}.md")
    if args.format in ("md", "both"):
        init_live_markdown(md_path, args.net, args.rou, args.focus_edge, args.max_steps)

    demo_info: dict | None = None
    demo_ratio = args.ratios[-1] if args.ratios else 0.5

    def run_demo_gui() -> dict:
        demo_run = simulate_case(
            cfg_file=args.cfg,
            net_file=args.net,
            rou_file=args.rou,
            mode="reroute",
            reroute_ratio=demo_ratio,
            max_steps=args.demo_steps,
            reroute_interval=args.reroute_interval,
            reroute_cooldown=args.reroute_cooldown,
            use_gui=True,
            sample_interval=max(1, args.sample_interval),
            focus_edge=args.focus_edge,
            auto_close_gui=True,
            gui_close_delay_s=args.gui_close_delay,
            gui_step_delay_ms=args.gui_step_delay,
            fast_traci=fast_traci,
            force_weave=args.force_weave,
            strategic_boost=args.strategic_boost,
            guided_profile=not args.no_guided_profile,
            seed=args.seed,
        )
        return {
            "trang_thai": f"Đã mở SUMO-GUI chạy {demo_run['so_buoc']} bước với tỷ lệ {int(demo_ratio*100)}% và tự đóng để xuất kết quả",
            "so_buoc": demo_run["so_buoc"],
            "thoi_gian_chay_s": demo_run["thoi_gian_chay_s"],
            "xe_hoan_tat": demo_run["xe_hoan_tat"],
            "xe_doi_lo_trinh": demo_run["xe_doi_lo_trinh"],
            "hang_doi_max_xe": demo_run["hang_doi_max_xe"],
        }

    if args.demo_sumo and args.demo_first:
        demo_info = run_demo_gui()

    results: list[dict] = []

    print("\n" + "=" * 72)
    print("[BAT DAU] KICH BAN 0% - KHONG PHAN LUONG")
    print("=" * 72)
    base_res = simulate_case(
        cfg_file=args.cfg,
        net_file=args.net,
        rou_file=args.rou,
        mode="baseline",
        reroute_ratio=0.0,
        max_steps=args.max_steps,
        reroute_interval=args.reroute_interval,
        reroute_cooldown=args.reroute_cooldown,
        use_gui=args.gui,
        sample_interval=args.sample_interval,
        focus_edge=args.focus_edge,
        fast_traci=fast_traci,
        force_weave=args.force_weave,
            strategic_boost=args.strategic_boost,
            guided_profile=not args.no_guided_profile,
        seed=args.seed,
    )
    results.append(base_res)
    if args.format in ("md", "both"):
        append_scenario_to_markdown(md_path, base_res)

    for r in args.ratios:
        print("\n" + "=" * 72)
        print(f"[BAT DAU] KICH BAN PHAN LUONG {r * 100:g}%")
        print("=" * 72)
        sc_res = simulate_case(
            cfg_file=args.cfg,
            net_file=args.net,
            rou_file=args.rou,
            mode="reroute",
            reroute_ratio=r,
            max_steps=args.max_steps,
            reroute_interval=args.reroute_interval,
            reroute_cooldown=args.reroute_cooldown,
            use_gui=args.gui,
            sample_interval=args.sample_interval,
            focus_edge=args.focus_edge,
            fast_traci=fast_traci,
            force_weave=args.force_weave,
            strategic_boost=args.strategic_boost,
            guided_profile=not args.no_guided_profile,
            seed=args.seed,
        )
        results.append(sc_res)
        if args.format in ("md", "both"):
            append_scenario_to_markdown(md_path, sc_res)

    if args.demo_sumo and not args.demo_first:
        demo_info = run_demo_gui()

    print_console_summary(results)

    chart_files: list[str] = []
    if args.charts:
        if HAS_MATPLOTLIB:
            chart_files = generate_two_clear_survey_charts(
                results,
                args.out_prefix,
                focus_edge=args.focus_edge,
                activation_threshold=args.threshold,
            )
            for cf in chart_files:
                print(f"[IMG]  Đã xuất sơ đồ khảo sát: {os.path.abspath(cf)}")
        else:
            print("[WARN] Chưa cài matplotlib/numpy. Chạy: pip install matplotlib numpy")

    if args.format in ("md", "both"):
        append_summary_and_charts_to_markdown(md_path, results, chart_files, demo_info=demo_info)
        print(f"[MD]   Đã hoàn tất ghi báo cáo: {os.path.abspath(md_path)}")

    if args.format in ("json", "both"):
        json_path = f"{args.out_prefix}.json"
        payload = {
            "net_file": args.net,
            "rou_file": args.rou,
            "focus_edge": args.focus_edge,
            "max_steps": args.max_steps,
            "demo_sumo": demo_info,
            "charts": chart_files,
            "scenarios": results,
        }
        Path(json_path).write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"[JSON] Đã lưu dữ liệu: {os.path.abspath(json_path)}")

    print(f"Tổng thời gian chạy toàn bộ phiên: {round(time.perf_counter() - t_total, 2)}s")


if __name__ == "__main__":
    main()