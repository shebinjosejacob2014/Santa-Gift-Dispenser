from santa.config import load_config


def test_config_defaults():
    c = load_config("/nonexistent.yaml")
    assert c["servo"]["arm1_pin"] == 32 and c["servo"]["arm2_pin"] == 33
    assert c["servo"]["step_deg"] == 2 and c["servo"]["step_ms"] == 20 and c["servo"]["pause_ms"] == 500
    assert c["age"]["nudge_years"] == 5


def test_config_file_overrides(tmp_path):
    p = tmp_path / "c.yaml"
    p.write_text("servo:\n  step_ms: 30\n")
    c = load_config(str(p))
    assert c["servo"]["step_ms"] == 30 and c["servo"]["arm1_pin"] == 32
