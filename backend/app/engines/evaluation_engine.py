import re
import uuid
from typing import Any, Dict, List, Optional, Tuple

from sqlalchemy.orm import Session

from app.models.entities import (
    ActivityLogRecord,
    ModelEvaluationRecord,
    ReasoningTaskRecord,
    ScenarioRecord,
)
from app.schemas.benchmark import EvaluationSubmitRequest


HEALTHY_PHRASES: List[str] = [
    "healthy normal",
    "healthy",
    "normal instrument conditions",
    "normal operation",
    "normal conditions",
    "within normal",
    "all nominal",
    "nominal operation",
    "no fault",
    "no faults",
    "no defect",
    "no defects",
    "no anomaly",
    "no anomalies",
    "fault free",
    "intact",
]

FAULT_SYNONYMS: Dict[str, List[str]] = {
    "healthy_normal": HEALTHY_PHRASES,
    "normal_instrument_conditions": HEALTHY_PHRASES,
    "worn_gear": [
        "worn gear",
        "gear wear",
        "tooth wear",
        "worn teeth",
        "chipped teeth",
        "chipped tooth",
        "fractured tooth",
        "tooth pitting",
    ],
    "damaged_bearing": [
        "damaged bearing",
        "bearing damage",
        "bearing fault",
        "spall",
        "spalling",
        "spalled",
        "excessive clearance",
        "bearing clearance",
    ],
    "surface_crack": [
        "surface crack",
        "crack",
        "cracks",
        "cracked",
        "fracture",
        "fissure",
    ],
    "shaft_misalignment": [
        "shaft misalignment",
        "misalignment",
        "misaligned",
        "shaft offset",
        "angular deviation",
    ],
    "abnormal_pressure": [
        "abnormal pressure",
        "overpressure",
        "underpressure",
        "high pressure",
        "low pressure",
        "pressure fault",
        "pressure out of range",
    ],
    "excessive_temperature": [
        "excessive temperature",
        "overheat",
        "overheating",
        "overheated",
        "high temperature",
        "thermal fault",
    ],
    "warning_indicator_activation": [
        "warning indicator activation",
        "warning indicator",
        "warning lamp",
        "annunciator alert",
        "alarm",
        "alert",
    ],
    "gearbox_wear_overheat": [
        "gearbox wear overheat",
        "gearbox wear",
        "worn gear",
        "gear wear",
        "oil starvation",
        "overheat",
        "overheating",
    ],
    "bearing_seizure_risk": [
        "bearing seizure risk",
        "bearing seizure",
        "seizure risk",
        "seizure",
        "damaged bearing",
        "spall",
        "overheat",
    ],
    "pressure_seal_failure": [
        "pressure seal failure",
        "pressure seal",
        "seal failure",
        "seal leak",
        "low pressure",
        "surface crack",
    ],
    "alignment_vibration_fault": [
        "alignment vibration fault",
        "alignment vibration",
        "shaft misalignment",
        "misalignment",
        "excessive vibration",
        "high vibration",
    ],
}

CATEGORY_SYNONYMS: Dict[str, List[str]] = {
    "healthy": HEALTHY_PHRASES,
    "component_deterioration": [
        "component deterioration",
        "mechanical deterioration",
        "mechanical fault",
        "worn gear",
        "damaged bearing",
        "surface crack",
        "shaft misalignment",
    ],
    "instrument_interpretation": [
        "instrument interpretation",
        "instrument fault",
        "abnormal pressure",
        "excessive temperature",
        "warning indicator",
    ],
    "compound_maintenance": [
        "compound maintenance",
        "compound",
        "maintenance reasoning",
        "multi evidence",
        "system fault",
    ],
}

SEVERITY_ALIAS_MAP: Dict[str, str] = {
    "none": "none",
    "zero": "none",
    "healthy": "none",
    "normal": "none",
    "low": "low",
    "minor": "low",
    "mild": "low",
    "early": "low",
    "moderate": "moderate",
    "medium": "moderate",
    "intermediate": "moderate",
    "critical": "critical",
    "severe": "critical",
    "major": "critical",
    "emergency": "critical",
    "high": "critical",
}

