import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

from app.main import app


BACKEND_DIR = Path(__file__).resolve().parent.parent
PROJECT_DIR = BACKEND_DIR.parent


def _setup_isolated_db(monkeypatch, tmp_path):
    from app import config, database
    import app.main as app_main
    from app.database.session import get_db

    test_db_path = tmp_path / "test_benchmark.db"
    test_gen_dir = tmp_path / "generated"
    test_ds_dir = tmp_path / "dataset"
    test_gen_dir.mkdir(parents=True, exist_ok=True)
    test_ds_dir.mkdir(parents=True, exist_ok=True)

    monkeypatch.setattr(config.settings, "generated_dir", test_gen_dir)
    monkeypatch.setattr(config.settings, "dataset_dir", test_ds_dir)

    test_engine = create_engine(
        f"sqlite:///{test_db_path.as_posix()}",
        connect_args={"check_same_thread": False},
    )
    TestSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=test_engine)

    monkeypatch.setattr(database.session, "engine", test_engine)
    monkeypatch.setattr(database.session, "SessionLocal", TestSessionLocal)
    monkeypatch.setattr(app_main, "engine", test_engine)
    monkeypatch.setattr(app_main, "SessionLocal", TestSessionLocal)

    def _override_get_db():
        db = TestSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = _override_get_db
    return TestSessionLocal, test_gen_dir


def test_end_to_end_benchmark_pipeline(monkeypatch, tmp_path):
    _setup_isolated_db(monkeypatch, tmp_path)
    try:
        with TestClient(app) as client:
            health = client.get("/api/v1/health")
            assert health.status_code == 200
            hdata = health.json()
            assert hdata["status"] == "ok"
            assert hdata["database_connected"] is True
            assert hdata["scenario_count"] == 30

            stats = client.get("/api/v1/dashboard/stats").json()
            assert stats["total_scenarios"] == 30
            assert stats["validated_scenarios"] == 30
            assert stats["invalid_scenarios"] == 0
            assert stats["total_evaluations"] == 0

            for dom in ("component_deterioration", "instrument_interpretation", "maintenance_reasoning"):
                res = client.get(f"/api/v1/scenarios?domain={dom}")
                assert res.status_code == 200
                assert len(res.json()) == 10

            scenarios = client.get("/api/v1/scenarios").json()
            target_id = scenarios[0]["id"]
            detail = client.get(f"/api/v1/scenarios/{target_id}").json()
            assert len(detail["evidences"]) >= 2
            assert len(detail["tasks"]) >= 3
            for ev in detail["evidences"]:
                assert Path(ev["file_path"]).exists()

            val_res = client.post("/api/v1/validation/run")
            assert val_res.status_code == 200
            vdata = val_res.json()
            assert vdata["invalid_samples"] == 0
            assert vdata["valid_samples"] == 30

            task = detail["tasks"][0]
            eval_res = client.post(
                "/api/v1/evaluation/submit",
                json={
                    "model_name": "Test-Verifier-v1",
                    "scenario_id": target_id,
                    "task_id": task["id"],
                    "submitted_response": task["expected_answer"],
                },
            )
            assert eval_res.status_code == 200
            assert eval_res.json()["is_correct"] is True

            agg = client.get("/api/v1/evaluation/results").json()
            assert agg["metrics"]["total_evaluations"] == 1
            assert agg["metrics"]["models_evaluated"] == ["Test-Verifier-v1"]

            exp_json = client.get("/api/v1/export/json")
            assert exp_json.status_code == 200
            assert json.loads(exp_json.text)["scenario_count"] == 30

            exp_csv = client.get("/api/v1/export/csv")
            assert exp_csv.status_code == 200
            assert "scenario_id,seed,domain" in exp_csv.text

            exp_zip = client.get("/api/v1/export/package")
            assert exp_zip.status_code == 200
            assert len(exp_zip.content) > 1000
    finally:
        app.dependency_overrides.clear()


