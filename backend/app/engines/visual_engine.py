import hashlib
import math
import random
from pathlib import Path
from typing import Any, Dict, List, Tuple

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

from app.config import settings


# Consistent industrial color palette (RGB for Pillow, Hex for SVG)
BG_DARK = (15, 18, 24)
PANEL_DARK = (24, 29, 38)
BORDER_STEEL = (62, 74, 92)
TEXT_LIGHT = (226, 232, 240)
TEXT_MUTED = (148, 163, 184)
AMBER = (245, 158, 11)
GREEN = (52, 211, 153)
RED = (239, 68, 68)
METAL_LIGHT = (170, 182, 198)
METAL_MID = (112, 126, 146)
METAL_DARK = (68, 78, 94)


def _get_font(size: int = 16, bold: bool = False) -> ImageFont.ImageFont:
    candidates = (
        [
            "C:/Windows/Fonts/consolab.ttf",
            "C:/Windows/Fonts/arialbd.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf",
            "/usr/share/fonts/truetype/liberation/LiberationMono-Bold.ttf",
        ]
        if bold
        else [
            "C:/Windows/Fonts/consola.ttf",
            "C:/Windows/Fonts/arial.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf",
            "/usr/share/fonts/truetype/liberation/LiberationMono-Regular.ttf",
        ]
    )
    for path in candidates:
        if Path(path).exists():
            try:
                return ImageFont.truetype(path, size=size)
            except OSError:
                pass
    try:
        return ImageFont.load_default(size=size)
    except TypeError:
        return ImageFont.load_default()


def generate_scenario_visuals(
    scenario_id: str,
    seed: int,
    domain: str,
    machine_type: str,
    machine_config: Dict[str, Any],
    operating_conditions: Dict[str, Any],
    instrument_readings: Dict[str, Any],
    component_metrics: Dict[str, Any],
    fault_type: str,
    is_healthy: bool,
) -> List[Dict[str, Any]]:
    """
    Generate deterministic, scenario-grounded visual evidence files (PNG + SVG).
    Returns metadata descriptors for each visual file created.
    """
    out_dir = settings.generated_dir / scenario_id
    out_dir.mkdir(parents=True, exist_ok=True)
    rng = random.Random(seed + 9973)

    evidences: List[Dict[str, Any]] = []

    if domain == "component_deterioration":
        if fault_type == "worn_gear":
            evidences.append(
                _render_gear_comparison_png(
                    out_dir, scenario_id, machine_type, machine_config, component_metrics, rng
                )
            )
            evidences.append(
                _render_gear_inspection_png(
                    out_dir, scenario_id, machine_type, machine_config, component_metrics, rng
                )
            )
            evidences.append(
                _render_warning_panel_svg(
                    out_dir, scenario_id, machine_type, operating_conditions, instrument_readings
                )
            )
        elif fault_type == "damaged_bearing":
            evidences.append(
                _render_bearing_inspection_png(
                    out_dir, scenario_id, machine_type, machine_config, component_metrics, rng
                )
            )
            evidences.append(
                _render_temperature_gauge_svg(
                    out_dir, scenario_id, machine_type, instrument_readings
                )
            )
            evidences.append(
                _render_warning_panel_svg(
                    out_dir, scenario_id, machine_type, operating_conditions, instrument_readings
                )
            )
        elif fault_type == "surface_crack":
            evidences.append(
                _render_surface_crack_png(
                    out_dir, scenario_id, machine_type, component_metrics, rng
                )
            )
            evidences.append(
                _render_machine_schematic_svg(
                    out_dir, scenario_id, machine_type, machine_config, operating_conditions, instrument_readings, component_metrics
                )
            )
        elif fault_type == "shaft_misalignment":
            evidences.append(
                _render_machine_schematic_svg(
                    out_dir, scenario_id, machine_type, machine_config, operating_conditions, instrument_readings, component_metrics
                )
            )
            evidences.append(
                _render_evidence_comparison_png(
                    out_dir, scenario_id, machine_type, machine_config, instrument_readings, component_metrics
                )
            )
            evidences.append(
                _render_warning_panel_svg(
                    out_dir, scenario_id, machine_type, operating_conditions, instrument_readings
                )
            )
        else:
            # Healthy component deterioration baseline
            evidences.append(
                _render_gear_comparison_png(
                    out_dir, scenario_id, machine_type, machine_config, component_metrics, rng
                )
            )
            evidences.append(
                _render_bearing_inspection_png(
                    out_dir, scenario_id, machine_type, machine_config, component_metrics, rng
                )
            )
            evidences.append(
                _render_surface_crack_png(
                    out_dir, scenario_id, machine_type, component_metrics, rng
                )
            )

    elif domain == "instrument_interpretation":
        evidences.append(
            _render_pressure_gauge_svg(
                out_dir, scenario_id, machine_type, instrument_readings
            )
        )
        evidences.append(
            _render_temperature_gauge_svg(
                out_dir, scenario_id, machine_type, instrument_readings
            )
        )
        evidences.append(
            _render_warning_panel_svg(
                out_dir, scenario_id, machine_type, operating_conditions, instrument_readings
            )
        )

    else:
        # Maintenance reasoning: multi-evidence cross-modal set
        evidences.append(
            _render_machine_schematic_svg(
                out_dir, scenario_id, machine_type, machine_config, operating_conditions, instrument_readings, component_metrics
            )
        )
        if fault_type == "gearbox_wear_overheat":
            evidences.append(
                _render_gear_inspection_png(
                    out_dir, scenario_id, machine_type, machine_config, component_metrics, rng
                )
            )
            evidences.append(
                _render_temperature_gauge_svg(
                    out_dir, scenario_id, machine_type, instrument_readings
                )
            )
        elif fault_type == "bearing_seizure_risk":
            evidences.append(
                _render_bearing_inspection_png(
                    out_dir, scenario_id, machine_type, machine_config, component_metrics, rng
                )
            )
            evidences.append(
                _render_temperature_gauge_svg(
                    out_dir, scenario_id, machine_type, instrument_readings
                )
            )
        elif fault_type == "pressure_seal_failure":
            evidences.append(
                _render_pressure_gauge_svg(
                    out_dir, scenario_id, machine_type, instrument_readings
                )
            )
            evidences.append(
                _render_surface_crack_png(
                    out_dir, scenario_id, machine_type, component_metrics, rng
                )
            )
        else:
            evidences.append(
                _render_evidence_comparison_png(
                    out_dir, scenario_id, machine_type, machine_config, instrument_readings, component_metrics
                )
            )
            evidences.append(
                _render_bearing_inspection_png(
                    out_dir, scenario_id, machine_type, machine_config, component_metrics, rng
                )
            )
        evidences.append(
            _render_warning_panel_svg(
                out_dir, scenario_id, machine_type, operating_conditions, instrument_readings
            )
        )

    return evidences


def _draw_header_footer(
    draw: ImageDraw.ImageDraw,
    width: int,
    height: int,
    title: str,
    scenario_id: str,
    machine_type: str,
) -> None:
    font_title = _get_font(18, bold=True)
    font_sub = _get_font(13, bold=False)
    draw.rectangle([(0, 0), (width - 1, height - 1)], outline=BORDER_STEEL, width=2)
    draw.rectangle([(0, 0), (width, 46)], fill=PANEL_DARK)
    draw.line([(0, 46), (width, 46)], fill=BORDER_STEEL, width=1)
    draw.text((16, 13), title, fill=AMBER, font=font_title)
    right_label = f"{scenario_id} | {machine_type}"
    draw.text((width - max(220, len(right_label) * 8 + 20), 15), right_label, fill=TEXT_MUTED, font=font_sub)

    draw.rectangle([(0, height - 30), (width, height)], fill=PANEL_DARK)
    draw.line([(0, height - 30), (width, height - 30)], fill=BORDER_STEEL, width=1)
    draw.text((16, height - 22), "THE LAST OPERATOR // SYNTHETIC BENCHMARK VISUAL EVIDENCE", fill=TEXT_MUTED, font=font_sub)


