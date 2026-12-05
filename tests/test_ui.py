from pathlib import Path

from streamlit.testing.v1 import AppTest


def test_streamlit_app_renders_patient_001():
    app_path = Path(__file__).resolve().parent.parent / "app.py"
    at = AppTest.from_file(str(app_path)).run(timeout=15)
    assert not at.exception
    assert any(t.value == "MedMitra" for t in at.title)
    metrics = {m.label: m.value for m in at.metric}
    assert metrics["Patient ID"] == "P001"
    assert metrics["Raw Medicines"] == "4"
    assert metrics["Resolved Ingredients"] == "5 (4 unique)"
    markdown_text = "\n".join(m.value for m in at.markdown).lower()
    assert "triple whammy" in markdown_text
    assert "duplicate amlodipine" in markdown_text
    assert "prescribing cascade" in markdown_text
    assert "clinical decision-support prototype" in markdown_text