def test_visual_determinism_across_processes(tmp_path):
    """Verify identical visuals across separate Python processes with distinct PYTHONHASHSEED."""
    script = """
import hashlib, json, sys
from pathlib import Path
from app.config import settings
from app.engines.visual_engine import generate_scenario_visuals

out_root = Path(sys.argv[1])
settings.generated_dir = out_root
out_root.mkdir(parents=True, exist_ok=True)

mc = {"gear_teeth": 22, "bearing_type": "SKF-32216"}
oc = {"current_rpm": 1480, "load_pct": 75.0, "lubrication_state": "nominal"}
inst = {
    "pressure_bar": 5.1, "pressure_normal_min": 3.5, "pressure_normal_max": 6.5,
    "temperature_c": 62.0, "temperature_normal_min": 42.0, "temperature_normal_max": 78.0,
    "vibration_mm_s": 2.1, "vibration_normal_max": 4.2, "warning_lamps": [],
}
comp = {
    "tooth_wear_pct": 3.0, "chipped_teeth_count": 0,
    "bearing_spall_count": 0, "bearing_clearance_mm": 0.04,
    "crack_length_mm": 22.5, "crack_depth_mm": 3.1, "crack_location": "housing_flange",
    "shaft_offset_mm": 0.02, "shaft_angle_deg": 0.03,
}
evs = generate_scenario_visuals(
    scenario_id="SCN-CD-9999-DET",
    seed=9999,
    domain="component_deterioration",
    machine_type="Planetary Gearbox",
    machine_config=mc,
    operating_conditions=oc,
    instrument_readings=inst,
    component_metrics=comp,
    fault_type="surface_crack",
    is_healthy=False,
)
hashes = {ev["evidence_type"]: hashlib.sha256(Path(ev["file_path"]).read_bytes()).hexdigest() for ev in evs}
print(json.dumps(hashes, sort_keys=True))
"""
    dir_a = tmp_path / "proc_a"
    dir_b = tmp_path / "proc_b"

    env_a = {**os.environ, "PYTHONHASHSEED": "101"}
    env_b = {**os.environ, "PYTHONHASHSEED": "98765"}

    res_a = subprocess.run(
        [sys.executable, "-c", script, str(dir_a)],
        cwd=str(BACKEND_DIR),
        env=env_a,
        capture_output=True,
        text=True,
        check=True,
    )
    res_b = subprocess.run(
        [sys.executable, "-c", script, str(dir_b)],
        cwd=str(BACKEND_DIR),
        env=env_b,
        capture_output=True,
        text=True,
        check=True,
    )
    hashes_a = json.loads(res_a.stdout.strip())
    hashes_b = json.loads(res_b.stdout.strip())
    assert hashes_a == hashes_b
    assert "surface_crack" in hashes_a


