import hashlib
import json

from src import local_store


def test_upload_versions_preserve_bytes_and_record_quality(tmp_path, monkeypatch):
    monkeypatch.setattr(local_store, "ROOT", tmp_path)
    payload = b"student_id,cgpa\nS001,8.1\n"
    report = {"rows": 1, "columns": 2, "valid": True, "missing_values": {},
              "duplicate_rows": 0, "duplicate_student_ids": 0, "errors": [], "warnings": []}
    version = local_store.archive_dataset(payload, "../unsafe upload.csv", report)
    saved = tmp_path / version["source_path"]
    assert saved.read_bytes() == payload
    assert version["sha256"] == hashlib.sha256(payload).hexdigest()
    assert version["quality_score"] == 100
    assert local_store.dataset_versions()[0]["valid"] is True


def test_saved_queries_and_prediction_history_are_persisted_without_profile(tmp_path, monkeypatch):
    monkeypatch.setattr(local_store, "ROOT", tmp_path)
    first = local_store.save_item("queries", "Branch summary", {"query": "SELECT branch FROM students"})
    changed = local_store.save_item("queries", "Branch summary", {"query": "SELECT branch, COUNT(*) FROM students GROUP BY branch"})
    assert first["id"] == changed["id"]
    assert len(local_store.saved_items("queries")) == 1
    entry = local_store.append_prediction_history("placement", {
        "model": "Model", "prediction": 1, "probability": 0.8, "disclaimer": "Not guaranteed",
        "student_name": "must not persist", "student_id": "S001"})
    assert "student_id" not in entry and "student_name" not in entry
    assert local_store.prediction_history()[0]["score"] == 0.8