def _draw_gear_shape(
    img: np.ndarray,
    center: Tuple[int, int],
    outer_r: int,
    inner_r: int,
    bore_r: int,
    num_teeth: int,
    wear_pct: float,
    chipped_indices: List[int],
    rng: random.Random,
    angle_offset: float = 0.0,
) -> None:
    cx, cy = center
    pts: List[Tuple[int, int]] = []
    tooth_step = 2 * math.pi / num_teeth
    wear_factor = min(0.85, wear_pct / 100.0)

    for i in range(num_teeth):
        a0 = i * tooth_step + angle_offset
        a1 = a0 + tooth_step * 0.22
        a2 = a0 + tooth_step * 0.30
        a3 = a0 + tooth_step * 0.68
        a4 = a0 + tooth_step * 0.76

        # Chipped tooth has truncated tip; worn tooth has eroded profile
        if i in chipped_indices:
            tip_r = inner_r + int((outer_r - inner_r) * 0.22)
        else:
            jitter = rng.uniform(-1.5, 1.5) if wear_pct > 10 else 0.0
            tip_r = int(outer_r - (outer_r - inner_r) * wear_factor * 0.45 + jitter)

        pts.append((int(cx + inner_r * math.cos(a0)), int(cy + inner_r * math.sin(a0))))
        pts.append((int(cx + inner_r * math.cos(a1)), int(cy + inner_r * math.sin(a1))))
        pts.append((int(cx + tip_r * math.cos(a2)), int(cy + tip_r * math.sin(a2))))
        pts.append((int(cx + tip_r * math.cos(a3)), int(cy + tip_r * math.sin(a3))))
        pts.append((int(cx + inner_r * math.cos(a4)), int(cy + inner_r * math.sin(a4))))

    poly = np.array(pts, dtype=np.int32)
    cv2.fillPoly(img, [poly], METAL_MID[::-1])
    cv2.polylines(img, [poly], True, METAL_LIGHT[::-1], 2, cv2.LINE_AA)

    # Web & hub
    cv2.circle(img, (cx, cy), int(inner_r * 0.72), METAL_DARK[::-1], -1, cv2.LINE_AA)
    cv2.circle(img, (cx, cy), int(inner_r * 0.72), METAL_LIGHT[::-1], 2, cv2.LINE_AA)
    cv2.circle(img, (cx, cy), bore_r + 16, METAL_MID[::-1], -1, cv2.LINE_AA)
    cv2.circle(img, (cx, cy), bore_r, BG_DARK[::-1], -1, cv2.LINE_AA)
    cv2.circle(img, (cx, cy), bore_r, METAL_LIGHT[::-1], 2, cv2.LINE_AA)

    # Draw keyway
    kw_w = max(8, bore_r // 3)
    cv2.rectangle(
        img,
        (cx - kw_w // 2, cy - bore_r - 8),
        (cx + kw_w // 2, cy - bore_r + 4),
        BG_DARK[::-1],
        -1,
    )

    # Pitting / wear marks on tooth flanks
    if wear_pct >= 12.0:
        num_pits = int(wear_pct * 1.4)
        for _ in range(num_pits):
            ang = rng.uniform(0, 2 * math.pi)
            rad = rng.uniform(inner_r - 6, outer_r - 4)
            px = int(cx + rad * math.cos(ang))
            py = int(cy + rad * math.sin(ang))
            cv2.circle(img, (px, py), rng.randint(1, 3), (40, 46, 56), -1)

    # Highlight chipped teeth with amber/red callout circles
    for idx in chipped_indices:
        ang = (idx + 0.48) * tooth_step + angle_offset
        hx = int(cx + (outer_r - 4) * math.cos(ang))
        hy = int(cy + (outer_r - 4) * math.sin(ang))
        cv2.circle(img, (hx, hy), 18, RED[::-1], 2, cv2.LINE_AA)


def _render_gear_inspection_png(
    out_dir: Path,
    scenario_id: str,
    machine_type: str,
    machine_config: Dict[str, Any],
    component_metrics: Dict[str, Any],
    rng: random.Random,
) -> Dict[str, Any]:
    w, h = 800, 520
    canvas = np.full((h, w, 3), BG_DARK[::-1], dtype=np.uint8)
    teeth = machine_config.get("gear_teeth", 22)
    wear = component_metrics["tooth_wear_pct"]
    chipped_count = component_metrics["chipped_teeth_count"]
    chipped_indices = rng.sample(range(teeth), min(chipped_count, teeth)) if chipped_count > 0 else []
    angle_offset = rng.uniform(-0.35, 0.35)

    _draw_gear_shape(canvas, (265, 275), 165, 134, 42, teeth, wear, chipped_indices, rng, angle_offset=angle_offset)

    pil_img = Image.fromarray(cv2.cvtColor(canvas, cv2.COLOR_BGR2RGB))
    draw = ImageDraw.Draw(pil_img)
    _draw_header_footer(draw, w, h, "GEAR ASSEMBLY OPTICAL INSPECTION", scenario_id, machine_type)

    # Right telemetry inspection card
    draw.rectangle([(485, 76), (770, 460)], fill=PANEL_DARK, outline=BORDER_STEEL, width=1)
    f_hdr = _get_font(15, bold=True)
    f_txt = _get_font(14, bold=False)

    draw.text((505, 96), "INSPECTION TELEMETRY", fill=AMBER, font=f_hdr)
    status_color = RED if (wear >= 12.0 or chipped_count > 0) else GREEN
    status_txt = "FAULT DETECTED" if (wear >= 12.0 or chipped_count > 0) else "NOMINAL"
    draw.text((505, 132), f"STATUS: {status_txt}", fill=status_color, font=f_hdr)
    draw.text((505, 174), f"Gear Teeth Count : {teeth}", fill=TEXT_LIGHT, font=f_txt)
    draw.text((505, 206), f"Tooth Wear Index : {wear:.1f} %", fill=status_color if wear >= 12 else TEXT_LIGHT, font=f_txt)
    draw.text((505, 238), f"Chipped Teeth    : {chipped_count}", fill=RED if chipped_count > 0 else TEXT_LIGHT, font=f_txt)
    draw.text((505, 270), f"Wear Threshold   : 12.0 %", fill=TEXT_MUTED, font=f_txt)
    draw.text((505, 316), "DEFECT CALLOUTS:", fill=AMBER, font=f_txt)
    if chipped_count > 0:
        draw.text((505, 344), f"- {chipped_count} fractured tooth tip(s)", fill=RED, font=f_txt)
    if wear >= 12.0:
        draw.text((505, 372), f"- Flank pitting & profile loss", fill=AMBER, font=f_txt)
    if chipped_count == 0 and wear < 12.0:
        draw.text((505, 344), "- Uniform involute tooth profile", fill=GREEN, font=f_txt)
        draw.text((505, 372), "- Zero fracture zones observed", fill=GREEN, font=f_txt)

    ev_id = f"{scenario_id}-EV-GEAR"
    file_path = out_dir / "gear_inspection.png"
    pil_img.save(file_path, format="PNG")
    return {
        "id": ev_id,
        "scenario_id": scenario_id,
        "evidence_type": "gear_inspection",
        "title": "Gear Assembly Optical Inspection",
        "file_path": str(file_path),
        "relative_url": f"/generated/{scenario_id}/gear_inspection.png",
        "file_format": "png",
        "width": w,
        "height": h,
        "metadata_snapshot": {"tooth_wear_pct": wear, "chipped_teeth_count": chipped_count},
    }


def _render_gear_comparison_png(
    out_dir: Path,
    scenario_id: str,
    machine_type: str,
    machine_config: Dict[str, Any],
    component_metrics: Dict[str, Any],
    rng: random.Random,
) -> Dict[str, Any]:
    w, h = 880, 500
    canvas = np.full((h, w, 3), BG_DARK[::-1], dtype=np.uint8)
    teeth = machine_config.get("gear_teeth", 22)
    wear = component_metrics["tooth_wear_pct"]
    chipped_count = component_metrics["chipped_teeth_count"]
    chipped_indices = rng.sample(range(teeth), min(chipped_count, teeth)) if chipped_count > 0 else []
    angle_offset = rng.uniform(-0.35, 0.35)

    # Left: healthy reference
    _draw_gear_shape(canvas, (225, 255), 140, 114, 34, teeth, 2.0, [], random.Random(101))
    # Right: inspected specimen
    _draw_gear_shape(canvas, (655, 255), 140, 114, 34, teeth, wear, chipped_indices, rng, angle_offset=angle_offset)

    pil_img = Image.fromarray(cv2.cvtColor(canvas, cv2.COLOR_BGR2RGB))
    draw = ImageDraw.Draw(pil_img)
    _draw_header_footer(draw, w, h, "HEALTHY REFERENCE vs INSPECTED GEAR COMPARISON", scenario_id, machine_type)
    draw.line([(440, 62), (440, h - 42)], fill=BORDER_STEEL, width=1)

    f_hdr = _get_font(15, bold=True)
    f_txt = _get_font(13, bold=False)

    draw.text((115, 68), "BASELINE REFERENCE (2.0% WEAR)", fill=GREEN, font=f_hdr)
    status_color = RED if (wear >= 12.0 or chipped_count > 0) else GREEN
    draw.text((535, 68), f"INSPECTED UNIT ({wear:.1f}% WEAR)", fill=status_color, font=f_hdr)

    draw.text((70, 428), "Nominal involute geometry | 0 chipped teeth", fill=TEXT_MUTED, font=f_txt)
    draw.text(
        (490, 428),
        f"Wear: {wear:.1f}% | Chipped teeth: {chipped_count} | Delta: +{max(0.0, wear - 2.0):.1f}%",
        fill=status_color,
        font=f_txt,
    )

    ev_id = f"{scenario_id}-EV-GEARCMP"
    file_path = out_dir / "gear_comparison.png"
    pil_img.save(file_path, format="PNG")
    return {
        "id": ev_id,
        "scenario_id": scenario_id,
        "evidence_type": "gear_comparison",
        "title": "Healthy vs Inspected Gear Comparison",
        "file_path": str(file_path),
        "relative_url": f"/generated/{scenario_id}/gear_comparison.png",
        "file_format": "png",
        "width": w,
        "height": h,
        "metadata_snapshot": {"tooth_wear_pct": wear, "chipped_teeth_count": chipped_count},
    }


def _render_bearing_inspection_png(
    out_dir: Path,
    scenario_id: str,
    machine_type: str,
    machine_config: Dict[str, Any],
    component_metrics: Dict[str, Any],
    rng: random.Random,
) -> Dict[str, Any]:
    w, h = 800, 520
    canvas = np.full((h, w, 3), BG_DARK[::-1], dtype=np.uint8)
    cx, cy = 265, 275

    spalls = component_metrics["bearing_spall_count"]
    clearance = component_metrics["bearing_clearance_mm"]
    is_fault = spalls >= 1 or clearance >= 0.10

    # Outer race
    cv2.circle(canvas, (cx, cy), 165, METAL_MID[::-1], -1, cv2.LINE_AA)
    cv2.circle(canvas, (cx, cy), 165, METAL_LIGHT[::-1], 2, cv2.LINE_AA)
    cv2.circle(canvas, (cx, cy), 132, BG_DARK[::-1], -1, cv2.LINE_AA)
    cv2.circle(canvas, (cx, cy), 132, METAL_LIGHT[::-1], 2, cv2.LINE_AA)

    # Inner race & shaft bore
    cv2.circle(canvas, (cx, cy), 80, METAL_MID[::-1], -1, cv2.LINE_AA)
    cv2.circle(canvas, (cx, cy), 80, METAL_LIGHT[::-1], 2, cv2.LINE_AA)
    cv2.circle(canvas, (cx, cy), 44, BG_DARK[::-1], -1, cv2.LINE_AA)
    cv2.circle(canvas, (cx, cy), 44, METAL_LIGHT[::-1], 2, cv2.LINE_AA)

    # Rolling elements (10 balls)
    num_balls = 10
    ball_orbit = 106
    ball_r = 21 if not is_fault else max(16, int(21 - min(4, clearance * 9)))
    spall_angles: List[float] = []
    for i in range(spalls):
        spall_angles.append(rng.uniform(0, 2 * math.pi))

    for i in range(num_balls):
        ang = i * (2 * math.pi / num_balls)
        bx = int(cx + ball_orbit * math.cos(ang))
        by = int(cy + ball_orbit * math.sin(ang))
        cv2.circle(canvas, (bx, by), ball_r, METAL_LIGHT[::-1], -1, cv2.LINE_AA)
        cv2.circle(canvas, (bx - 5, by - 5), max(3, ball_r // 3), (220, 230, 242), -1, cv2.LINE_AA)

    # Render raceway spalls on outer/inner raceway
    for idx, ang in enumerate(spall_angles):
        race_r = 132 if idx % 2 == 0 else 80
        sx = int(cx + race_r * math.cos(ang))
        sy = int(cy + race_r * math.sin(ang))
        cv2.circle(canvas, (sx, sy), rng.randint(6, 10), (35, 38, 46), -1, cv2.LINE_AA)
        cv2.circle(canvas, (sx, sy), 14, RED[::-1], 2, cv2.LINE_AA)

    pil_img = Image.fromarray(cv2.cvtColor(canvas, cv2.COLOR_BGR2RGB))
    draw = ImageDraw.Draw(pil_img)
    _draw_header_footer(draw, w, h, "BEARING RACEWAY & ROLLING ELEMENT INSPECTION", scenario_id, machine_type)

    draw.rectangle([(480, 76), (772, 460)], fill=PANEL_DARK, outline=BORDER_STEEL, width=1)
    f_hdr = _get_font(15, bold=True)
    f_txt = _get_font(13, bold=False)
    status_color = RED if is_fault else GREEN

    draw.text((500, 96), "BEARING DIAGNOSTICS", fill=AMBER, font=f_hdr)
    draw.text((500, 128), f"TYPE: {machine_config.get('bearing_type', 'Industrial')[:24]}", fill=TEXT_MUTED, font=f_txt)
    draw.text((500, 162), f"STATUS: {'SPALLING / EXCESS CLEARANCE' if is_fault else 'NOMINAL'}", fill=status_color, font=f_hdr)
    draw.text((500, 204), f"Raceway Spalls   : {spalls}", fill=RED if spalls > 0 else TEXT_LIGHT, font=f_txt)
    draw.text((500, 236), f"Radial Clearance : {clearance:.3f} mm", fill=RED if clearance >= 0.10 else TEXT_LIGHT, font=f_txt)
    draw.text((500, 268), "Max Nominal Clear: 0.099 mm", fill=TEXT_MUTED, font=f_txt)
    draw.text((500, 316), "VISUAL INDICATORS:", fill=AMBER, font=f_txt)
    if spalls > 0:
        draw.text((500, 344), f"- {spalls} spall crater(s) circled in red", fill=RED, font=f_txt)
    if clearance >= 0.10:
        draw.text((500, 372), f"- Radial play gap exceeds spec", fill=AMBER, font=f_txt)
    if not is_fault:
        draw.text((500, 344), "- Smooth inner/outer raceways", fill=GREEN, font=f_txt)
        draw.text((500, 372), "- Clearance within spec (<0.10 mm)", fill=GREEN, font=f_txt)

    ev_id = f"{scenario_id}-EV-BEARING"
    file_path = out_dir / "bearing_inspection.png"
    pil_img.save(file_path, format="PNG")
    return {
        "id": ev_id,
        "scenario_id": scenario_id,
        "evidence_type": "bearing_inspection",
        "title": "Bearing Raceway Inspection",
        "file_path": str(file_path),
        "relative_url": f"/generated/{scenario_id}/bearing_inspection.png",
        "file_format": "png",
        "width": w,
        "height": h,
        "metadata_snapshot": {"bearing_spall_count": spalls, "bearing_clearance_mm": clearance},
    }


def _render_surface_crack_png(
    out_dir: Path,
    scenario_id: str,
    machine_type: str,
    component_metrics: Dict[str, Any],
    rng: random.Random,
) -> Dict[str, Any]:
    w, h = 800, 520
    canvas = np.full((h, w, 3), BG_DARK[::-1], dtype=np.uint8)

    crack_len = component_metrics["crack_length_mm"]
    crack_dep = component_metrics["crack_depth_mm"]
    crack_loc = component_metrics.get("crack_location", "housing_flange")
    has_crack = crack_len >= 6.0

    # Brushed steel specimen plate (deterministic across processes via SHA-256)
    plate_x0, plate_y0, plate_x1, plate_y1 = 60, 88, 455, 445
    stable_seed = int.from_bytes(hashlib.sha256(scenario_id.encode("utf-8")).digest()[:8], "big")
    rng_np = np.random.default_rng(stable_seed)
    noise = rng_np.integers(92, 116, size=(plate_y1 - plate_y0, plate_x1 - plate_x0), dtype=np.uint8)
    # Horizontal brushed grain
    grain = np.repeat(rng_np.integers(-10, 10, size=(plate_y1 - plate_y0, 1), dtype=np.int16), plate_x1 - plate_x0, axis=1)
    plate_gray = np.clip(noise.astype(np.int16) + grain, 70, 138).astype(np.uint8)
    plate_bgr = cv2.cvtColor(plate_gray, cv2.COLOR_GRAY2BGR)
    canvas[plate_y0:plate_y1, plate_x0:plate_x1] = plate_bgr
    cv2.rectangle(canvas, (plate_x0, plate_y0), (plate_x1, plate_y1), METAL_LIGHT[::-1], 2)

    # Mounting bolt holes
    for bx, by in [(95, 125), (420, 125), (95, 410), (420, 410)]:
        cv2.circle(canvas, (bx, by), 14, BG_DARK[::-1], -1, cv2.LINE_AA)
        cv2.circle(canvas, (bx, by), 14, METAL_LIGHT[::-1], 2, cv2.LINE_AA)

    if has_crack:
        # Scale crack pixel length proportionally to crack_length_mm (6..55 mm -> 65..280 px)
        px_len = int(min(290, max(65, crack_len * 5.2)))
        thickness = max(2, min(5, int(crack_dep)))
        x, y = 135, 250
        segments = 14
        step_x = px_len / segments
        pts = [(x, y)]
        for _ in range(segments):
            x = int(x + step_x + rng.uniform(-3, 4))
            y = int(y + rng.uniform(-16, 16))
            pts.append((x, y))

        # Dye-penetrant red halo + dark fissure core
        for i in range(len(pts) - 1):
            cv2.line(canvas, pts[i], pts[i + 1], (48, 48, 225), thickness + 4, cv2.LINE_AA)
            cv2.line(canvas, pts[i], pts[i + 1], (15, 18, 24), thickness, cv2.LINE_AA)

        # Branch crack for moderate/severe cracks
        if crack_len >= 18.0:
            bx, by = pts[len(pts) // 2]
            b_pts = [(bx, by)]
            for _ in range(5):
                bx += int(rng.uniform(10, 18))
                by += int(rng.uniform(8, 22))
                b_pts.append((bx, by))
            for i in range(len(b_pts) - 1):
                cv2.line(canvas, b_pts[i], b_pts[i + 1], (48, 48, 225), 3, cv2.LINE_AA)
                cv2.line(canvas, b_pts[i], b_pts[i + 1], (15, 18, 24), 1, cv2.LINE_AA)

    pil_img = Image.fromarray(cv2.cvtColor(canvas, cv2.COLOR_BGR2RGB))
    draw = ImageDraw.Draw(pil_img)
    _draw_header_footer(draw, w, h, "SURFACE NDT DYE-PENETRANT CRACK INSPECTION", scenario_id, machine_type)

    # Scale bar at bottom of specimen
    draw.line([(90, 425), (190, 425)], fill=AMBER, width=2)
    draw.text((105, 405), "SCALE: 20 mm", fill=AMBER, font=_get_font(12, bold=True))

    draw.rectangle([(485, 88), (770, 445)], fill=PANEL_DARK, outline=BORDER_STEEL, width=1)
    f_hdr = _get_font(15, bold=True)
    f_txt = _get_font(13, bold=False)
    status_color = RED if has_crack else GREEN

    draw.text((505, 108), "NDT SURFACE REPORT", fill=AMBER, font=f_hdr)
    draw.text((505, 144), f"STATUS: {'CRACK INDICATION' if has_crack else 'CLEAR / INTACT'}", fill=status_color, font=f_hdr)
    draw.text((505, 186), f"Zone         : {crack_loc}", fill=TEXT_LIGHT, font=f_txt)
    draw.text((505, 218), f"Crack Length : {crack_len:.1f} mm", fill=status_color if has_crack else TEXT_LIGHT, font=f_txt)
    draw.text((505, 250), f"Crack Depth  : {crack_dep:.2f} mm", fill=status_color if has_crack else TEXT_LIGHT, font=f_txt)
    draw.text((505, 282), "Reject Limit : >= 6.0 mm", fill=TEXT_MUTED, font=f_txt)
    draw.text((505, 330), "INSPECTION NOTES:", fill=AMBER, font=f_txt)
    if has_crack:
        draw.text((505, 358), "- Dye-penetrant bleed detected", fill=RED, font=f_txt)
        draw.text((505, 386), "- Structural integrity compromised", fill=AMBER, font=f_txt)
    else:
        draw.text((505, 358), "- Uniform machined surface", fill=GREEN, font=f_txt)
        draw.text((505, 386), "- No linear surface discontinuities", fill=GREEN, font=f_txt)

    ev_id = f"{scenario_id}-EV-CRACK"
    file_path = out_dir / "surface_crack.png"
    pil_img.save(file_path, format="PNG")
    return {
        "id": ev_id,
        "scenario_id": scenario_id,
        "evidence_type": "surface_crack",
        "title": "Surface NDT Crack Inspection",
        "file_path": str(file_path),
        "relative_url": f"/generated/{scenario_id}/surface_crack.png",
        "file_format": "png",
        "width": w,
        "height": h,
        "metadata_snapshot": {"crack_length_mm": crack_len, "crack_depth_mm": crack_dep, "crack_location": crack_loc},
    }


def _render_evidence_comparison_png(
    out_dir: Path,
    scenario_id: str,
    machine_type: str,
    machine_config: Dict[str, Any],
    instrument_readings: Dict[str, Any],
    component_metrics: Dict[str, Any],
) -> Dict[str, Any]:
    w, h = 880, 520
    pil_img = Image.new("RGB", (w, h), BG_DARK)
    draw = ImageDraw.Draw(pil_img)
    _draw_header_footer(draw, w, h, "MULTI-CHANNEL BASELINE vs OBSERVED COMPARISON", scenario_id, machine_type)

    f_hdr = _get_font(15, bold=True)
    f_txt = _get_font(13, bold=False)

    p = instrument_readings["pressure_bar"]
    p_max = instrument_readings["pressure_normal_max"]
    p_min = instrument_readings["pressure_normal_min"]
    t = instrument_readings["temperature_c"]
    t_max = instrument_readings["temperature_normal_max"]
    v = instrument_readings["vibration_mm_s"]
    v_max = instrument_readings["vibration_normal_max"]
    offset = component_metrics["shaft_offset_mm"]
    angle = component_metrics["shaft_angle_deg"]

    rows = [
        ("PRESSURE (bar)", p, p_min, p_max, p < p_min or p > p_max, f"{p:.2f} bar", f"[{p_min:.1f} - {p_max:.1f}]"),
        ("TEMPERATURE (C)", t, 0.0, t_max, t > t_max, f"{t:.1f} C", f"<= {t_max:.1f} C"),
        ("VIBRATION (mm/s)", v, 0.0, v_max, v > v_max, f"{v:.2f} mm/s", f"<= {v_max:.1f} mm/s"),
        ("SHAFT OFFSET (mm)", offset, 0.0, 0.119, offset >= 0.12, f"{offset:.3f} mm", "< 0.120 mm"),
        ("SHAFT ANGLE (deg)", angle, 0.0, 0.199, angle >= 0.20, f"{angle:.3f} deg", "< 0.200 deg"),
        ("GEAR WEAR (%)", component_metrics["tooth_wear_pct"], 0.0, 11.9, component_metrics["tooth_wear_pct"] >= 12.0, f"{component_metrics['tooth_wear_pct']:.1f}%", "< 12.0%"),
    ]

    draw.text((40, 68), "METRIC CHANNEL", fill=AMBER, font=f_hdr)
    draw.text((255, 68), "OBSERVED vs NOMINAL THRESHOLD BAR", fill=AMBER, font=f_hdr)
    draw.text((645, 68), "MEASURED / SPEC", fill=AMBER, font=f_hdr)

    y = 112
    for label, val, min_v, max_v, abnormal, val_str, spec_str in rows:
        draw.rectangle([(32, y - 8), (848, y + 48)], fill=PANEL_DARK, outline=BORDER_STEEL, width=1)
        draw.text((46, y + 10), label, fill=TEXT_LIGHT, font=f_txt)

        # Bar track
        bx0, bx1, by0, by1 = 255, 610, y + 10, y + 30
        draw.rectangle([(bx0, by0), (bx1, by1)], fill=BG_DARK, outline=BORDER_STEEL, width=1)
        scale_top = max(max_v * 1.6, val * 1.15, 0.01)
        fill_w = int((bx1 - bx0) * min(1.0, max(0.03, val / scale_top)))
        bar_col = RED if abnormal else GREEN
        draw.rectangle([(bx0 + 2, by0 + 2), (bx0 + fill_w - 2, by1 - 2)], fill=bar_col)

        # Threshold marker
        thresh_x = bx0 + int((bx1 - bx0) * min(0.95, max_v / scale_top))
        draw.line([(thresh_x, by0 - 4), (thresh_x, by1 + 4)], fill=AMBER, width=2)
        if min_v > 0:
            min_x = bx0 + int((bx1 - bx0) * (min_v / scale_top))
            draw.line([(min_x, by0 - 4), (min_x, by1 + 4)], fill=AMBER, width=2)

        draw.text((635, y + 4), val_str, fill=bar_col, font=f_hdr)
        draw.text((635, y + 24), f"Spec: {spec_str}", fill=TEXT_MUTED, font=f_txt)
        y += 62

    ev_id = f"{scenario_id}-EV-CMP"
    file_path = out_dir / "evidence_comparison.png"
    pil_img.save(file_path, format="PNG")
    return {
        "id": ev_id,
        "scenario_id": scenario_id,
        "evidence_type": "evidence_comparison",
        "title": "Multi-Channel Baseline vs Observed Comparison",
        "file_path": str(file_path),
        "relative_url": f"/generated/{scenario_id}/evidence_comparison.png",
        "file_format": "png",
        "width": w,
        "height": h,
        "metadata_snapshot": {"pressure_bar": p, "temperature_c": t, "vibration_mm_s": v},
    }


def _polar_to_xy(cx: float, cy: float, r: float, angle_deg: float) -> Tuple[float, float]:
    rad = math.radians(angle_deg)
    return cx + r * math.cos(rad), cy + r * math.sin(rad)


def _arc_path(cx: float, cy: float, r: float, start_deg: float, end_deg: float) -> str:
    x1, y1 = _polar_to_xy(cx, cy, r, start_deg)
    x2, y2 = _polar_to_xy(cx, cy, r, end_deg)
    large_arc = 1 if abs(end_deg - start_deg) > 180 else 0
    return f"M {x1:.2f} {y1:.2f} A {r} {r} 0 {large_arc} 1 {x2:.2f} {y2:.2f}"


def _render_pressure_gauge_svg(
    out_dir: Path,
    scenario_id: str,
    machine_type: str,
    instrument_readings: Dict[str, Any],
) -> Dict[str, Any]:
    w, h = 800, 520
    p = instrument_readings["pressure_bar"]
    p_min = instrument_readings["pressure_normal_min"]
    p_max = instrument_readings["pressure_normal_max"]

    scale_max = max(p_max * 1.5, p * 1.15)
    scale_min = 0.0
    # Gauge sweeps from 135 deg to 405 deg (270 deg span)
    start_ang = 135.0
    span_ang = 270.0

    def val_to_ang(val: float) -> float:
        ratio = max(0.0, min(1.0, (val - scale_min) / (scale_max - scale_min)))
        return start_ang + ratio * span_ang

    ang_min = val_to_ang(p_min)
    ang_max = val_to_ang(p_max)
    ang_val = val_to_ang(p)

    is_abnormal = p < p_min or p > p_max
    status_hex = "#ef4444" if is_abnormal else "#34d399"
    status_label = "ABNORMAL HIGH" if p > p_max else ("ABNORMAL LOW" if p < p_min else "WITHIN NORMAL RANGE")

    cx, cy, r = 270, 275, 155
    nx, ny = _polar_to_xy(cx, cy, r - 28, ang_val)

    ticks_svg = []
    for step in range(11):
        v_tick = scale_min + (scale_max - scale_min) * (step / 10.0)
        ang = val_to_ang(v_tick)
        x1, y1 = _polar_to_xy(cx, cy, r - 14, ang)
        x2, y2 = _polar_to_xy(cx, cy, r + 2, ang)
        tx, ty = _polar_to_xy(cx, cy, r - 34, ang)
        ticks_svg.append(f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" stroke="#94a3b8" stroke-width="2"/>')
        ticks_svg.append(f'<text x="{tx:.1f}" y="{ty + 4:.1f}" fill="#94a3b8" font-family="monospace" font-size="12" text-anchor="middle">{v_tick:.0f}</text>')

    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}">
  <rect width="{w}" height="{h}" fill="#0f1218" stroke="#3e4a5c" stroke-width="2"/>
  <rect x="0" y="0" width="{w}" height="46" fill="#181d26"/>
  <line x1="0" y1="46" x2="{w}" y2="46" stroke="#3e4a5c"/>
  <text x="18" y="29" fill="#f59e0b" font-family="monospace" font-size="17" font-weight="bold">ANALOG &amp; DIGITAL PRESSURE GAUGE</text>
  <text x="{w - 18}" y="29" fill="#94a3b8" font-family="monospace" font-size="13" text-anchor="end">{scenario_id} | {machine_type}</text>

  <circle cx="{cx}" cy="{cy}" r="{r + 18}" fill="#181d26" stroke="#3e4a5c" stroke-width="3"/>
  <path d="{_arc_path(cx, cy, r, start_ang, ang_min)}" fill="none" stroke="#ef4444" stroke-width="14" opacity="0.7"/>
  <path d="{_arc_path(cx, cy, r, ang_min, ang_max)}" fill="none" stroke="#34d399" stroke-width="14" opacity="0.85"/>
  <path d="{_arc_path(cx, cy, r, ang_max, start_ang + span_ang)}" fill="none" stroke="#ef4444" stroke-width="14" opacity="0.7"/>
  {''.join(ticks_svg)}
  <line x1="{cx}" y1="{cy}" x2="{nx:.1f}" y2="{ny:.1f}" stroke="{status_hex}" stroke-width="5" stroke-linecap="round"/>
  <circle cx="{cx}" cy="{cy}" r="14" fill="#e2e8f0" stroke="#0f1218" stroke-width="3"/>
  <text x="{cx}" y="{cy + 65}" fill="#e2e8f0" font-family="monospace" font-size="22" font-weight="bold" text-anchor="middle">{p:.2f} bar</text>
  <text x="{cx}" y="{cy + 88}" fill="#94a3b8" font-family="monospace" font-size="12" text-anchor="middle">PRESSURE</text>

  <rect x="485" y="88" width="285" height="360" fill="#181d26" stroke="#3e4a5c" rx="4"/>
  <text x="505" y="122" fill="#f59e0b" font-family="monospace" font-size="15" font-weight="bold">PRESSURE SPECIFICATION</text>
  <text x="505" y="162" fill="{status_hex}" font-family="monospace" font-size="16" font-weight="bold">{status_label}</text>
  <text x="505" y="210" fill="#e2e8f0" font-family="monospace" font-size="14">Measured   : {p:.2f} bar</text>
  <text x="505" y="242" fill="#34d399" font-family="monospace" font-size="14">Normal Min : {p_min:.2f} bar</text>
  <text x="505" y="274" fill="#34d399" font-family="monospace" font-size="14">Normal Max : {p_max:.2f} bar</text>
  <text x="505" y="324" fill="#94a3b8" font-family="monospace" font-size="13">Green arc marks rated</text>
  <text x="505" y="346" fill="#94a3b8" font-family="monospace" font-size="13">operating envelope.</text>

  <rect x="0" y="{h - 30}" width="{w}" height="30" fill="#181d26"/>
  <line x1="0" y1="{h - 30}" x2="{w}" y2="{h - 30}" stroke="#3e4a5c"/>
  <text x="18" y="{h - 10}" fill="#94a3b8" font-family="monospace" font-size="12">THE LAST OPERATOR // SYNTHETIC BENCHMARK VISUAL EVIDENCE</text>
</svg>"""

    ev_id = f"{scenario_id}-EV-PRESS"
    file_path = out_dir / "pressure_gauge.svg"
    file_path.write_text(svg, encoding="utf-8")
    return {
        "id": ev_id,
        "scenario_id": scenario_id,
        "evidence_type": "pressure_gauge",
        "title": "Pressure Gauge Reading",
        "file_path": str(file_path),
        "relative_url": f"/generated/{scenario_id}/pressure_gauge.svg",
        "file_format": "svg",
        "width": w,
        "height": h,
        "metadata_snapshot": {"pressure_bar": p, "normal_min": p_min, "normal_max": p_max},
    }


def _render_temperature_gauge_svg(
    out_dir: Path,
    scenario_id: str,
    machine_type: str,
    instrument_readings: Dict[str, Any],
) -> Dict[str, Any]:
    w, h = 800, 520
    t = instrument_readings["temperature_c"]
    t_min = instrument_readings["temperature_normal_min"]
    t_max = instrument_readings["temperature_normal_max"]

    scale_min = 0.0
    scale_max = max(140.0, t_max * 1.45, t + 15.0)
    is_high = t > t_max
    status_hex = "#ef4444" if is_high else "#34d399"
    status_label = "EXCESSIVE TEMPERATURE" if is_high else "THERMAL NORMAL"

    # Thermometer column metrics
    col_x, col_y, col_w, col_h = 185, 110, 56, 300
    fill_ratio = max(0.05, min(1.0, (t - scale_min) / (scale_max - scale_min)))
    fill_h = int(col_h * fill_ratio)
    fill_y = col_y + col_h - fill_h

    tmax_y = col_y + col_h - int(col_h * (t_max / scale_max))
    tmin_y = col_y + col_h - int(col_h * (t_min / scale_max))

    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}">
  <rect width="{w}" height="{h}" fill="#0f1218" stroke="#3e4a5c" stroke-width="2"/>
  <rect x="0" y="0" width="{w}" height="46" fill="#181d26"/>
  <line x1="0" y1="46" x2="{w}" y2="46" stroke="#3e4a5c"/>
  <text x="18" y="29" fill="#f59e0b" font-family="monospace" font-size="17" font-weight="bold">THERMAL SENSOR &amp; TEMPERATURE GAUGE</text>
  <text x="{w - 18}" y="29" fill="#94a3b8" font-family="monospace" font-size="13" text-anchor="end">{scenario_id} | {machine_type}</text>

  <rect x="90" y="88" width="330" height="360" fill="#181d26" stroke="#3e4a5c" rx="4"/>
  <rect x="{col_x}" y="{col_y}" width="{col_w}" height="{col_h}" fill="#0f1218" stroke="#64748b" stroke-width="2" rx="6"/>
  <rect x="{col_x + 4}" y="{fill_y}" width="{col_w - 8}" height="{fill_h}" fill="{status_hex}" rx="4"/>
  <circle cx="{col_x + col_w // 2}" cy="{col_y + col_h + 10}" r="26" fill="{status_hex}" stroke="#64748b" stroke-width="2"/>

  <line x1="{col_x - 24}" y1="{tmax_y}" x2="{col_x + col_w + 26}" y2="{tmax_y}" stroke="#f59e0b" stroke-width="2" stroke-dasharray="5,3"/>
  <text x="{col_x + col_w + 34}" y="{tmax_y + 4}" fill="#f59e0b" font-family="monospace" font-size="12">MAX {t_max:.1f} C</text>

  <line x1="{col_x - 24}" y1="{tmin_y}" x2="{col_x + col_w + 26}" y2="{tmin_y}" stroke="#34d399" stroke-width="1.5" stroke-dasharray="4,4"/>
  <text x="{col_x + col_w + 34}" y="{tmin_y + 4}" fill="#34d399" font-family="monospace" font-size="12">MIN {t_min:.1f} C</text>

  <text x="{col_x - 16}" y="{fill_y + 4}" fill="{status_hex}" font-family="monospace" font-size="15" font-weight="bold" text-anchor="end">{t:.1f} C</text>

  <rect x="455" y="88" width="315" height="360" fill="#181d26" stroke="#3e4a5c" rx="4"/>
  <text x="475" y="122" fill="#f59e0b" font-family="monospace" font-size="15" font-weight="bold">THERMAL TELEMETRY</text>
  <text x="475" y="162" fill="{status_hex}" font-family="monospace" font-size="16" font-weight="bold">{status_label}</text>
  <text x="475" y="210" fill="#e2e8f0" font-family="monospace" font-size="14">Measured Temp : {t:.1f} C</text>
  <text x="475" y="242" fill="#34d399" font-family="monospace" font-size="14">Normal Range  : {t_min:.1f} - {t_max:.1f} C</text>
  <text x="475" y="274" fill="{status_hex}" font-family="monospace" font-size="14">Delta vs Max  : {t - t_max:+.1f} C</text>
  <text x="475" y="330" fill="#94a3b8" font-family="monospace" font-size="13">Sustained operation above</text>
  <text x="475" y="352" fill="#94a3b8" font-family="monospace" font-size="13">{t_max:.1f} C degrades lubrication.</text>

  <rect x="0" y="{h - 30}" width="{w}" height="30" fill="#181d26"/>
  <line x1="0" y1="{h - 30}" x2="{w}" y2="{h - 30}" stroke="#3e4a5c"/>
  <text x="18" y="{h - 10}" fill="#94a3b8" font-family="monospace" font-size="12">THE LAST OPERATOR // SYNTHETIC BENCHMARK VISUAL EVIDENCE</text>
</svg>"""

    ev_id = f"{scenario_id}-EV-TEMP"
    file_path = out_dir / "temperature_gauge.svg"
    file_path.write_text(svg, encoding="utf-8")
    return {
        "id": ev_id,
        "scenario_id": scenario_id,
        "evidence_type": "temperature_gauge",
        "title": "Temperature Gauge Reading",
        "file_path": str(file_path),
        "relative_url": f"/generated/{scenario_id}/temperature_gauge.svg",
        "file_format": "svg",
        "width": w,
        "height": h,
        "metadata_snapshot": {"temperature_c": t, "normal_min": t_min, "normal_max": t_max},
    }


def _render_warning_panel_svg(
    out_dir: Path,
    scenario_id: str,
    machine_type: str,
    operating_conditions: Dict[str, Any],
    instrument_readings: Dict[str, Any],
) -> Dict[str, Any]:
    w, h = 800, 520
    lamps = instrument_readings.get("warning_lamps", [])
    lamp_tiles: List[str] = []

    color_map = {
        "green": ("#103b2e", "#34d399"),
        "amber": ("#452908", "#f59e0b"),
        "red": ("#4a1418", "#ef4444"),
    }

    for idx, lamp in enumerate(lamps):
        x = 55 + (idx % 3) * 235
        y = 105 + (idx // 3) * 145
        bg_hex, fg_hex = color_map.get(lamp.get("color", "green"), ("#103b2e", "#34d399"))
        active = lamp.get("active", False)
        stroke_w = "3" if active else "1.5"
        lamp_tiles.append(
            f"""<rect x="{x}" y="{y}" width="205" height="112" fill="{bg_hex}" stroke="{fg_hex}" stroke-width="{stroke_w}" rx="4"/>
  <circle cx="{x + 28}" cy="{y + 32}" r="10" fill="{fg_hex}"/>
  <text x="{x + 50}" y="{y + 38}" fill="#e2e8f0" font-family="monospace" font-size="15" font-weight="bold">{lamp['label']}</text>
  <text x="{x + 20}" y="{y + 78}" fill="{fg_hex}" font-family="monospace" font-size="17" font-weight="bold">{lamp['state']}</text>"""
        )

    p = instrument_readings["pressure_bar"]
    t = instrument_readings["temperature_c"]
    v = instrument_readings["vibration_mm_s"]
    rpm = operating_conditions["current_rpm"]
    lube = operating_conditions["lubrication_state"]

    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}">
  <rect width="{w}" height="{h}" fill="#0f1218" stroke="#3e4a5c" stroke-width="2"/>
  <rect x="0" y="0" width="{w}" height="46" fill="#181d26"/>
  <line x1="0" y1="46" x2="{w}" y2="46" stroke="#3e4a5c"/>
  <text x="18" y="29" fill="#f59e0b" font-family="monospace" font-size="17" font-weight="bold">OPERATOR ANNUNCIATOR &amp; WARNING PANEL</text>
  <text x="{w - 18}" y="29" fill="#94a3b8" font-family="monospace" font-size="13" text-anchor="end">{scenario_id} | {machine_type}</text>

  {''.join(lamp_tiles)}

  <rect x="55" y="405" width="685" height="65" fill="#181d26" stroke="#3e4a5c" rx="4"/>
  <text x="75" y="432" fill="#f59e0b" font-family="monospace" font-size="13" font-weight="bold">LIVE TELEMETRY STRIP</text>
  <text x="75" y="454" fill="#e2e8f0" font-family="monospace" font-size="13">RPM: {rpm} | P: {p:.2f} bar | T: {t:.1f} C | VIB: {v:.2f} mm/s | LUBE: {lube}</text>

  <rect x="0" y="{h - 30}" width="{w}" height="30" fill="#181d26"/>
  <line x1="0" y1="{h - 30}" x2="{w}" y2="{h - 30}" stroke="#3e4a5c"/>
  <text x="18" y="{h - 10}" fill="#94a3b8" font-family="monospace" font-size="12">THE LAST OPERATOR // SYNTHETIC BENCHMARK VISUAL EVIDENCE</text>
</svg>"""

    ev_id = f"{scenario_id}-EV-WARN"
    file_path = out_dir / "warning_panel.svg"
    file_path.write_text(svg, encoding="utf-8")
    return {
        "id": ev_id,
        "scenario_id": scenario_id,
        "evidence_type": "warning_panel",
        "title": "Operator Warning Indicator Panel",
        "file_path": str(file_path),
        "relative_url": f"/generated/{scenario_id}/warning_panel.svg",
        "file_format": "svg",
        "width": w,
        "height": h,
        "metadata_snapshot": {"active_lamps": [l["id"] for l in lamps if l.get("active")]},
    }


def _render_machine_schematic_svg(
    out_dir: Path,
    scenario_id: str,
    machine_type: str,
    machine_config: Dict[str, Any],
    operating_conditions: Dict[str, Any],
    instrument_readings: Dict[str, Any],
    component_metrics: Dict[str, Any],
) -> Dict[str, Any]:
    w, h = 880, 540
    p = instrument_readings["pressure_bar"]
    p_min = instrument_readings["pressure_normal_min"]
    p_max = instrument_readings["pressure_normal_max"]
    t = instrument_readings["temperature_c"]
    t_max = instrument_readings["temperature_normal_max"]
    v = instrument_readings["vibration_mm_s"]
    v_max = instrument_readings["vibration_normal_max"]

    offset = component_metrics["shaft_offset_mm"]
    angle = component_metrics["shaft_angle_deg"]
    gear_wear = component_metrics["tooth_wear_pct"]
    spalls = component_metrics["bearing_spall_count"]
    crack_len = component_metrics["crack_length_mm"]

    align_bad = offset >= 0.12 or angle >= 0.20
    gear_bad = gear_wear >= 12.0 or component_metrics["chipped_teeth_count"] > 0
    bearing_bad = spalls > 0 or component_metrics["bearing_clearance_mm"] >= 0.10
    press_bad = p < p_min or p > p_max
    temp_bad = t > t_max
    vib_bad = v > v_max

    col_gear = "#ef4444" if gear_bad else "#34d399"
    col_bear = "#ef4444" if bearing_bad else "#34d399"
    col_align = "#ef4444" if align_bad else "#34d399"
    col_press = "#ef4444" if press_bad else "#34d399"
    col_temp = "#ef4444" if temp_bad else "#34d399"
    col_vib = "#ef4444" if vib_bad else "#34d399"

    # Visual shaft deflection for misalignment
    shift_px = min(18, int(offset * 24)) if align_bad else 0

    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}">
  <rect width="{w}" height="{h}" fill="#0f1218" stroke="#3e4a5c" stroke-width="2"/>
  <rect x="0" y="0" width="{w}" height="46" fill="#181d26"/>
  <line x1="0" y1="46" x2="{w}" y2="46" stroke="#3e4a5c"/>
  <text x="18" y="29" fill="#f59e0b" font-family="monospace" font-size="17" font-weight="bold">MACHINE SYSTEM &amp; FAULT TOPOLOGY SCHEMATIC</text>
  <text x="{w - 18}" y="29" fill="#94a3b8" font-family="monospace" font-size="13" text-anchor="end">{scenario_id} | {machine_type}</text>

  <!-- Reference centerline -->
  <line x1="65" y1="230" x2="815" y2="230" stroke="#475569" stroke-width="1.5" stroke-dasharray="8,6"/>

  <!-- Drive Motor Block -->
  <rect x="75" y="165" width="145" height="130" fill="#181d26" stroke="#64748b" stroke-width="2" rx="4"/>
  <text x="147" y="218" fill="#e2e8f0" font-family="monospace" font-size="14" font-weight="bold" text-anchor="middle">DRIVE UNIT</text>
  <text x="147" y="242" fill="#94a3b8" font-family="monospace" font-size="12" text-anchor="middle">{operating_conditions['current_rpm']} RPM</text>
  <text x="147" y="262" fill="#94a3b8" font-family="monospace" font-size="12" text-anchor="middle">Load {operating_conditions['load_pct']}%</text>

  <!-- Coupling & Shaft Alignment -->
  <line x1="220" y1="230" x2="310" y2="230" stroke="#94a3b8" stroke-width="10"/>
  <rect x="308" y="{198 - shift_px // 2}" width="26" height="64" fill="#1e293b" stroke="{col_align}" stroke-width="2.5"/>
  <line x1="334" y1="{230 - shift_px}" x2="430" y2="{230 - shift_px}" stroke="{col_align}" stroke-width="10"/>
  <text x="321" y="142" fill="{col_align}" font-family="monospace" font-size="12" font-weight="bold" text-anchor="middle">COUPLING ALIGN</text>
  <text x="321" y="158" fill="{col_align}" font-family="monospace" font-size="11" text-anchor="middle">{offset:.3f}mm / {angle:.2f}deg</text>

  <!-- Main Bearing Housing -->
  <rect x="430" y="150" width="145" height="160" fill="#181d26" stroke="{col_bear}" stroke-width="2.5" rx="4"/>
  <text x="502" y="198" fill="#e2e8f0" font-family="monospace" font-size="14" font-weight="bold" text-anchor="middle">BEARING STAGE</text>
  <text x="502" y="224" fill="{col_bear}" font-family="monospace" font-size="12" text-anchor="middle">Spalls: {spalls}</text>
  <text x="502" y="246" fill="{col_bear}" font-family="monospace" font-size="12" text-anchor="middle">Clear: {component_metrics['bearing_clearance_mm']:.3f}mm</text>
  <text x="502" y="272" fill="{col_vib}" font-family="monospace" font-size="12" text-anchor="middle">Vib: {v:.2f} mm/s</text>

  <!-- Driven / Gearbox Stage -->
  <line x1="575" y1="{230 - shift_px}" x2="640" y2="{230 - shift_px}" stroke="#94a3b8" stroke-width="10"/>
  <rect x="640" y="150" width="170" height="160" fill="#181d26" stroke="{col_gear}" stroke-width="2.5" rx="4"/>
  <text x="725" y="194" fill="#e2e8f0" font-family="monospace" font-size="14" font-weight="bold" text-anchor="middle">ROTOR / GEAR</text>
  <text x="725" y="220" fill="{col_gear}" font-family="monospace" font-size="12" text-anchor="middle">Wear: {gear_wear:.1f}%</text>
  <text x="725" y="242" fill="{col_temp}" font-family="monospace" font-size="12" text-anchor="middle">Temp: {t:.1f} C</text>
  <text x="725" y="264" fill="{col_press}" font-family="monospace" font-size="12" text-anchor="middle">Press: {p:.2f} bar</text>
  <text x="725" y="286" fill="{'#ef4444' if crack_len >= 6 else '#34d399'}" font-family="monospace" font-size="12" text-anchor="middle">Crack: {crack_len:.1f} mm</text>

  <!-- Lubrication & Pressure Circuit -->
  <path d="M 502 310 L 502 390 L 725 390 L 725 310" fill="none" stroke="{col_press}" stroke-width="2.5"/>
  <rect x="530" y="366" width="170" height="48" fill="#181d26" stroke="{col_press}" stroke-width="2" rx="4"/>
  <text x="615" y="388" fill="#e2e8f0" font-family="monospace" font-size="12" font-weight="bold" text-anchor="middle">LUBE &amp; SEAL LOOP</text>
  <text x="615" y="405" fill="{col_press}" font-family="monospace" font-size="11" text-anchor="middle">{operating_conditions['lubrication_state']}</text>

  <!-- Sensor summary footer boxes -->
  <rect x="75" y="366" width="380" height="106" fill="#181d26" stroke="#3e4a5c" rx="4"/>
  <text x="95" y="392" fill="#f59e0b" font-family="monospace" font-size="13" font-weight="bold">SENSOR THRESHOLD SUMMARY</text>
  <text x="95" y="416" fill="{col_press}" font-family="monospace" font-size="12">Pressure : {p:.2f} bar (Spec {p_min:.1f}-{p_max:.1f})</text>
  <text x="95" y="436" fill="{col_temp}" font-family="monospace" font-size="12">Temp     : {t:.1f} C (Max {t_max:.1f} C)</text>
  <text x="95" y="456" fill="{col_vib}" font-family="monospace" font-size="12">Vibration: {v:.2f} mm/s (Max {v_max:.1f} mm/s)</text>

  <rect x="0" y="{h - 30}" width="{w}" height="30" fill="#181d26"/>
  <line x1="0" y1="{h - 30}" x2="{w}" y2="{h - 30}" stroke="#3e4a5c"/>
  <text x="18" y="{h - 10}" fill="#94a3b8" font-family="monospace" font-size="12">THE LAST OPERATOR // SYNTHETIC BENCHMARK VISUAL EVIDENCE</text>
</svg>"""

    ev_id = f"{scenario_id}-EV-SCHEM"
    file_path = out_dir / "machine_schematic.svg"
    file_path.write_text(svg, encoding="utf-8")
    return {
        "id": ev_id,
        "scenario_id": scenario_id,
        "evidence_type": "machine_schematic",
        "title": "Machine System & Fault Topology Schematic",
        "file_path": str(file_path),
        "relative_url": f"/generated/{scenario_id}/machine_schematic.svg",
        "file_format": "svg",
        "width": w,
        "height": h,
        "metadata_snapshot": {"shaft_offset_mm": offset, "shaft_angle_deg": angle},
    }