def test_evaluation_accuracy_and_negation(monkeypatch, tmp_path):
    TestSessionLocal, _ = _setup_isolated_db(monkeypatch, tmp_path)
    try:
        with TestClient(app) as client:
            scenarios = client.get("/api/v1/scenarios").json()
            worn_gear_scn = next(s for s in scenarios if s["fault_type"] == "worn_gear")
            healthy_scn = next(s for s in scenarios if s["is_healthy"])
            low_sev_scn = next(
                (s for s in scenarios if s["fault_severity"] == "low"),
                worn_gear_scn,
            )

            wg_tasks = client.get(f"/api/v1/scenarios/{worn_gear_scn['id']}/tasks").json()
            wg_fault_task = next(t for t in wg_tasks if t["task_type"] == "fault_identification")
            wg_sev_task = next(t for t in wg_tasks if t["task_type"] == "severity_assessment")

            h_tasks = client.get(f"/api/v1/scenarios/{healthy_scn['id']}/tasks").json()
            h_fault_task = next(t for t in h_tasks if t["task_type"] == "fault_identification")

            # 1. Correctly identifying a fault
            r1 = client.post(
                "/api/v1/evaluation/submit",
                json={
                    "model_name": "Audit-Model",
                    "scenario_id": worn_gear_scn["id"],
                    "task_id": wg_fault_task["id"],
                    "submitted_response": f"Worn gear detected, severity: {worn_gear_scn['fault_severity']}.",
                },
            ).json()
            assert r1["is_correct"] is True
            assert r1["false_positive"] is False

            # 2. Correctly identifying a healthy machine
            r2 = client.post(
                "/api/v1/evaluation/submit",
                json={
                    "model_name": "Audit-Model",
                    "scenario_id": healthy_scn["id"],
                    "task_id": h_fault_task["id"],
                    "submitted_response": "Healthy normal operation with no fault detected.",
                },
            ).json()
            assert r2["is_correct"] is True
            assert r2["false_positive"] is False

            # 3. Negated fault descriptions on healthy machine must NOT become false positives
            r3 = client.post(
                "/api/v1/evaluation/submit",
                json={
                    "model_name": "Audit-Model",
                    "scenario_id": healthy_scn["id"],
                    "task_id": h_fault_task["id"],
                    "submitted_response": "There is no worn gear and there is no surface crack; machine is healthy normal.",
                },
            ).json()
            assert r3["is_correct"] is True
            assert r3["false_positive"] is False

            # 4. Negated fault description on faulty machine must NOT get credit
            r4 = client.post(
                "/api/v1/evaluation/submit",
                json={
                    "model_name": "Audit-Model",
                    "scenario_id": worn_gear_scn["id"],
                    "task_id": wg_fault_task["id"],
                    "submitted_response": "No worn gear observed; assembly is normal.",
                },
            ).json()
            assert r4["is_correct"] is False

            # 5. Incorrect fault claims (wrong fault on faulty, and fault claimed on healthy)
            r5 = client.post(
                "/api/v1/evaluation/submit",
                json={
                    "model_name": "Audit-Model",
                    "scenario_id": worn_gear_scn["id"],
                    "task_id": wg_fault_task["id"],
                    "submitted_response": "Surface crack detected on housing flange.",
                },
            ).json()
            assert r5["is_correct"] is False

            r6 = client.post(
                "/api/v1/evaluation/submit",
                json={
                    "model_name": "Audit-Model",
                    "scenario_id": healthy_scn["id"],
                    "task_id": h_fault_task["id"],
                    "submitted_response": "Damaged bearing with spalling detected.",
                },
            ).json()
            assert r6["is_correct"] is False
            assert r6["false_positive"] is True

            # 6. Severity mismatch & 'high' collision check
            wrong_sev = "low" if worn_gear_scn["fault_severity"] != "low" else "critical"
            r7 = client.post(
                "/api/v1/evaluation/submit",
                json={
                    "model_name": "Audit-Model",
                    "scenario_id": worn_gear_scn["id"],
                    "task_id": wg_sev_task["id"],
                    "submitted_response": f"Severity: {wrong_sev}.",
                },
            ).json()
            assert r7["is_correct"] is False

            low_tasks = client.get(f"/api/v1/scenarios/{low_sev_scn['id']}/tasks").json()
            low_sev_task = next(t for t in low_tasks if t["task_type"] == "severity_assessment")
            r8 = client.post(
                "/api/v1/evaluation/submit",
                json={
                    "model_name": "Audit-Model",
                    "scenario_id": low_sev_scn["id"],
                    "task_id": low_sev_task["id"],
                    "submitted_response": f"High confidence based on high temperature context; severity is {low_sev_scn['fault_severity']}.",
                },
            ).json()
            assert r8["is_correct"] is True

            # 7. Unrelated words containing fault-related substrings ('gearhead', 'cracker', 'slow')
            r9 = client.post(
                "/api/v1/evaluation/submit",
                json={
                    "model_name": "Audit-Model",
                    "scenario_id": healthy_scn["id"],
                    "task_id": h_fault_task["id"],
                    "submitted_response": "The gearhead and slow belt near the cracker station show healthy normal state with no fault.",
                },
            ).json()
            assert r9["is_correct"] is True
            assert r9["false_positive"] is False
    finally:
        app.dependency_overrides.clear()


