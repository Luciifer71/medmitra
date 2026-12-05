"""Root Streamlit entry point for MedMitra (loads app/streamlit_app.py without package shadowing)."""
import importlib.util
from pathlib import Path

_target = Path(__file__).resolve().parent / "app" / "streamlit_app.py"
_spec = importlib.util.spec_from_file_location("medmitra_streamlit_app", _target)
assert _spec is not None and _spec.loader is not None
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
_mod.main()
