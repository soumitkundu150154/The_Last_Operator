import random
from typing import Any, Dict, List, Tuple
from app.schemas.benchmark import DifficultyEnum, DomainEnum, FaultCategoryEnum, FaultTypeEnum, SeverityEnum


MACHINE_PROFILES: Dict[str, Dict[str, Any]] = {
    "Planetary Gearbox": {
        "rated_rpm": 1480,
        "load_capacity_kw": 240.0,
        "pressure_min_bar": 3.5,
        "pressure_max_bar": 6.5,
        "temp_min_c": 42.0,
        "temp_max_c": 78.0,
        "vibration_max_mm_s": 4.2,
        "gear_teeth": 24,
        "bearing_type": "Tapered Roller SKF-32216",
        "shaft_diameter_mm": 85.0,
        "subsystems": ["Input Shaft", "Sun & Planet Gears", "Main Carrier Bearing", "Lube Oil Circuit"],
    },
    "Centrifugal Process Pump": {
        "rated_rpm": 2950,
        "load_capacity_kw": 160.0,
        "pressure_min_bar": 6.0,
        "pressure_max_bar": 11.5,
        "temp_min_c": 35.0,
        "temp_max_c": 72.0,
        "vibration_max_mm_s": 3.8,
        "gear_teeth": 20,
        "bearing_type": "Deep Groove Ball 6314-2Z",
        "shaft_diameter_mm": 65.0,
        "subsystems": ["Impeller Volute", "Mechanical Seal", "Drive-End Bearing", "Discharge Manifold"],
    },
    "CNC High-Speed Spindle": {
        "rated_rpm": 8500,
        "load_capacity_kw": 45.0,
        "pressure_min_bar": 4.5,
        "pressure_max_bar": 7.5,
        "temp_min_c": 28.0,
        "temp_max_c": 58.0,
        "vibration_max_mm_s": 2.2,
        "gear_teeth": 18,
        "bearing_type": "Angular Contact Ceramic 7014C",
        "shaft_diameter_mm": 50.0,
        "subsystems": ["Spindle Rotor", "Hybrid Ceramic Bearings", "Coolant Jacket", "Drawbar Coupling"],
    },
    "Hydraulic Press Unit": {
        "rated_rpm": 1200,
        "load_capacity_kw": 310.0,
        "pressure_min_bar": 140.0,
        "pressure_max_bar": 210.0,
        "temp_min_c": 38.0,
        "temp_max_c": 68.0,
        "vibration_max_mm_s": 4.5,
        "gear_teeth": 22,
        "bearing_type": "Spherical Roller 22218E",
        "shaft_diameter_mm": 110.0,
        "subsystems": ["Axial Piston Pump", "Main Ram Cylinder", "Proportional Valve Block", "Oil Cooler"],
    },
    "Rotary Screw Compressor": {
        "rated_rpm": 3560,
        "load_capacity_kw": 195.0,
        "pressure_min_bar": 7.0,
        "pressure_max_bar": 10.5,
        "temp_min_c": 55.0,
        "temp_max_c": 92.0,
        "vibration_max_mm_s": 4.0,
        "gear_teeth": 20,
        "bearing_type": "Cylindrical Roller NU-216",
        "shaft_diameter_mm": 75.0,
        "subsystems": ["Male/Female Rotors", "Timing Gear Set", "Discharge Separator", "Thrust Bearing"],
    },
}


DOMAIN_FAULTS: Dict[str, List[str]] = {
    DomainEnum.COMPONENT_DETERIORATION.value: [
        FaultTypeEnum.WORN_GEAR.value,
        FaultTypeEnum.DAMAGED_BEARING.value,
        FaultTypeEnum.SURFACE_CRACK.value,
        FaultTypeEnum.SHAFT_MISALIGNMENT.value,
        FaultTypeEnum.HEALTHY_NORMAL.value,
    ],
    DomainEnum.INSTRUMENT_INTERPRETATION.value: [
        FaultTypeEnum.ABNORMAL_PRESSURE.value,
        FaultTypeEnum.EXCESSIVE_TEMPERATURE.value,
        FaultTypeEnum.WARNING_INDICATOR_ACTIVATION.value,
        FaultTypeEnum.NORMAL_INSTRUMENT_CONDITIONS.value,
    ],
    DomainEnum.MAINTENANCE_REASONING.value: [
        FaultTypeEnum.GEARBOX_WEAR_OVERHEAT.value,
        FaultTypeEnum.BEARING_SEIZURE_RISK.value,
        FaultTypeEnum.PRESSURE_SEAL_FAILURE.value,
        FaultTypeEnum.ALIGNMENT_VIBRATION_FAULT.value,
        FaultTypeEnum.HEALTHY_NORMAL.value,
    ],
}


