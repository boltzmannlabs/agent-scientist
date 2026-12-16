#!/usr/bin/env python3
"""Render any XDL (.xdl) file as a crisp, overlap-free hardware & process graph PNG."""
from __future__ import annotations

import math
import sys
import xml.etree.ElementTree as ET
from pathlib import Path


def _collect_steps(root: ET.Element) -> list[ET.Element]:
    proc = root.find(".//Procedure")
    steps: list[ET.Element] = []
    for child in (list(proc) if proc is not None else []):
        if child.tag in {"Prep", "Reaction", "Workup", "Purification"} and len(list(child)) > 0:
            steps.extend(list(child))
        else:
            steps.append(child)
    return steps


def _load_fonts():
    from PIL import ImageFont

    candidates_bold = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
    ]
    candidates_reg = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
    ]
    bold_path = next((p for p in candidates_bold if Path(p).is_file()), None)
    reg_path = next((p for p in candidates_reg if Path(p).is_file()), None)
    if bold_path and reg_path:
        return (
            ImageFont.truetype(bold_path, 22),
            ImageFont.truetype(bold_path, 15),
            ImageFont.truetype(reg_path, 13),
            ImageFont.truetype(bold_path, 12),
        )
    f = ImageFont.load_default()
    return f, f, f, f


def _text_w(draw, text: str, font) -> int:
    bb = draw.textbbox((0, 0), text, font=font)
    return int(bb[2] - bb[0])


def _vessel_style(vid: str, vtype: str) -> tuple[str, str]:
    low = f"{vid} {vtype}".lower()
    if "reactor" in low:
        return "#7f1d1d", "#f87171"
    if "sep" in low:
        return "#4c1d95", "#a78bfa"
    if "filter" in low:
        return "#701a75", "#e879f9"
    if "product" in low or "rotavap" in low or "evap" in low:
        return "#14532d", "#4ade80"
    if "waste" in low:
        return "#1f2937", "#9ca3af"
    return "#1e3a8a", "#60a5fa"


def _is_workup_reagent(name: str, role: str) -> bool:
    r_low = role.lower()
    n_low = name.lower()
    if any(k in r_low for k in ("quench", "wash", "extract")):
        return True
    return n_low in {
        "water", "brine", "h2o", "nacl", "nahco3", "ethyl_acetate",
        "etoac", "dcm", "dichloromethane", "ether", "diethyl_ether",
    }


def _fmt_steps(nums: list[int]) -> str:
    if not nums:
        return ""
    if len(nums) == 1:
        return f"Step {nums[0]}"
    if nums == list(range(nums[0], nums[-1] + 1)):
        return f"Steps {nums[0]}-{nums[-1]}"
    return "Steps " + ",".join(str(n) for n in nums)


