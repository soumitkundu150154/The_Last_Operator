from typing import Any, Dict, List


def generate_tasks_for_scenario(
    scenario_id: str,
    domain: str,
    difficulty: str,
    machine_type: str,
    machine_configuration: Dict[str, Any],
    instrument_readings: Dict[str, Any],
    component_metrics: Dict[str, Any],
    evidences: List[Dict[str, Any]],
    ground_truth: Dict[str, Any],
) -> List[Dict[str, Any]]:
    """
    Programmatically construct reasoning tasks directly from scenario metadata
    and independently computed ground truth.
    """
    tasks: List[Dict[str, Any]] = []
    ev_ids = [ev["id"] for ev in evidences]
    expected_ev_ids = ground_truth["expected_evidence_ids"]
    fault_present = ground_truth["fault_present"]
    fault_type = ground_truth["fault_type"]
    fault_category = ground_truth["fault_category"]
    severity = ground_truth["fault_severity"]
    inst_status = ground_truth["instrument_status"]

    p = instrument_readings["pressure_bar"]
    p_min = instrument_readings["pressure_normal_min"]
    p_max = instrument_readings["pressure_normal_max"]
    t = instrument_readings["temperature_c"]
    t_max = instrument_readings["temperature_normal_max"]
    v = instrument_readings["vibration_mm_s"]
    v_max = instrument_readings["vibration_normal_max"]

    reasoning_trace = " ".join(ground_truth["reasoning_steps"])
    human_fault = fault_type.replace("_", " ")

    # 1. Fault Identification Task (every scenario)
    if domain == "component_deterioration":
        q1 = (
            f"Inspect the visual evidence for this {machine_type}. "
            f"What mechanical condition or fault is visible in the inspected assembly?"
        )
    elif domain == "instrument_interpretation":
        q1 = (
            f"Analyze the instrument gauges and annunciator panel for the {machine_type}. "
            f"What operational fault or condition is indicated?"
        )
    else:
        q1 = (
            f"Examine the machine schematic, component inspection, and telemetry panels for the {machine_type}. "
            f"What fault condition is present, if any?"
        )

    ans1 = (
        f"No fault present ({human_fault}); machine is operating within healthy baseline parameters."
        if not fault_present
        else f"{human_fault} (category: {fault_category}, severity: {severity})."
    )
    tasks.append(
        {
            "id": f"{scenario_id}-TSK-01",
            "scenario_id": scenario_id,
            "task_type": "fault_identification",
            "difficulty": difficulty,
            "question": q1,
            "expected_answer": ans1,
            "expected_labels": {
                "fault_present": fault_present,
                "fault_type": fault_type,
                "fault_category": fault_category,
                "fault_severity": severity,
                "keywords": [fault_type, human_fault, "healthy" if not fault_present else fault_category],
            },
            "evidence_references": expected_ev_ids,
            "evaluation_criteria": {
                "requires_fault_label": True,
                "requires_healthy_distinction": True,
                "requires_evidence_citations": False,
            },
            "reasoning_explanation": reasoning_trace,
        }
    )

    # 2. Instrument Interpretation Task (for instrument & maintenance domains, or when gauges exist)
    if domain == "instrument_interpretation" or any(
        ev["evidence_type"] in ("pressure_gauge", "temperature_gauge", "warning_panel")
        for ev in evidences
    ):
        has_press = any(ev["evidence_type"] == "pressure_gauge" for ev in evidences)
        has_temp = any(ev["evidence_type"] == "temperature_gauge" for ev in evidences)

        if has_press and not has_temp:
            q2 = f"Based on the pressure gauge for the {machine_type}, is the pressure reading within the configured normal range [{p_min}, {p_max}] bar?"
            in_range = inst_status["pressure_status"] == "normal"
            ans2 = (
                f"Yes, pressure ({p} bar) is within the normal range [{p_min}, {p_max}] bar."
                if in_range
                else f"No, pressure ({p} bar) is outside the normal range [{p_min}, {p_max}] bar ({inst_status['pressure_status']})."
            )
            inst_ev = [ev["id"] for ev in evidences if ev["evidence_type"] == "pressure_gauge"]
        elif has_temp and not has_press:
            q2 = f"Based on the thermal gauge for the {machine_type}, is the operating temperature within the normal ceiling ({t_max} C)?"
            in_range = inst_status["temperature_status"] == "normal"
            ans2 = (
                f"Yes, temperature ({t} C) is within the normal ceiling ({t_max} C)."
                if in_range
                else f"No, temperature ({t} C) exceeds the normal ceiling ({t_max} C) ({inst_status['temperature_status']})."
            )
            inst_ev = [ev["id"] for ev in evidences if ev["evidence_type"] == "temperature_gauge"]
        else:
            q2 = (
                f"Evaluate the instrument readings and annunciator lamps on the {machine_type}. "
                f"Are all monitored parameters within normal operating thresholds?"
            )
            in_range = inst_status["all_within_range"]
            ans2 = (
                f"Yes, all instruments are within normal thresholds (P={p} bar, T={t} C, V={v} mm/s, 0 active alarms)."
                if in_range
                else (
                    f"No, abnormal instrument state detected: pressure={inst_status['pressure_status']} ({p} bar), "
                    f"temperature={inst_status['temperature_status']} ({t} C), vibration={inst_status['vibration_status']} ({v} mm/s), "
                    f"active warning lamps={inst_status['active_warning_count']}."
                )
            )
            inst_ev = [
                ev["id"]
                for ev in evidences
                if ev["evidence_type"] in ("pressure_gauge", "temperature_gauge", "warning_panel")
            ]

        tasks.append(
            {
                "id": f"{scenario_id}-TSK-02",
                "scenario_id": scenario_id,
                "task_type": "instrument_interpretation",
                "difficulty": difficulty,
                "question": q2,
                "expected_answer": ans2,
                "expected_labels": {
                    "all_within_range": inst_status["all_within_range"],
                    "pressure_status": inst_status["pressure_status"],
                    "temperature_status": inst_status["temperature_status"],
                    "vibration_status": inst_status["vibration_status"],
                    "active_warning_count": inst_status["active_warning_count"],
                },
                "evidence_references": inst_ev or expected_ev_ids,
                "evaluation_criteria": {
                    "requires_threshold_judgment": True,
                    "requires_numeric_consistency": True,
                },
                "reasoning_explanation": reasoning_trace,
            }
        )

    # 3. Evidence Grounding Task (every scenario)
    q3 = (
        f"Which visual evidence artifact IDs ({', '.join(ev_ids)}) directly substantiate the diagnosed state "
        f"({human_fault}) of the {machine_type}?"
    )
    ans3 = (
        f"All baseline evidence artifacts ({', '.join(expected_ev_ids)}) verify normal operation with no defects."
        if not fault_present
        else f"Supporting visual evidence IDs: {', '.join(expected_ev_ids)}."
    )
    tasks.append(
        {
            "id": f"{scenario_id}-TSK-03",
            "scenario_id": scenario_id,
            "task_type": "evidence_grounding",
            "difficulty": difficulty,
            "question": q3,
            "expected_answer": ans3,
            "expected_labels": {
                "expected_evidence_ids": expected_ev_ids,
                "fault_present": fault_present,
            },
            "evidence_references": expected_ev_ids,
            "evaluation_criteria": {
                "requires_evidence_citations": True,
                "expected_evidence_ids": expected_ev_ids,
            },
            "reasoning_explanation": reasoning_trace,
        }
    )

    # 4. Severity Assessment Task (every scenario)
    q4 = (
        f"Classify the overall fault severity level (none, low, moderate, critical) "
        f"for this {machine_type} scenario based on all visual and telemetry indicators."
    )
    ans4 = f"Severity: {severity}."
    tasks.append(
        {
            "id": f"{scenario_id}-TSK-04",
            "scenario_id": scenario_id,
            "task_type": "severity_assessment",
            "difficulty": difficulty,
            "question": q4,
            "expected_answer": ans4,
            "expected_labels": {
                "fault_severity": severity,
                "fault_present": fault_present,
            },
            "evidence_references": expected_ev_ids,
            "evaluation_criteria": {
                "requires_severity_label": True,
                "valid_severities": ["none", "low", "moderate", "critical"],
            },
            "reasoning_explanation": reasoning_trace,
        }
    )

    # 5. Multi-Evidence Reasoning Task (maintenance reasoning or hard/multi-panel scenarios)
    if domain == "maintenance_reasoning" or len(evidences) >= 2:
        ev_titles = ", ".join(ev["title"] for ev in evidences)
        q5 = (
            f"Synthesizing evidence across {ev_titles} for the {machine_type}, "
            f"what is the most likely root fault category and primary corrective diagnosis?"
        )
        if not fault_present:
            ans5 = (
                f"Fault category: healthy. Cross-checking {ev_titles} confirms normal alignment, "
                f"nominal component surfaces, and in-range telemetry (P={p} bar, T={t} C, V={v} mm/s)."
            )
        else:
            ans5 = (
                f"Fault category: {fault_category}; primary diagnosis: {human_fault} at {severity} severity, "
                f"corroborated by {', '.join(expected_ev_ids)}."
            )
        tasks.append(
            {
                "id": f"{scenario_id}-TSK-05",
                "scenario_id": scenario_id,
                "task_type": "multi_evidence_reasoning",
                "difficulty": difficulty,
                "question": q5,
                "expected_answer": ans5,
                "expected_labels": {
                    "fault_present": fault_present,
                    "fault_category": fault_category,
                    "fault_type": fault_type,
                    "fault_severity": severity,
                    "expected_evidence_ids": expected_ev_ids,
                },
                "evidence_references": expected_ev_ids,
                "evaluation_criteria": {
                    "requires_fault_category": True,
                    "requires_fault_label": True,
                    "requires_evidence_citations": True,
                },
                "reasoning_explanation": reasoning_trace,
            }
        )

    return tasks