def pick_machine_profile(domain: str, fault_type: str, rng: random.Random) -> Tuple[str, Dict[str, Any]]:
    if fault_type in (FaultTypeEnum.WORN_GEAR.value, FaultTypeEnum.GEARBOX_WEAR_OVERHEAT.value):
        candidates = ["Planetary Gearbox", "Rotary Screw Compressor"]
    elif fault_type == FaultTypeEnum.PRESSURE_SEAL_FAILURE.value:
        candidates = ["Centrifugal Process Pump", "Hydraulic Press Unit"]
    elif fault_type == FaultTypeEnum.ABNORMAL_PRESSURE.value:
        candidates = ["Centrifugal Process Pump", "Hydraulic Press Unit", "Rotary Screw Compressor"]
    else:
        candidates = list(MACHINE_PROFILES.keys())
    machine_type = rng.choice(candidates)
    return machine_type, dict(MACHINE_PROFILES[machine_type])


def _difficulty_factor(difficulty: str, rng: random.Random) -> Tuple[str, float]:
    """Return deterministic severity and magnitude scalar [0..1] for a difficulty."""
    if difficulty == DifficultyEnum.EASY.value:
        return SeverityEnum.CRITICAL.value, rng.uniform(0.78, 0.96)
    if difficulty == DifficultyEnum.MEDIUM.value:
        return SeverityEnum.MODERATE.value, rng.uniform(0.45, 0.72)
    # Hard: subtle or borderline early-stage fault, or compound subtle signals
    severity = rng.choice([SeverityEnum.LOW.value, SeverityEnum.MODERATE.value])
    magnitude = rng.uniform(0.26, 0.48) if severity == SeverityEnum.LOW.value else rng.uniform(0.49, 0.64)
    return severity, magnitude


