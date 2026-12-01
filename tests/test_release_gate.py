from __future__ import annotations


def test_release_gate_status_not_run(monkeypatch, tmp_path):
    import grandpa.platform.release_gate as release_gate

    monkeypatch.setattr(release_gate, "REPORT_PATH", tmp_path / "missing.json")

    status = release_gate.release_gate_status()

    assert status["overall_status"] == "NOT RUN"
    assert status["pass"] is False