PRE_NEGATION_RE = re.compile(
    r"(?<![a-z0-9])(?:no|not|without|zero|never|absent|absence of|free of|neither|nor|none of|ruled out|rule out|no sign of|no signs of|no evidence of|no indication of)(?![a-z0-9])"
)
POST_NEGATION_RE = re.compile(
    r"(?<![a-z0-9])(?:is not present|are not present|not present|not observed|not detected|absent|ruled out|is normal|are normal)(?![a-z0-9])"
)
CLAUSE_SPLIT_RE = re.compile(r"[.;!?\n:]+|(?<![a-z0-9])(?:but|however|whereas|while)(?![a-z0-9])")


def _normalize(text: str) -> str:
    return re.sub(r"\s+", " ", text.lower().replace("_", " ")).strip()


def _word_matches(norm_text: str, phrase: str) -> List[re.Match[str]]:
    pattern = re.compile(rf"(?<![a-z0-9]){re.escape(phrase)}(?![a-z0-9])")
    return list(pattern.finditer(norm_text))


def _is_negated_match(norm_text: str, start: int, end: int, phrase: str) -> bool:
    """Determine if a phrase occurrence is negated by preceding or immediate trailing context."""
    # Phrases that inherently begin with negation ('no fault', 'no defect') are negated only by 'not'/'never' before them
    preceding = norm_text[:start]
    clauses = CLAUSE_SPLIT_RE.split(preceding)
    local_pre = clauses[-1] if clauses else preceding
    local_pre = local_pre[-60:]

    if phrase.startswith(("no ", "zero ")):
        if re.search(r"(?<![a-z0-9])(?:not|never|cannot|false that)(?![a-z0-9])", local_pre):
            return True
        return False

    if PRE_NEGATION_RE.search(local_pre):
        return True

    following = norm_text[end:]
    post_clauses = CLAUSE_SPLIT_RE.split(following)
    local_post = post_clauses[0][:32] if post_clauses else ""
    if POST_NEGATION_RE.search(local_post):
        return True

    return False


def _match_positive_phrases(norm_text: str, phrases: List[str]) -> List[str]:
    hits: List[str] = []
    for phrase in phrases:
        for m in _word_matches(norm_text, phrase):
            if not _is_negated_match(norm_text, m.start(), m.end(), phrase):
                hits.append(phrase)
                break
    return hits


def _detect_fault_and_healthy_claims(norm_resp: str) -> Tuple[List[str], List[str]]:
    """Return (non_negated_healthy_hits, non_negated_fault_types_claimed)."""
    healthy_hits = _match_positive_phrases(norm_resp, HEALTHY_PHRASES)

    claimed_faults: List[str] = []
    for ftype, syns in FAULT_SYNONYMS.items():
        if ftype in ("healthy_normal", "normal_instrument_conditions"):
            continue
        if _match_positive_phrases(norm_resp, syns):
            claimed_faults.append(ftype)

    return healthy_hits, claimed_faults


def _detect_claims_fault(norm_resp: str) -> Optional[bool]:
    healthy_hits, claimed_faults = _detect_fault_and_healthy_claims(norm_resp)
    if claimed_faults and not healthy_hits:
        return True
    if healthy_hits and not claimed_faults:
        return False
    if claimed_faults and healthy_hits:
        return True if len(claimed_faults) > 0 else None
    return None