def _draw_pill_label(draw, cx: int, cy: int, text: str, font, text_color: str, bg: str = "#0f172a", border: str | None = None):
    tw = _text_w(draw, text, font)
    px, py = 10, 5
    box = [cx - tw // 2 - px, cy - 11 - py, cx + tw // 2 + px, cy + 11 + py]
    draw.rounded_rectangle(box, radius=6, fill=bg, outline=border, width=1 if border else 0)
    draw.text((cx - tw // 2, cy - 8), text, fill=text_color, font=font)


def render_xdl_png(xdl_path: Path, out_path: Path | None = None) -> Path:
    from PIL import Image, ImageDraw

    root = ET.fromstring(xdl_path.read_text(encoding="utf-8"))
    steps = _collect_steps(root)
    f_title, f_bold, f_reg, f_sec = _load_fonts()
    scratch = ImageDraw.Draw(Image.new("RGB", (10, 10)))

    # 1. Discover actual hardware vessels
    vessel_order: list[str] = []
    vessel_types: dict[str, str] = {}
    for comp in root.findall(".//Hardware/Component"):
        vid = comp.attrib.get("id", "").strip()
        if vid and vid not in vessel_types:
            vessel_order.append(vid)
            vessel_types[vid] = comp.attrib.get("type", "vessel")

    def _ensure_vessel(vid: str) -> None:
        if vid and vid not in vessel_types:
            vessel_order.append(vid)
            vessel_types[vid] = "vessel"

    # 2. Classify reagents & capture per-reagent step + quantity
    rxn_reagents: list[str] = []
    workup_reagents: list[str] = []
    reagent_info: dict[str, str] = {}
    reagent_steps: dict[str, list[int]] = {}
    reagent_target: dict[str, str] = {}

    for r in root.findall(".//Reagents/Reagent"):
        rname = r.attrib.get("name", "").strip()
        role = r.attrib.get("role", "").strip()
        if not rname:
            continue
        if _is_workup_reagent(rname, role):
            workup_reagents.append(rname)
        else:
            rxn_reagents.append(rname)

    vessel_ops: dict[str, list[str]] = {}
    transfers: list[tuple[str, str, str]] = []

    def _add_op(vid: str, text: str) -> None:
        if not vid or not text:
            return
        _ensure_vessel(vid)
        lst = vessel_ops.setdefault(vid, [])
        if text not in lst:
            lst.append(text)

    for idx, s in enumerate(steps, 1):
        tag = s.tag
        a = s.attrib
        v = a.get("vessel", "")
        if tag == "Add":
            r = a.get("reagent", "")
            qty = a.get("volume") or a.get("mass") or a.get("amount") or ""
            if r:
                reagent_steps.setdefault(r, []).append(idx)
                reagent_info[r] = f"Step {idx}: {qty}".strip(": ")
                if v:
                    reagent_target.setdefault(r, v)
        elif tag in {"HeatChill", "HeatChillToTemp", "StartHeatChill"}:
            t = a.get("temp", "")
            tm = a.get("time", "")
            kind = "Cool" if a.get("purpose") == "cooling" else "Heat"
            lbl = f"Step {idx}: {kind} {t}" + (f" ({tm})" if tm else "")
            _add_op(v, lbl.strip())
        elif tag in {"StartStir", "Stir"}:
            rpm = a.get("stir_speed", "")
            _add_op(v, f"Step {idx}: Stir" + (f" ({rpm})" if rpm else ""))
        elif tag == "Filter":
            dst = a.get("filtration_vessel") or a.get("to_vessel") or v
            _add_op(dst, f"Step {idx}: Filter")
            if v and dst and v != dst:
                _ensure_vessel(v)
                _ensure_vessel(dst)
                transfers.append((v, dst, f"Step {idx}: Filter"))
        elif tag == "Dry":
            _add_op(v, f"Step {idx}: Dry")
        elif tag == "Evaporate":
            t = a.get("temp", "")
            p = a.get("pressure", "")
            extra = ", ".join(x for x in (t, p) if x)
            _add_op(v, f"Step {idx}: Evaporate" + (f" ({extra})" if extra else ""))
        elif tag == "Transfer":
            src, dst = a.get("from_vessel", ""), a.get("to_vessel", "")
            if src and dst and src != dst:
                _ensure_vessel(src)
                _ensure_vessel(dst)
                transfers.append((src, dst, f"Step {idx}: Transfer"))
        elif tag == "Separate":
            src = a.get("from_vessel", "")
            sep = a.get("separation_vessel", "")
            dst = a.get("to_vessel", "")
            waste = a.get("waste_phase_to_vessel", "")
            solv = a.get("solvent", "")
            if solv:
                reagent_steps.setdefault(solv, []).append(idx)
                reagent_info[solv] = f"Step {idx}: {a.get('purpose', 'Separate')}"
                if sep:
                    reagent_target.setdefault(solv, sep)
            _add_op(sep or dst, f"Step {idx}: Separate ({solv})" if solv else f"Step {idx}: Separate")
            if src and sep and src != sep:
                transfers.append((src, sep, f"Step {idx}: Separate"))
            if sep and dst and sep != dst:
                transfers.append((sep, dst, f"Step {idx}: {'Wash' if a.get('purpose') == 'wash' else 'Extract'}"))
            if sep and waste and sep != waste:
                transfers.append((sep, waste, f"Step {idx}: Waste"))

    if not vessel_order:
        vessel_order = ["reactor"]
        vessel_types["reactor"] = "reactor"

    # 3. Compute exact non-overlapping dimensions dynamically
    clusters: list[dict] = [
        {
            "pump": "pump_1",
            "valve": "valve_1 (Reactants)",
            "reagents": rxn_reagents,
            "r_fill": "#1e3a8a",
            "r_border": "#60a5fa",
            "r_sub": "#bfdbfe",
            "line_col": "#3b82f6",
            "out_col": "#f87171",
            "out_lbl_col": "#fca5a5",
            "out_tag": "Charge",
        }
    ]
    if workup_reagents:
        clusters.append(
            {
                "pump": "pump_2",
                "valve": "valve_2 (Quench / Workup)",
                "reagents": workup_reagents,
                "r_fill": "#164e63",
                "r_border": "#22d3ee",
                "r_sub": "#a5f3fc",
                "line_col": "#06b6d4",
                "out_col": "#22d3ee",
                "out_lbl_col": "#67e8f9",
                "out_tag": "Quench / Workup",
            }
        )

    reagent_gap_x = 28
    reagent_h = 62
    pump_w, pump_h = 120, 46
    valve_h = 52

    # Measure each cluster's required width cleanly (reagents placed in a clean single row above the valve)
    for cl in clusters:
        r_widths = []
        for rname in cl["reagents"]:
            w_name = _text_w(scratch, rname, f_bold)
            w_info = _text_w(scratch, reagent_info.get(rname, ""), f_reg)
            r_widths.append(max(168, max(w_name, w_info) + 32))
        cl["r_widths"] = r_widths
        v_w = max(220, _text_w(scratch, cl["valve"], f_bold) + 44)
        cl["valve_w"] = v_w
        if r_widths:
            row_w = sum(r_widths) + reagent_gap_x * (len(r_widths) - 1)
        else:
            row_w = v_w
        cl["width"] = max(v_w + 40, row_w)

    # Measure each vessel box dynamically (zero text clipping)
    vessel_gap_x = 180
    v_dims: dict[str, tuple[int, int]] = {}
    for vid in vessel_order:
        ops = vessel_ops.get(vid, []) or [vessel_types.get(vid, "vessel")]
        w_title = _text_w(scratch, vid, f_bold)
        w_ops = max((_text_w(scratch, op, f_reg) for op in ops), default=120)
        bw = max(260, max(w_title, w_ops) + 40)
        bh = max(100, 48 + len(ops) * 22 + 12)
        v_dims[vid] = (bw, bh)

    outer_margin = 70
    cluster_gap_x = 110
    top_total_w = sum(cl["width"] for cl in clusters) + cluster_gap_x * max(len(clusters) - 1, 0)
    bot_total_w = sum(v_dims[vid][0] for vid in vessel_order) + vessel_gap_x * max(len(vessel_order) - 1, 0)
    width = max(1400, top_total_w + 2 * outer_margin, bot_total_w + 2 * outer_margin)

    # Deduplicate transfer edges and count non-adjacent lanes below vessels
    v_index = {vid: i for i, vid in enumerate(vessel_order)}
    dedup_transfers: list[tuple[str, str, str]] = []
    seen_edges: set[tuple[str, str]] = set()
    for src, dst, label in transfers:
        if (src, dst) in seen_edges or src not in v_index or dst not in v_index:
            continue
        seen_edges.add((src, dst))
        dedup_transfers.append((src, dst, label))

    non_adj_transfers = [e for e in dedup_transfers if abs(v_index[e[1]] - v_index[e[0]]) > 1]
    adj_transfers = [e for e in dedup_transfers if abs(v_index[e[1]] - v_index[e[0]]) == 1]

    # Vertical geometry (structured horizontal bands, zero overlap)
    header_h = 62
    pump_y = 98
    reagent_y = 178
    valve_y = 294
    route_top_y = valve_y + valve_h + 36
    route_corridor_h = 56 + (48 if len(clusters) > 1 else 0)
    vessel_y = route_top_y + route_corridor_h + 26
    max_vessel_h = max(h for _, h in v_dims.values())
    under_lanes_h = len(non_adj_transfers) * 54 + (24 if non_adj_transfers else 0)
    height = vessel_y + max_vessel_h + under_lanes_h + 64

    img = Image.new("RGB", (width, height), "#0f172a")
    draw = ImageDraw.Draw(img)

    # Subtle structured section bands
    draw.rectangle([0, 0, width, header_h], fill="#1e293b")
    draw.text(
        (32, 18),
        f"XDL Hardware & Process Graph: {xdl_path.stem} ({len(steps)} steps)",
        fill="#38bdf8",
        font=f_title,
    )
    draw.rounded_rectangle(
        [24, header_h + 14, width - 24, valve_y + valve_h + 18],
        radius=12,
        fill="#111c33",
        outline="#1e293b",
        width=2,
    )
    draw.text((40, header_h + 22), "REAGENT DELIVERY (PUMPS & VALVES)", fill="#64748b", font=f_sec)

    draw.rounded_rectangle(
        [24, vessel_y - 20, width - 24, vessel_y + max_vessel_h + under_lanes_h + 38],
        radius=12,
        fill="#111c33",
        outline="#1e293b",
        width=2,
    )
    draw.text((40, vessel_y + max_vessel_h + under_lanes_h + 14), "PROCESS VESSELS & OPERATIONS", fill="#64748b", font=f_sec)

    # 4. Position & draw pump/reagent/valve clusters (centered cleanly across width)
    cur_x = (width - top_total_w) // 2
    for cl in clusters:
        cx = cur_x + cl["width"] // 2
        cl["cx"] = cx

        # Pump box
        p_tw = _text_w(draw, cl["pump"], f_bold)
        draw.rounded_rectangle(
            [cx - pump_w // 2, pump_y, cx + pump_w // 2, pump_y + pump_h],
            radius=8,
            fill="#713f12",
            outline="#eab308",
            width=2,
        )
        draw.text((cx - p_tw // 2, pump_y + 14), cl["pump"], fill="#fef08a", font=f_bold)

        # Pump -> Valve stem (routed neatly behind/between reagents)
        draw.line([(cx, pump_y + pump_h), (cx, valve_y)], fill="#475569", width=3)

        # Reagent row cleanly spaced across cluster width
        r_widths = cl["r_widths"]
        if r_widths:
            row_w = sum(r_widths) + reagent_gap_x * (len(r_widths) - 1)
            rx_cursor = cx - row_w // 2
            for rname, rw in zip(cl["reagents"], r_widths):
                rcx = rx_cursor + rw // 2
                # Clean orthogonal elbow from reagent bottom -> valve top
                mid_y = reagent_y + reagent_h + 22
                draw.line([(rcx, reagent_y + reagent_h), (rcx, mid_y), (cx, mid_y), (cx, valve_y)], fill=cl["line_col"], width=2)
                draw.rounded_rectangle(
                    [rx_cursor, reagent_y, rx_cursor + rw, reagent_y + reagent_h],
                    radius=8,
                    fill=cl["r_fill"],
                    outline=cl["r_border"],
                    width=2,
                )
                draw.text((rx_cursor + 14, reagent_y + 10), rname, fill="#f8fafc", font=f_bold)
                draw.text((rx_cursor + 14, reagent_y + 34), reagent_info.get(rname, ""), fill=cl["r_sub"], font=f_reg)
                rx_cursor += rw + reagent_gap_x

        # Valve box
        vw = cl["valve_w"]
        v_tw = _text_w(draw, cl["valve"], f_bold)
        draw.rounded_rectangle(
            [cx - vw // 2, valve_y, cx + vw // 2, valve_y + valve_h],
            radius=10,
            fill="#312e81",
            outline="#818cf8",
            width=2,
        )
        draw.text((cx - v_tw // 2, valve_y + 17), cl["valve"], fill="#f8fafc", font=f_bold)

        cur_x += cl["width"] + cluster_gap_x

    # 5. Position vessels cleanly along bottom band
    vessel_pos: dict[str, tuple[int, int, int]] = {}  # vid -> (cx, bw, bh)
    vx_cursor = (width - bot_total_w) // 2
    for vid in vessel_order:
        bw, bh = v_dims[vid]
        vessel_pos[vid] = (vx_cursor + bw // 2, bw, bh)
        vx_cursor += bw + vessel_gap_x

    reactor_id = vessel_order[0]

    # 6. Draw Valve -> Vessel routing in dedicated non-overlapping horizontal lanes
    for ci, cl in enumerate(clusters):
        vx = cl["cx"]
        step_nums: list[int] = []
        for rname in cl["reagents"]:
            step_nums.extend(reagent_steps.get(rname, []))
        target_vid = reactor_id
        if cl["reagents"]:
            target_vid = reagent_target.get(cl["reagents"][0], reactor_id)
        if target_vid not in vessel_pos:
            target_vid = reactor_id
        tx, tbw, _ = vessel_pos[target_vid]
        # Offset entry port on target vessel if both valves target the same vessel
        port_x = tx - (36 if (len(clusters) > 1 and ci == 0 and target_vid == reactor_id) else 0)
        if ci == 1 and target_vid == reactor_id:
            port_x = tx + 36
        lane_y = route_top_y + ci * 46

        draw.line([(vx, valve_y + valve_h), (vx, lane_y), (port_x, lane_y), (port_x, vessel_y)], fill=cl["out_col"], width=3)
        draw.polygon([(port_x - 6, vessel_y - 10), (port_x + 6, vessel_y - 10), (port_x, vessel_y)], fill=cl["out_col"])

        lbl = f"{_fmt_steps(sorted(set(step_nums)))}: {cl['out_tag']}" if step_nums else cl["out_tag"]
        lx = (vx + port_x) // 2 if abs(vx - port_x) > 140 else vx
        _draw_pill_label(draw, lx, lane_y, lbl, f_reg, cl["out_lbl_col"], bg="#0f172a", border=cl["out_col"])

    # 7. Draw Vessels with ALL operations (no truncation)
    for vid in vessel_order:
        cx, bw, bh = vessel_pos[vid]
        fill, border = _vessel_style(vid, vessel_types.get(vid, ""))
        ops = vessel_ops.get(vid, []) or [vessel_types.get(vid, "vessel")]
        x0, x1 = cx - bw // 2, cx + bw // 2
        draw.rounded_rectangle([x0, vessel_y, x1, vessel_y + bh], radius=10, fill=fill, outline=border, width=3)
        draw.text((x0 + 18, vessel_y + 12), vid, fill="#f8fafc", font=f_bold)
        draw.line([(x0 + 14, vessel_y + 38), (x1 - 14, vessel_y + 38)], fill=border, width=1)
        for oi, op_text in enumerate(ops):
            draw.text((x0 + 18, vessel_y + 46 + oi * 22), op_text, fill="#e2e8f0", font=f_reg)

    # 8. Draw adjacent vessel->vessel transfers cleanly in the wide gap between boxes
    for src, dst, label in adj_transfers:
        scx, sbw, _ = vessel_pos[src]
        dcx, dbw, _ = vessel_pos[dst]
        y = vessel_y + 54
        if dcx > scx:
            x_a, x_b = scx + sbw // 2, dcx - dbw // 2
            draw.line([(x_a, y), (x_b, y)], fill="#38bdf8", width=3)
            draw.polygon([(x_b - 10, y - 6), (x_b, y), (x_b - 10, y + 6)], fill="#38bdf8")
        else:
            x_a, x_b = scx - sbw // 2, dcx + dbw // 2
            draw.line([(x_a, y), (x_b, y)], fill="#38bdf8", width=3)
            draw.polygon([(x_b + 10, y - 6), (x_b, y), (x_b + 10, y + 6)], fill="#38bdf8")
        _draw_pill_label(draw, (x_a + x_b) // 2, y - 24, label, f_bold, "#38bdf8", bg="#0f172a")

    # 9. Draw non-adjacent vessel->vessel transfers cleanly UNDERNEATH the vessel row (never crossing a box)
    for li, (src, dst, label) in enumerate(non_adj_transfers):
        scx, _, sbh = vessel_pos[src]
        dcx, _, dbh = vessel_pos[dst]
        lane_y = vessel_y + max_vessel_h + 34 + li * 50
        s_bot = vessel_y + sbh
        d_bot = vessel_y + dbh
        draw.line([(scx, s_bot), (scx, lane_y), (dcx, lane_y), (dcx, d_bot)], fill="#94a3b8", width=3)
        draw.polygon([(dcx - 6, d_bot + 10), (dcx + 6, d_bot + 10), (dcx, d_bot)], fill="#94a3b8")
        _draw_pill_label(draw, (scx + dcx) // 2, lane_y, label, f_reg, "#cbd5e1", bg="#0f172a", border="#64748b")

    target = out_path or xdl_path.with_suffix(".png")
    img.save(target)
    return target


if __name__ == "__main__":
    if len(sys.argv) < 2:
        raise SystemExit("Usage: render_xdl_png.py <file.xdl> [output.png]")
    out = render_xdl_png(Path(sys.argv[1]), Path(sys.argv[2]) if len(sys.argv) > 2 else None)
    print(f"MEDIA:{out.resolve()}")
