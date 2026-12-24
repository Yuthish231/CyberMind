"""
CyberMind — Main Entry Point (``streamlit run app.py``).

Streamlit re-executes THIS file top-to-bottom on every rerun (widget click,
tab change, slider, …). All per-render work — page config, CSS injection,
component wiring, dashboard render — lives in ``frontend.streamlit_app.main``;
importing the module is a one-time no-op after the first run, so we must call
``main()`` here on every rerun for the UI to actually re-render.

``frontend/streamlit_app.py`` renders itself only under its own ``__main__``
guard (``streamlit run frontend/streamlit_app.py`` — Makefile / Docker), so
there is no double render.
"""

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from frontend.streamlit_app import main  # noqa: E402

main()
