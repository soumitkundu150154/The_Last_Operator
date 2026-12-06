from typing import Any, Dict, List


# Deterministic physical inspection thresholds
GEAR_WEAR_LOW_PCT = 12.0
GEAR_WEAR_MOD_PCT = 32.0
GEAR_WEAR_CRIT_PCT = 50.0

BEARING_CLEARANCE_LOW_MM = 0.10
BEARING_CLEARANCE_MOD_MM = 0.24
BEARING_CLEARANCE_CRIT_MM = 0.38

CRACK_LEN_LOW_MM = 6.0
CRACK_LEN_MOD_MM = 18.0
CRACK_LEN_CRIT_MM = 32.0

SHAFT_OFFSET_LOW_MM = 0.12
SHAFT_OFFSET_MOD_MM = 0.35
SHAFT_OFFSET_CRIT_MM = 0.65

SHAFT_ANGLE_LOW_DEG = 0.20
SHAFT_ANGLE_MOD_DEG = 0.60
SHAFT_ANGLE_CRIT_DEG = 1.00


def compute_ground_truth(
    scenario_id: str,
    domain: str,
    machine_type: str,
    machine_configuration: Dict[str, Any],
    operating_conditions: Dict[str, Any],
    instrument_readings: Dict[str, Any],
    component_metrics: Dict[str, Any],
    evidences: List[Dict[str, Any]],
) -> Dict[str, Any]:
    """
    Independently compute ground-truth classification, severity, evidence IDs,
    and traceable reasoning directly from scenario telemetry and component metrics.
    """
    p = instrument_readings["pressure_bar"]
    p_min = instrument_readings["pressure_normal_min"]
    p_max = instrument_readings["pressure_normal_max"]

    t = instrument_readings["temperature_c"]
    t_min = instrument_readings["temperature_normal_min"]
    t_max = instrument_readings["temperature_normal_max"]

    v = instrument_readings["vibration_mm_s"]
    v_max = instrument_readings["vibration_normal_max"]

    lamps = instrument_readings.get("warning_lamps", [])
    active_lamps = [lamp for lamp in lamps if lamp.get("active")]

    # 1. Instrument threshold evaluation
    if p < p_min:
        pressure_status = "below_normal_low"
    elif p > p_max:
        pressure_status = "above_normal_high"
    else:
        pressure_status = "normal"

    if t < t_min:
        temperature_status = "below_normal_low"
    elif t > t_max:
        temperature_status = "excessive_high"
    else:
        temperature_status = "normal"

    vibration_status = "excessive" if v > v_max else "normal"

    instruments_all_normal = (
        pressure_status == "normal"
        and temperature_status == "normal"
        and vibration_status == "normal"
        and len(active_lamps) == 0
    )

    # 2. Component deterioration evaluation
    gear_wear = component_metrics["tooth_wear_pct"]
    chipped_teeth = component_metrics["chipped_teeth_count"]
    gear_fault = gear_wear >= GEAR_WEAR_LOW_PCT or chipped_teeth >= 1

    spalls = component_metrics["bearing_spall_count"]
    clearance = component_metrics["bearing_clearance_mm"]
    bearing_fault = spalls >= 1 or clearance >= BEARING_CLEARANCE_LOW_MM

    crack_len = component_metrics["crack_length_mm"]
    crack_dep = component_metrics["crack_depth_mm"]
    crack_fault = crack_len >= CRACK_LEN_LOW_MM or crack_dep >= 0.8

    offset = component_metrics["shaft_offset_mm"]
    angle = component_metrics["shaft_angle_deg"]
    alignment_fault = offset >= SHAFT_OFFSET_LOW_MM or angle >= SHAFT_ANGLE_LOW_DEG

    # 3. Classify fault type and category purely from observed rules
    detected_flags: List[str] = []
    if gear_fault:
        detected_flags.append("worn_gear")
    if bearing_fault:
        detected_flags.append("damaged_bearing")
    if crack_fault:
        detected_flags.append("surface_crack")
    if alignment_fault:
        detected_flags.append("shaft_misalignment")
    if pressure_status != "normal":
        detected_flags.append("abnormal_pressure")
    if temperature_status == "excessive_high":
        detected_flags.append("excessive_temperature")
    if active_lamps:
        detected_flags.append("warning_indicator_activation")

    fault_present = len(detected_flags) > 0

    if not fault_present:
        fault_category = "healthy"
        fault_type = (
            "normal_instrument_conditions"
            if domain == "instrument_interpretation"
            else "healthy_normal"
        )
        fault_severity = "none"
    else:
        # Determine compound vs single-domain fault type
        if gear_fault and temperature_status == "excessive_high" and operating_conditions.get("lubrication_state") == "oil_starvation":
            fault_type = "gearbox_wear_overheat"
            fault_category = "compound_maintenance"
        elif bearing_fault and temperature_status == "excessive_high" and vibration_status == "excessive" and operating_conditions.get("lubrication_state") == "contaminated":
            fault_type = "bearing_seizure_risk"
            fault_category = "compound_maintenance"
        elif pressure_status == "below_normal_low" and crack_fault and component_metrics.get("crack_location") == "seal_housing_flange":
            fault_type = "pressure_seal_failure"
            fault_category = "compound_maintenance"
        elif alignment_fault and bearing_fault and vibration_status == "excessive":
            fault_type = "alignment_vibration_fault"
            fault_category = "compound_maintenance"
        elif domain == "component_deterioration":
            fault_category = "component_deterioration"
            if gear_fault:
                fault_type = "worn_gear"
            elif bearing_fault:
                fault_type = "damaged_bearing"
            elif crack_fault:
                fault_type = "surface_crack"
            else:
                fault_type = "shaft_misalignment"
        elif domain == "instrument_interpretation":
            fault_category = "instrument_interpretation"
            if pressure_status != "normal" and temperature_status != "normal" and len(active_lamps) >= 2:
                fault_type = "warning_indicator_activation"
            elif pressure_status != "normal":
                fault_type = "abnormal_pressure"
            elif temperature_status != "normal":
                fault_type = "excessive_temperature"
            else:
                fault_type = "warning_indicator_activation"
        else:
            fault_category = "compound_maintenance"
            fault_type = detected_flags[0]

        fault_severity = _compute_severity(
            p=p,
            p_min=p_min,
            p_max=p_max,
            t=t,
            t_max=t_max,
            v=v,
            v_max=v_max,
            gear_wear=gear_wear,
            chipped_teeth=chipped_teeth,
            spalls=spalls,
            clearance=clearance,
            crack_len=crack_len,
            offset=offset,
            angle=angle,
            active_lamps=active_lamps,
        )

    # 4. Identify supporting evidence IDs from generated visual artifacts
    evidence_by_type = {ev["evidence_type"]: ev["id"] for ev in evidences}
    expected_evidence_ids: List[str] = []

    if not fault_present:
        # Healthy scenario: baseline inspection and gauges verify normal operation
        for ev in evidences:
            expected_evidence_ids.append(ev["id"])
    else:
        if gear_fault:
            _append_if_present(expected_evidence_ids, evidence_by_type, "gear_comparison")
            _append_if_present(expected_evidence_ids, evidence_by_type, "gear_inspection")
        if bearing_fault:
            _append_if_present(expected_evidence_ids, evidence_by_type, "bearing_inspection")
        if crack_fault:
            _append_if_present(expected_evidence_ids, evidence_by_type, "surface_crack")
        if alignment_fault:
            _append_if_present(expected_evidence_ids, evidence_by_type, "machine_schematic")
            _append_if_present(expected_evidence_ids, evidence_by_type, "evidence_comparison")
        if pressure_status != "normal":
            _append_if_present(expected_evidence_ids, evidence_by_type, "pressure_gauge")
        if temperature_status != "normal":
            _append_if_present(expected_evidence_ids, evidence_by_type, "temperature_gauge")
        if active_lamps:
            _append_if_present(expected_evidence_ids, evidence_by_type, "warning_panel")
        if fault_category == "compound_maintenance":
            _append_if_present(expected_evidence_ids, evidence_by_type, "machine_schematic")
            _append_if_present(expected_evidence_ids, evidence_by_type, "evidence_comparison")

        if not expected_evidence_ids:
            expected_evidence_ids = [ev["id"] for ev in evidences]

    # 5. Deterministic reasoning trace
    reasoning_steps: List[str] = []
    reasoning_steps.append(
        f"Pressure check: measured {p} bar vs normal envelope [{p_min}, {p_max}] bar -> {pressure_status}."
    )
    reasoning_steps.append(
        f"Temperature check: measured {t} C vs normal ceiling {t_max} C -> {temperature_status}."
    )
    reasoning_steps.append(
        f"Vibration check: measured {v} mm/s vs normal ceiling {v_max} mm/s -> {vibration_status}."
    )
    if gear_fault:
        reasoning_steps.append(
            f"Gear inspection: tooth wear {gear_wear}% (>= {GEAR_WEAR_LOW_PCT}%), chipped teeth={chipped_teeth}."
        )
    if bearing_fault:
        reasoning_steps.append(
            f"Bearing inspection: spall count={spalls}, radial clearance={clearance} mm (>= {BEARING_CLEARANCE_LOW_MM} mm)."
        )
    if crack_fault:
        reasoning_steps.append(
            f"Surface inspection: crack length={crack_len} mm, depth={crack_dep} mm at {component_metrics['crack_location']}."
        )
    if alignment_fault:
        reasoning_steps.append(
            f"Alignment check: radial offset={offset} mm, angular deviation={angle} deg."
        )
    if active_lamps:
        lamp_labels = ", ".join(f"{l['label']} ({l['state']})" for l in active_lamps)
        reasoning_steps.append(f"Warning panel active indicators: {lamp_labels}.")
    else:
        reasoning_steps.append("Warning panel: all indicators in NORMAL state.")

    if not fault_present:
        summary_answer = (
            f"Healthy / Normal operation on {machine_type}. All instrument readings "
            f"(pressure {p} bar, temperature {t} C, vibration {v} mm/s) and mechanical tolerances are within nominal limits."
        )
    else:
        summary_answer = (
            f"Detected {fault_type.replace('_', ' ')} ({fault_category}, severity: {fault_severity}) on {machine_type}. "
            f"Supporting evidence: {', '.join(expected_evidence_ids)}."
        )

    return {
        "scenario_id": scenario_id,
        "fault_present": fault_present,
        "fault_category": fault_category,
        "fault_type": fault_type,
        "fault_severity": fault_severity,
        "detected_flags": detected_flags,
        "instrument_status": {
            "pressure_status": pressure_status,
            "temperature_status": temperature_status,
            "vibration_status": vibration_status,
            "active_warning_count": len(active_lamps),
            "active_warning_ids": [l["id"] for l in active_lamps],
            "all_within_range": instruments_all_normal,
        },
        "component_status": {
            "gear_fault": gear_fault,
            "bearing_fault": bearing_fault,
            "crack_fault": crack_fault,
            "alignment_fault": alignment_fault,
        },
        "expected_evidence_ids": expected_evidence_ids,
        "reasoning_steps": reasoning_steps,
        "summary_answer": summary_answer,
    }