def test_validation_engine_catches_all_corruptions(monkeypatch, tmp_path):
    TestSessionLocal, _ = _setup_isolated_db(monkeypatch, tmp_path)
    from app.engines.validation_engine import find_orphan_records, validate_single_scenario
    from app.models.entities import ReasoningTaskRecord, ScenarioRecord, VisualEvidenceRecord

    try:
        with TestClient(app) as client:
            # Ensure initial seed completed
            assert client.get("/api/v1/health").json()["scenario_count"] == 30

        db = TestSessionLocal()
        try:
            scn = db.query(ScenarioRecord).filter(ScenarioRecord.is_healthy == False).first()
            healthy = db.query(ScenarioRecord).filter(ScenarioRecord.is_healthy == True).first()

            # Baseline valid
            assert validate_single_scenario(db, scn) == []
            assert validate_single_scenario(db, healthy) == []

            # 1. Missing visual file
            ev0 = scn.evidences[0]
            orig_path = ev0.file_path
            ev0.file_path = str(tmp_path / "does_not_exist.png")
            errs = validate_single_scenario(db, scn)
            assert any("Missing or empty visual evidence file" in e for e in errs)
            ev0.file_path = orig_path

            # 2. Stored vs recomputed expected_evidence_ids mismatch
            orig_gt = dict(scn.ground_truth)
            scn.ground_truth = {**orig_gt, "expected_evidence_ids": ["WRONG-EV-ID"]}
            errs = validate_single_scenario(db, scn)
            assert any("expected_evidence_ids" in e for e in errs)
            scn.ground_truth = orig_gt

            # 3. Visual metadata_snapshot inconsistency
            orig_snap = dict(ev0.metadata_snapshot)
            ev0.metadata_snapshot = {"corrupted_key": -999}
            errs = validate_single_scenario(db, scn)
            assert any("metadata_snapshot" in e for e in errs)
            ev0.metadata_snapshot = orig_snap

            # 4. Healthy scenario with fault label / severity
            orig_fault = healthy.fault_type
            healthy.fault_type = "worn_gear"
            errs = validate_single_scenario(db, healthy)
            assert any("Healthy scenario contains fault label" in e for e in errs)
            healthy.fault_type = orig_fault

            # 5. Orphan task and orphan visual detection (disable FK pragma temporarily to inject orphan rows)
            db.execute(text("PRAGMA foreign_keys=OFF"))
            db.add(
                ReasoningTaskRecord(
                    id="ORPHAN-TSK-1",
                    scenario_id="NONEXISTENT-SCN",
                    task_type="fault_identification",
                    difficulty="easy",
                    question="Orphan?",
                    expected_answer="None",
                    expected_labels={},
                    evidence_references=[],
                    evaluation_criteria={},
                    reasoning_explanation="Orphan test",
                )
            )
            db.add(
                VisualEvidenceRecord(
                    id="ORPHAN-EV-1",
                    scenario_id="NONEXISTENT-SCN",
                    evidence_type="pressure_gauge",
                    title="Orphan Gauge",
                    file_path="/tmp/orphan.svg",
                    relative_url="/generated/orphan.svg",
                    file_format="svg",
                    width=800,
                    height=520,
                    metadata_snapshot={},
                )
            )
            db.commit()

            orphans = find_orphan_records(db)
            assert "ORPHAN-TSK-1" in orphans["orphan_task_ids"]
            assert "ORPHAN-EV-1" in orphans["orphan_visual_ids"]
        finally:
            db.close()
    finally:
        app.dependency_overrides.clear()


def test_config_paths_from_both_working_directories():
    """Verify relative .env paths resolve identically from repo root and from backend/."""
    probe = (
        "import json; "
        "from app.config import Settings; "
        "s = Settings("
        "database_url='sqlite:///./backend/the_last_operator.db', "
        "generated_dir='./backend/generated', "
        "dataset_dir='./dataset'"
        "); "
        "print(json.dumps({'db': s.database_url, 'gen': str(s.generated_dir), 'ds': str(s.dataset_dir)}))"
    )
    env_root = {**os.environ, "PYTHONPATH": str(BACKEND_DIR)}
    res_root = subprocess.run(
        [sys.executable, "-c", probe],
        cwd=str(PROJECT_DIR),
        env=env_root,
        capture_output=True,
        text=True,
        check=True,
    )
    res_backend = subprocess.run(
        [sys.executable, "-c", probe],
        cwd=str(BACKEND_DIR),
        env=os.environ,
        capture_output=True,
        text=True,
        check=True,
    )
    assert json.loads(res_root.stdout.strip()) == json.loads(res_backend.stdout.strip())


def test_gemini_unconfigured_and_anti_leakage(monkeypatch, tmp_path):
    from app import config
    TestSessionLocal, _ = _setup_isolated_db(monkeypatch, tmp_path)
    monkeypatch.setattr(config.settings, "gemini_api_key", "")

    from app.engines.inference_engine import build_anti_leakage_prompt
    from app.models.entities import ScenarioRecord

    try:
        with TestClient(app) as client:
            prov = client.get("/api/v1/models/providers").json()
            assert prov[0]["provider"] == "gemini"
            assert prov[0]["configured"] is False
            assert prov[0]["configuration_status"] == "unconfigured"

            models = client.get("/api/v1/models/available").json()
            assert any(m["model_name"] == "gemini-4-hydrogen" for m in models)
            assert all(m["configuration_status"] == "unconfigured" for m in models)

            db = TestSessionLocal()
            scn = db.query(ScenarioRecord).filter(ScenarioRecord.is_healthy == False).first()
            task = scn.tasks[0]
            prompt = build_anti_leakage_prompt(scn, task)
            # Prompt must NEVER leak hidden ground truth or fault answers
            assert scn.fault_type not in prompt
            assert f"severity: {scn.fault_severity}" not in prompt.lower()
            assert task.expected_answer not in prompt
            assert scn.ground_truth["summary_answer"] not in prompt
            db.close()

            # Unconfigured inference must fail cleanly and never fabricate mock output
            run_resp = client.post(
                "/api/v1/inference/run",
                json={
                    "scenario_id": scn.id,
                    "task_id": task.id,
                    "provider": "gemini",
                    "model_name": "gemini-4-hydrogen",
                    "auto_evaluate": True,
                },
            )
            assert run_resp.status_code == 200
            rdata = run_resp.json()
            assert rdata["run"]["execution_status"] == "failed"
            assert "GEMINI_API_KEY" in (rdata["run"]["error_message"] or "")
            assert rdata["response"] is None
            assert rdata["evaluation"] is None
    finally:
        app.dependency_overrides.clear()


