"""
CyberMind — Main Entry Point
Launches CyberMind v2 multi-page Streamlit application.
"""

import sys
from pathlib import Path

import streamlit as st

# Ensure project root is on sys.path
sys.path.insert(0, str(Path(__file__).parent))

from frontend.streamlit_app import comps, render_main_dashboard

if __name__ == "__main__":
    render_main_dashboard(comps)