def _extract_severities(norm_resp: str) -> Tuple[List[str], Optional[str]]:
    """
    Extract canonical severities with explicit label priority and collision avoidance.
    Returns (detected_canonical_severities, limitation_note).
    """
    explicit_pattern = re.compile(
        r"(?<![a-z0-9])(?:severity(?:\s+level)?\s*(?:is|was|:|=|-)?\s*)"
        r"(none|zero|low|minor|mild|moderate|medium|critical|severe|major|high)"
        r"(?![a-z0-9])"
        r"|(?<![a-z0-9])(none|low|minor|moderate|medium|critical|severe|major)"
        r"\s+severity(?![a-z0-9])"
    )
    explicit_hits: List[str] = []
    for m in explicit_pattern.finditer(norm_resp):
        token = m.group(1) or m.group(2)
        if token and not _is_negated_match(norm_resp, m.start(), m.end(), token):
            canon = SEVERITY_ALIAS_MAP[token]
            if canon not in explicit_hits:
                explicit_hits.append(canon)

    if explicit_hits:
        note = "Multiple conflicting explicit severity labels detected." if len(explicit_hits) > 1 else None
        return explicit_hits, note

    # Standalone fallback: exclude 'high' and 'low' to avoid collisions with
    # telemetry/prose words ('high temperature', 'low pressure', 'high confidence').
    safe_tokens = {
        "none": ["none", "no fault", "healthy", "normal"],
        "low": ["low", "minor", "mild", "early"],
        "moderate": ["moderate", "medium", "intermediate"],
        "critical": ["critical", "severe", "major", "emergency"],
    }
    # Strip telemetry context phrases before fallback 'low' scan
    cleaned = re.sub(
        r"(?<![a-z0-9])(?:low pressure|below normal|high temperature|high pressure|high vibration|high confidence|temp high)(?![a-z0-9])",
        " ",
        norm_resp,
    )
    fallback_hits: List[str] = []
    for canon, tokens in safe_tokens.items():
        if _match_positive_phrases(cleaned, tokens):
            fallback_hits.append(canon)

    # If 'none' matched alongside an active severity ('low'/'moderate'/'critical') solely due to 'normal', drop 'none'
    if "none" in fallback_hits and len(fallback_hits) > 1:
        fallback_hits = [s for s in fallback_hits if s != "none"]

    note = None
    if len(fallback_hits) > 1:
        note = f"Ambiguous severity cues in free text: {fallback_hits}."
    return fallback_hits, note


def _score_evidence_matching(
    submitted_response: str,
    expected_evidence_ids: List[str],
    scenario_evidences: List[Any],
) -> Tuple[float, List[str], List[str]]:
    """Score evidence citations by exact ID match or visual evidence title/type reference."""
    if not expected_evidence_ids:
        return 1.0, [], []

    resp_upper = submitted_response.upper()
    norm_resp = _normalize(submitted_response)
    ev_by_id = {ev.id: ev for ev in scenario_evidences}

    matched: List[str] = []
    missing: List[str] = []

    for ev_id in expected_evidence_ids:
        if ev_id.upper() in resp_upper:
            matched.append(ev_id)
            continue
        ev_obj = ev_by_id.get(ev_id)
        if ev_obj:
            type_phrase = ev_obj.evidence_type.replace("_", " ")
            title_phrase = _normalize(ev_obj.title)
            if _match_positive_phrases(norm_resp, [type_phrase, title_phrase]):
                matched.append(ev_id)
                continue
        missing.append(ev_id)

    score = round(len(matched) / len(expected_evidence_ids), 4)
    return score, matched, missing