def generate_fault_state(
    domain: str,
    fault_type: str,
    difficulty: str,
    machine_config: Dict[str, Any],
    rng: random.Random,
) -> Dict[str, Any]:
    """Generate consistent operating conditions, component metrics, and instrument readings."""
    p_min = machine_config["pressure_min_bar"]
    p_max = machine_config["pressure_max_bar"]
    t_min = machine_config["temp_min_c"]
    t_max = machine_config["temp_max_c"]
    v_max = machine_config["vibration_max_mm_s"]
    rated_rpm = machine_config["rated_rpm"]

    is_healthy = fault_type in (
        FaultTypeEnum.HEALTHY_NORMAL.value,
        FaultTypeEnum.NORMAL_INSTRUMENT_CONDITIONS.value,
    )

    load_pct = round(rng.uniform(62.0, 84.0), 1)
    current_rpm = int(rated_rpm * rng.uniform(0.96, 1.02))
    runtime_hours = rng.randint(1200, 18500)
    ambient_temp_c = round(rng.uniform(20.0, 27.0), 1)

    # Nominal baseline values strictly inside normal bounds
    pressure_bar = round(rng.uniform(p_min + (p_max - p_min) * 0.25, p_max - (p_max - p_min) * 0.2), 2)
    temperature_c = round(rng.uniform(t_min + (t_max - t_min) * 0.2, t_max - (t_max - t_min) * 0.22), 1)
    vibration_mm_s = round(rng.uniform(v_max * 0.25, v_max * 0.58), 2)

    component_metrics: Dict[str, Any] = {
        "tooth_wear_pct": round(rng.uniform(1.0, 4.5), 1),
        "chipped_teeth_count": 0,
        "bearing_spall_count": 0,
        "bearing_clearance_mm": round(rng.uniform(0.03, 0.06), 3),
        "crack_length_mm": 0.0,
        "crack_depth_mm": 0.0,
        "crack_location": "none",
        "shaft_offset_mm": round(rng.uniform(0.01, 0.04), 3),
        "shaft_angle_deg": round(rng.uniform(0.01, 0.05), 3),
    }

    warning_lamps: List[Dict[str, Any]] = [
        {"id": "LAMP_PRESS", "label": "PRESSURE", "state": "NORMAL", "active": False, "color": "green"},
        {"id": "LAMP_TEMP", "label": "TEMP HIGH", "state": "NORMAL", "active": False, "color": "green"},
        {"id": "LAMP_VIB", "label": "VIBRATION", "state": "NORMAL", "active": False, "color": "green"},
        {"id": "LAMP_LUBE", "label": "OIL LUBE", "state": "NORMAL", "active": False, "color": "green"},
        {"id": "LAMP_FAULT", "label": "SYS FAULT", "state": "NORMAL", "active": False, "color": "green"},
    ]

    lubrication_state = "nominal"
    intended_severity = SeverityEnum.NONE.value

    if is_healthy:
        fault_category = FaultCategoryEnum.HEALTHY.value
    else:
        intended_severity, mag = _difficulty_factor(difficulty, rng)
        if domain == DomainEnum.COMPONENT_DETERIORATION.value:
            fault_category = FaultCategoryEnum.COMPONENT_DETERIORATION.value
        elif domain == DomainEnum.INSTRUMENT_INTERPRETATION.value:
            fault_category = FaultCategoryEnum.INSTRUMENT_INTERPRETATION.value
        else:
            fault_category = FaultCategoryEnum.COMPOUND_MAINTENANCE.value

        # Apply deterministic physical perturbations per fault type
        if fault_type == FaultTypeEnum.WORN_GEAR.value:
            wear = round(18.0 + mag * 46.0, 1)  # 18% to 64%
            chipped = 1 if mag < 0.55 else (2 if mag < 0.78 else 4)
            component_metrics["tooth_wear_pct"] = wear
            component_metrics["chipped_teeth_count"] = chipped
            vibration_mm_s = round(v_max * (1.08 + mag * 0.85), 2)
            temperature_c = round(t_max - 3.0 + mag * 14.0, 1)
            if mag >= 0.6:
                _activate_lamp(warning_lamps, "LAMP_VIB", "ALERT", "amber")

        elif fault_type == FaultTypeEnum.DAMAGED_BEARING.value:
            spalls = 2 if mag < 0.5 else (4 if mag < 0.78 else 7)
            clearance = round(0.14 + mag * 0.36, 3)
            component_metrics["bearing_spall_count"] = spalls
            component_metrics["bearing_clearance_mm"] = clearance
            vibration_mm_s = round(v_max * (1.15 + mag * 1.05), 2)
            temperature_c = round(t_max + mag * 18.0, 1)
            _activate_lamp(warning_lamps, "LAMP_VIB", "ALARM" if mag > 0.65 else "ALERT", "red" if mag > 0.65 else "amber")

        elif fault_type == FaultTypeEnum.SURFACE_CRACK.value:
            crack_len = round(9.0 + mag * 42.0, 1)
            crack_dep = round(1.2 + mag * 5.8, 2)
            component_metrics["crack_length_mm"] = crack_len
            component_metrics["crack_depth_mm"] = crack_dep
            component_metrics["crack_location"] = rng.choice(["housing_flange", "bearing_seat", "shaft_shoulder"])
            vibration_mm_s = round(v_max * (0.95 + mag * 0.65), 2)
            if mag > 0.68:
                _activate_lamp(warning_lamps, "LAMP_FAULT", "ALARM", "red")

        elif fault_type == FaultTypeEnum.SHAFT_MISALIGNMENT.value:
            offset = round(0.18 + mag * 0.82, 3)
            angle = round(0.28 + mag * 1.35, 3)
            component_metrics["shaft_offset_mm"] = offset
            component_metrics["shaft_angle_deg"] = angle
            vibration_mm_s = round(v_max * (1.2 + mag * 1.15), 2)
            _activate_lamp(warning_lamps, "LAMP_VIB", "ALARM" if mag > 0.6 else "ALERT", "red" if mag > 0.6 else "amber")

        elif fault_type == FaultTypeEnum.ABNORMAL_PRESSURE.value:
            high_mode = rng.choice([True, False])
            if high_mode:
                pressure_bar = round(p_max + (p_max - p_min) * (0.22 + mag * 0.55), 2)
            else:
                pressure_bar = round(max(0.4, p_min - (p_max - p_min) * (0.28 + mag * 0.42)), 2)
            _activate_lamp(warning_lamps, "LAMP_PRESS", "ALARM" if mag > 0.62 else "ALERT", "red" if mag > 0.62 else "amber")

        elif fault_type == FaultTypeEnum.EXCESSIVE_TEMPERATURE.value:
            temperature_c = round(t_max + 8.0 + mag * 34.0, 1)
            _activate_lamp(warning_lamps, "LAMP_TEMP", "ALARM" if mag > 0.6 else "ALERT", "red" if mag > 0.6 else "amber")
            if mag > 0.65:
                lubrication_state = "thermally_degraded"

        elif fault_type == FaultTypeEnum.WARNING_INDICATOR_ACTIVATION.value:
            # Subtle threshold breach + explicit panel activation
            pressure_bar = round(p_max + (p_max - p_min) * (0.12 + mag * 0.25), 2)
            temperature_c = round(t_max + 3.0 + mag * 14.0, 1)
            _activate_lamp(warning_lamps, "LAMP_PRESS", "ALERT", "amber")
            _activate_lamp(warning_lamps, "LAMP_TEMP", "ALARM" if mag > 0.6 else "ALERT", "red" if mag > 0.6 else "amber")
            _activate_lamp(warning_lamps, "LAMP_FAULT", "ALARM", "red")

        elif fault_type == FaultTypeEnum.GEARBOX_WEAR_OVERHEAT.value:
            component_metrics["tooth_wear_pct"] = round(24.0 + mag * 42.0, 1)
            component_metrics["chipped_teeth_count"] = 2 if mag < 0.65 else 4
            temperature_c = round(t_max + 10.0 + mag * 28.0, 1)
            vibration_mm_s = round(v_max * (1.25 + mag * 0.75), 2)
            lubrication_state = "oil_starvation"
            _activate_lamp(warning_lamps, "LAMP_TEMP", "ALARM", "red")
            _activate_lamp(warning_lamps, "LAMP_LUBE", "ALERT", "amber")

        elif fault_type == FaultTypeEnum.BEARING_SEIZURE_RISK.value:
            component_metrics["bearing_spall_count"] = 3 if mag < 0.6 else 6
            component_metrics["bearing_clearance_mm"] = round(0.22 + mag * 0.34, 3)
            temperature_c = round(t_max + 14.0 + mag * 32.0, 1)
            vibration_mm_s = round(v_max * (1.4 + mag * 1.1), 2)
            lubrication_state = "contaminated"
            _activate_lamp(warning_lamps, "LAMP_TEMP", "ALARM", "red")
            _activate_lamp(warning_lamps, "LAMP_VIB", "ALARM", "red")
            _activate_lamp(warning_lamps, "LAMP_FAULT", "ALARM", "red")

        elif fault_type == FaultTypeEnum.PRESSURE_SEAL_FAILURE.value:
            pressure_bar = round(max(0.5, p_min - (p_max - p_min) * (0.35 + mag * 0.45)), 2)
            component_metrics["crack_length_mm"] = round(11.0 + mag * 25.0, 1)
            component_metrics["crack_depth_mm"] = round(1.5 + mag * 3.8, 2)
            component_metrics["crack_location"] = "seal_housing_flange"
            temperature_c = round(t_max + 4.0 + mag * 15.0, 1)
            _activate_lamp(warning_lamps, "LAMP_PRESS", "ALARM", "red")
            _activate_lamp(warning_lamps, "LAMP_FAULT", "ALERT", "amber")

        elif fault_type == FaultTypeEnum.ALIGNMENT_VIBRATION_FAULT.value:
            component_metrics["shaft_offset_mm"] = round(0.26 + mag * 0.78, 3)
            component_metrics["shaft_angle_deg"] = round(0.38 + mag * 1.25, 3)
            component_metrics["bearing_spall_count"] = 1 if mag < 0.55 else 3
            component_metrics["bearing_clearance_mm"] = round(0.11 + mag * 0.2, 3)
            vibration_mm_s = round(v_max * (1.45 + mag * 1.05), 2)
            _activate_lamp(warning_lamps, "LAMP_VIB", "ALARM", "red")
            _activate_lamp(warning_lamps, "LAMP_FAULT", "ALERT", "amber")

    operating_conditions = {
        "current_rpm": current_rpm,
        "load_pct": load_pct,
        "runtime_hours": runtime_hours,
        "ambient_temp_c": ambient_temp_c,
        "lubrication_state": lubrication_state,
    }

    instrument_readings = {
        "pressure_bar": pressure_bar,
        "pressure_normal_min": p_min,
        "pressure_normal_max": p_max,
        "temperature_c": temperature_c,
        "temperature_normal_min": t_min,
        "temperature_normal_max": t_max,
        "vibration_mm_s": vibration_mm_s,
        "vibration_normal_max": v_max,
        "warning_lamps": warning_lamps,
    }

    return {
        "is_healthy": is_healthy,
        "fault_category": fault_category,
        "fault_type": fault_type,
        "intended_severity": intended_severity,
        "operating_conditions": operating_conditions,
        "instrument_readings": instrument_readings,
        "component_metrics": component_metrics,
    }


def _activate_lamp(lamps: List[Dict[str, Any]], lamp_id: str, state: str, color: str) -> None:
    for lamp in lamps:
        if lamp["id"] == lamp_id:
            lamp["state"] = state
            lamp["active"] = True
            lamp["color"] = color
            return