def _append_if_present(target: List[str], lookup: Dict[str, str], key: str) -> None:
    if key in lookup and lookup[key] not in target:
        target.append(lookup[key])


def _compute_severity(
    p: float,
    p_min: float,
    p_max: float,
    t: float,
    t_max: float,
    v: float,
    v_max: float,
    gear_wear: float,
    chipped_teeth: int,
    spalls: int,
    clearance: float,
    crack_len: float,
    offset: float,
    angle: float,
    active_lamps: List[Dict[str, Any]],
) -> str:
    """Compute severity deterministically from normalized excess scores."""
    scores: List[float] = []

    if gear_wear >= GEAR_WEAR_LOW_PCT:
        scores.append(min(1.0, (gear_wear - GEAR_WEAR_LOW_PCT) / (GEAR_WEAR_CRIT_PCT - GEAR_WEAR_LOW_PCT + 10.0) + 0.25))
    if chipped_teeth >= 3:
        scores.append(0.85)
    elif chipped_teeth >= 1:
        scores.append(0.50)

    if clearance >= BEARING_CLEARANCE_LOW_MM or spalls >= 1:
        c_score = (clearance - BEARING_CLEARANCE_LOW_MM) / (BEARING_CLEARANCE_CRIT_MM - BEARING_CLEARANCE_LOW_MM + 0.05) + 0.25
        s_score = min(1.0, spalls / 6.0 + 0.2)
        scores.append(max(c_score, s_score))

    if crack_len >= CRACK_LEN_LOW_MM:
        scores.append(min(1.0, (crack_len - CRACK_LEN_LOW_MM) / (CRACK_LEN_CRIT_MM - CRACK_LEN_LOW_MM + 8.0) + 0.25))

    if offset >= SHAFT_OFFSET_LOW_MM or angle >= SHAFT_ANGLE_LOW_DEG:
        o_score = (offset - SHAFT_OFFSET_LOW_MM) / (SHAFT_OFFSET_CRIT_MM - SHAFT_OFFSET_LOW_MM + 0.15) + 0.25
        a_score = (angle - SHAFT_ANGLE_LOW_DEG) / (SHAFT_ANGLE_CRIT_DEG - SHAFT_ANGLE_LOW_DEG + 0.2) + 0.25
        scores.append(max(o_score, a_score))

    span = max(1.0, p_max - p_min)
    if p > p_max:
        scores.append(min(1.0, (p - p_max) / (span * 0.65) + 0.25))
    elif p < p_min:
        scores.append(min(1.0, (p_min - p) / (span * 0.65) + 0.25))

    if t > t_max:
        scores.append(min(1.0, (t - t_max) / 36.0 + 0.22))

    if v > v_max:
        scores.append(min(1.0, (v - v_max) / (v_max * 1.1) + 0.22))

    alarm_count = sum(1 for l in active_lamps if l.get("state") == "ALARM")
    if alarm_count >= 2:
        scores.append(0.85)
    elif alarm_count == 1:
        scores.append(0.62)
    elif active_lamps:
        scores.append(0.38)

    peak = max(scores) if scores else 0.3
    # Multi-symptom compounding bumps severity slightly
    if len(scores) >= 3:
        peak = max(peak, 0.72 if peak > 0.55 else 0.52)

    if peak >= 0.76:
        return "critical"
    if peak >= 0.48:
        return "moderate"
    return "low"