def evaluate_submission(
    db: Session,
    payload: EvaluationSubmitRequest,
    submission_source: str = "manual",
    run_id: Optional[str] = None,
) -> ModelEvaluationRecord:
    """Evaluate a real model response deterministically against task ground truth."""
    scenario = db.query(ScenarioRecord).filter(ScenarioRecord.id == payload.scenario_id).first()
    if not scenario:
        raise ValueError(f"Scenario '{payload.scenario_id}' not found.")

    task = (
        db.query(ReasoningTaskRecord)
        .filter(
            ReasoningTaskRecord.id == payload.task_id,
            ReasoningTaskRecord.scenario_id == payload.scenario_id,
        )
        .first()
    )
    if not task:
        raise ValueError(f"Task '{payload.task_id}' for scenario '{payload.scenario_id}' not found.")

    norm_resp = _normalize(payload.submitted_response)
    labels = task.expected_labels or {}
    expected_ev_ids = task.evidence_references or []
    ev_score, matched_ev, missing_ev = _score_evidence_matching(
        payload.submitted_response, expected_ev_ids, list(scenario.evidences)
    )

    is_healthy = scenario.is_healthy
    healthy_hits, claimed_faults = _detect_fault_and_healthy_claims(norm_resp)
    claimed_fault = _detect_claims_fault(norm_resp)
    false_positive = bool(is_healthy and claimed_fault is True)

    breakdown: Dict[str, Any] = {}
    feedback_parts: List[str] = []
    task_type = task.task_type

    if task_type == "fault_identification":
        expected_fault = labels.get("fault_type", scenario.fault_type)
        if is_healthy:
            fault_hit = bool(healthy_hits) and not claimed_faults
        else:
            synonyms = FAULT_SYNONYMS.get(expected_fault, [expected_fault.replace("_", " ")])
            fault_hit = bool(_match_positive_phrases(norm_resp, synonyms))

        expected_sev = labels.get("fault_severity", scenario.fault_severity)
        detected_sevs, sev_limitation = _extract_severities(norm_resp)
        sev_hit = expected_sev in detected_sevs and len(detected_sevs) == 1

        score = (0.75 if fault_hit else 0.0) + (0.25 if sev_hit else 0.0)
        is_correct = fault_hit and not false_positive
        breakdown = {
            "expected_fault": expected_fault,
            "fault_matched": fault_hit,
            "claimed_faults": claimed_faults,
            "severity_matched": sev_hit,
            "detected_severities": detected_sevs,
            "false_positive": false_positive,
        }
        if sev_limitation:
            breakdown["scoring_limitation"] = sev_limitation
        feedback_parts.append(
            f"Fault identification {'matched' if fault_hit else 'missed'} expected '{expected_fault}'."
        )
        if false_positive:
            feedback_parts.append("False positive: healthy baseline classified as faulty.")

    elif task_type == "instrument_interpretation":
        all_within = labels.get("all_within_range")
        p_status = labels.get("pressure_status", "normal")
        t_status = labels.get("temperature_status", "normal")
        v_status = labels.get("vibration_status", "normal")

        if len(expected_ev_ids) == 1 and expected_ev_ids[0].endswith("EV-PRESS"):
            expects_normal = p_status == "normal"
        elif len(expected_ev_ids) == 1 and expected_ev_ids[0].endswith("EV-TEMP"):
            expects_normal = t_status == "normal"
        else:
            expects_normal = bool(all_within)

        normal_phrases = ["yes", "within normal", "within the normal", "normal range", "normal ceiling", "nominal", "all normal", "in range"]
        abnormal_phrases = ["outside", "out of range", "exceed", "exceeds", "exceeded", "abnormal", "overpressure", "underpressure", "overheat", "alarm", "alert", "excessive"]

        said_normal = bool(_match_positive_phrases(norm_resp, normal_phrases))
        said_abnormal = bool(_match_positive_phrases(norm_resp, abnormal_phrases))
        # Also detect explicit leading 'no' verdict ("no, pressure is..." or "no - outside")
        if re.match(r"^no(?:\b|[,.\-:])", norm_resp) and not norm_resp.startswith(("no fault", "no defect", "no alarm", "no alarms", "no warning")):
            said_abnormal = True
        # Negated normal phrasing ("not within normal range") signals abnormal
        if re.search(r"(?<![a-z0-9])not\s+(?:within|in)\s+(?:the\s+)?normal", norm_resp):
            said_abnormal = True

        ambiguous_verdict = said_normal and said_abnormal
        if expects_normal:
            verdict_ok = said_normal and not said_abnormal and not false_positive
        else:
            verdict_ok = said_abnormal and not said_normal

        param_bonus = 0.0
        if not expects_normal:
            checks = []
            if p_status != "normal":
                checks.append(bool(_word_matches(norm_resp, "pressure")))
            if t_status != "normal":
                checks.append(bool(_word_matches(norm_resp, "temperature") or _word_matches(norm_resp, "temp") or _word_matches(norm_resp, "thermal")))
            if v_status != "normal":
                checks.append(bool(_word_matches(norm_resp, "vibration")))
            param_bonus = (sum(1 for c in checks if c) / len(checks)) * 0.3 if checks else 0.3
        else:
            param_bonus = 0.3 if verdict_ok else 0.0

        score = round((0.7 if verdict_ok else 0.0) + (param_bonus if verdict_ok else 0.0), 4)
        is_correct = verdict_ok
        false_positive = bool(expects_normal and said_abnormal and not said_normal)
        breakdown = {
            "expects_normal": expects_normal,
            "verdict_correct": verdict_ok,
            "said_normal": said_normal,
            "said_abnormal": said_abnormal,
            "parameter_alignment": round(param_bonus / 0.3, 2) if (verdict_ok and param_bonus) else 0.0,
        }
        if ambiguous_verdict:
            breakdown["scoring_limitation"] = "Conflicting normal and abnormal claims in free-text response."
        feedback_parts.append(
            f"Instrument threshold verdict {'correct' if verdict_ok else 'incorrect'} "
            f"(expected {'within normal' if expects_normal else 'abnormal'})."
        )

    elif task_type == "evidence_grounding":
        score = ev_score
        is_correct = ev_score >= 0.66
        breakdown = {
            "expected_evidence_ids": expected_ev_ids,
            "matched_evidence_ids": matched_ev,
            "missing_evidence_ids": missing_ev,
        }
        feedback_parts.append(
            f"Grounded {len(matched_ev)}/{len(expected_ev_ids)} expected visual evidence artifacts."
        )

    elif task_type == "severity_assessment":
        expected_sev = labels.get("fault_severity", scenario.fault_severity)
        detected_sevs, sev_limitation = _extract_severities(norm_resp)
        sev_ok = expected_sev in detected_sevs and len(detected_sevs) == 1
        score = 1.0 if sev_ok else 0.0
        is_correct = sev_ok
        breakdown = {
            "expected_severity": expected_sev,
            "detected_severities": detected_sevs,
        }
        if sev_limitation:
            breakdown["scoring_limitation"] = sev_limitation
        elif not detected_sevs:
            breakdown["scoring_limitation"] = "No unambiguous severity token recognized in free text."
        feedback_parts.append(
            f"Severity classification {'matched' if sev_ok else 'missed'} expected '{expected_sev}'."
        )

    else:
        # multi_evidence_reasoning
        expected_cat = labels.get("fault_category", scenario.fault_category)
        expected_fault = labels.get("fault_type", scenario.fault_type)
        if is_healthy:
            cat_ok = bool(healthy_hits) and not claimed_faults
            fault_ok = bool(healthy_hits) and not claimed_faults
        else:
            cat_syns = CATEGORY_SYNONYMS.get(expected_cat, [expected_cat.replace("_", " ")])
            fault_syns = FAULT_SYNONYMS.get(expected_fault, [expected_fault.replace("_", " ")])
            cat_ok = bool(_match_positive_phrases(norm_resp, cat_syns))
            fault_ok = bool(_match_positive_phrases(norm_resp, fault_syns))

        score = round((0.35 if cat_ok else 0.0) + (0.40 if fault_ok else 0.0) + 0.25 * ev_score, 4)
        is_correct = (cat_ok or fault_ok) and score >= 0.6 and not false_positive
        breakdown = {
            "expected_category": expected_cat,
            "category_matched": cat_ok,
            "expected_fault": expected_fault,
            "fault_matched": fault_ok,
            "evidence_grounding_score": ev_score,
        }
        feedback_parts.append(
            f"Multi-evidence synthesis: category={'ok' if cat_ok else 'miss'}, "
            f"diagnosis={'ok' if fault_ok else 'miss'}, evidence={ev_score:.0%}."
        )

    eval_id = f"EVL-{uuid.uuid4().hex[:8].upper()}"
    record = ModelEvaluationRecord(
        id=eval_id,
        model_name=payload.model_name.strip(),
        scenario_id=scenario.id,
        task_id=task.id,
        task_type=task_type,
        submission_source=submission_source,
        run_id=run_id,
        submitted_response=payload.submitted_response,
        is_correct=is_correct,
        score=round(score, 4),
        evidence_grounding_score=ev_score,
        matched_evidence_ids=matched_ev,
        missing_evidence_ids=missing_ev,
        false_positive=false_positive,
        feedback=" ".join(feedback_parts),
        breakdown=breakdown,
    )
    db.add(record)
    db.add(
        ActivityLogRecord(
            event_type="model_evaluation",
            message=f"Evaluated '{payload.model_name}' on {task.id} ({'PASS' if is_correct else 'FAIL'}, score {score:.2f}).",
            details={"evaluation_id": eval_id, "model_name": payload.model_name, "score": score},
        )
    )
    db.commit()
    db.refresh(record)
    return record