def test_inference_orchestration_svg_rasterizer_and_exports(monkeypatch, tmp_path):
    import io
    import zipfile
    from app.engines.inference_engine import execute_single_inference
    from app.engines.scenario_engine import _assign_split
    from app.models.entities import ScenarioRecord
    from app.providers.base import ImagePayload, InferenceResult, ModelAdapter

    class _StubVisionAdapter(ModelAdapter):
        provider_id = "gemini"

        def is_configured(self) -> bool:
            return True

        def list_models(self):
            return []

        def run_multimodal_inference(self, model_name: str, prompt: str, images: list[ImagePayload]) -> InferenceResult:
            assert len(images) >= 2
            for im in images:
                assert im.mime_type == "image/png"
                assert im.data_bytes[:8] == b"\x89PNG\r\n\x1a\n"
            return InferenceResult(
                raw_text=self._canned_answer,
                parsed_json={"stub": True},
                token_usage={"input_tokens": 120, "output_tokens": 24, "total_tokens": 144},
                latency_ms=42.5,
                model_version=model_name,
            )

    TestSessionLocal, _ = _setup_isolated_db(monkeypatch, tmp_path)
    try:
        with TestClient(app) as client:
            assert client.get("/api/v1/health").json()["scenario_count"] == 30

            db = TestSessionLocal()
            scn = db.query(ScenarioRecord).filter(ScenarioRecord.domain == "instrument_interpretation").first()
            task = scn.tasks[0]
            adapter = _StubVisionAdapter()
            adapter._canned_answer = task.expected_answer

            res = execute_single_inference(
                db=db,
                scenario_id=scn.id,
                task_id=task.id,
                provider="gemini",
                model_name="gemini-4-hydrogen",
                auto_evaluate=True,
                adapter_override=adapter,
            )
            assert res["run"].execution_status == "completed"
            assert res["response"].token_usage["total_tokens"] == 144
            assert res["evaluation"].submission_source == "model_inference"
            assert res["evaluation"].run_id == res["run"].id
            assert res["evaluation"].is_correct is True
            db.close()

            # Verify split family consistency (leakage prevention)
            assert _assign_split(5101) == _assign_split(5125)

            # Verify images-only ZIP and evaluation export endpoints
            img_zip = client.get("/api/v1/export/images")
            assert img_zip.status_code == 200
            with zipfile.ZipFile(io.BytesIO(img_zip.content), "r") as zf:
                assert len(zf.namelist()) >= 90
                assert all(name.startswith("images/") for name in zf.namelist())

            eval_exp = client.get("/api/v1/export/evaluations")
            assert eval_exp.status_code == 200
            ej = eval_exp.json()
            assert ej["metrics"]["total_evaluations"] == 1
            assert ej["evaluations"][0]["submission_source"] == "model_inference"
    finally:
        app.dependency_overrides.clear()


def test_render_persistent_storage_cors_and_health_safety(monkeypatch, tmp_path):
    """Verify DATA_DIR persistent mapping, ALLOWED_ORIGINS parsing, and secret-free health check."""
    from app.config import Settings

    mount_dir = tmp_path / "var_data"
    monkeypatch.setenv("ALLOWED_ORIGINS", "https://the-last-operator.vercel.app, *, http://localhost:5173/")
    s = Settings(
        _env_file=None,
        data_dir=mount_dir,
        gemini_api_key="dummy-secret-should-never-leak",
    )
    assert s.database_url == f"sqlite:///{(mount_dir / 'the_last_operator.db').as_posix()}"
    assert s.generated_dir == mount_dir / "generated"
    assert s.dataset_dir == mount_dir / "dataset"
    assert s.export_dir == mount_dir / "exports"
    # Wildcard '*' stripped; trailing slash normalized
    assert s.cors_origin_list == [
        "https://the-last-operator.vercel.app",
        "http://localhost:5173",
    ]

    # Ensure /api/v1/health never leaks secrets or internal paths
    with TestClient(app) as client:
        h = client.get("/api/v1/health")
        assert h.status_code == 200
        body_text = h.text
        assert "dummy-secret-should-never-leak" not in body_text
        assert "gemini_api_key" not in body_text
        assert "C:" not in body_text and "D:" not in body_text and "/var/data" not in body_text