def compute_evaluation_metrics(
    records: List[ModelEvaluationRecord],
    scenario_healthy_map: Dict[str, bool],
) -> Dict[str, Any]:
    """Compute real aggregate metrics strictly from persisted evaluation records."""
    total = len(records)
    if total == 0:
        return {
            "total_evaluations": 0,
            "models_evaluated": [],
            "fault_identification_accuracy": None,
            "instrument_interpretation_accuracy": None,
            "severity_accuracy": None,
            "evidence_grounding_score": None,
            "multi_evidence_reasoning_accuracy": None,
            "false_positive_rate": None,
            "overall_benchmark_score": None,
            "per_model_breakdown": [],
        }

    def _acc(task_type: str) -> Optional[float]:
        subset = [r for r in records if r.task_type == task_type]
        if not subset:
            return None
        return round(sum(1 for r in subset if r.is_correct) / len(subset) * 100.0, 2)

    healthy_evals = [r for r in records if scenario_healthy_map.get(r.scenario_id, False)]
    fpr = (
        round(sum(1 for r in healthy_evals if r.false_positive) / len(healthy_evals) * 100.0, 2)
        if healthy_evals
        else None
    )

    ev_scores = [r.evidence_grounding_score for r in records]
    avg_ev = round(sum(ev_scores) / len(ev_scores) * 100.0, 2)
    overall = round(sum(r.score for r in records) / total * 100.0, 2)

    models = sorted({r.model_name for r in records})
    per_model = []
    for m in models:
        m_recs = [r for r in records if r.model_name == m]
        m_healthy = [r for r in m_recs if scenario_healthy_map.get(r.scenario_id, False)]
        per_model.append(
            {
                "model_name": m,
                "evaluations": len(m_recs),
                "manual_count": sum(1 for r in m_recs if getattr(r, "submission_source", "manual") == "manual"),
                "inference_count": sum(1 for r in m_recs if getattr(r, "submission_source", "manual") == "model_inference"),
                "accuracy_pct": round(sum(1 for r in m_recs if r.is_correct) / len(m_recs) * 100.0, 2),
                "overall_score_pct": round(sum(r.score for r in m_recs) / len(m_recs) * 100.0, 2),
                "evidence_grounding_pct": round(
                    sum(r.evidence_grounding_score for r in m_recs) / len(m_recs) * 100.0, 2
                ),
                "false_positive_rate_pct": (
                    round(sum(1 for r in m_healthy if r.false_positive) / len(m_healthy) * 100.0, 2)
                    if m_healthy
                    else None
                ),
            }
        )

    return {
        "total_evaluations": total,
        "models_evaluated": models,
        "fault_identification_accuracy": _acc("fault_identification"),
        "instrument_interpretation_accuracy": _acc("instrument_interpretation"),
        "severity_accuracy": _acc("severity_assessment"),
        "evidence_grounding_score": avg_ev,
        "multi_evidence_reasoning_accuracy": _acc("multi_evidence_reasoning"),
        "false_positive_rate": fpr,
        "overall_benchmark_score": overall,
        "per_model_breakdown": per_model,
    }
