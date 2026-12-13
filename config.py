"""Central configuration for DukaanSaathi AI.

No secrets are stored in this file. The Gemini API key is read from the
environment (.env file) or from Streamlit secrets.
"""
import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")

APP_NAME = "DukaanSaathi AI"
APP_TAGLINE = "Smarter Business. Easier Management. Faster Growth."
PROJECT_TITLE = "AI-Powered Business Automation and Growth Platform for Small Businesses"
CURRENCY = "Rs."

DATA_DIR = BASE_DIR / "data"
ASSETS_DIR = BASE_DIR / "assets"
LOGO_PATH = ASSETS_DIR / "logo.png"
SAMPLE_DATA_PATH = DATA_DIR / "sample_data.csv"
DB_PATH = Path(os.getenv("DUKAAN_DB_PATH", str(DATA_DIR / "dukaansaathi.db")))

# Gemini model name can be changed from .env without touching the code.
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")

COLORS = {
    "primary": "#059669",      # emerald
    "primary_dark": "#047857",
    "primary_light": "#D1FAE5",
    "charcoal": "#1F2933",
    "muted": "#6B7280",
    "bg": "#F4F7F5",
    "card": "#FFFFFF",
    "danger": "#DC2626",
    "warning": "#D97706",
}
CHART_COLORS = ["#059669", "#1F2933", "#34D399", "#6B7280", "#047857", "#A7F3D0", "#D97706", "#9CA3AF"]

PRODUCT_CATEGORIES = ["Grocery", "Beverages", "Snacks", "Personal Care", "Household",
                      "Stationery", "Electronics", "Clothing", "Other"]
CUSTOMER_CATEGORIES = ["Retail", "Wholesale", "Online", "Walk-in"]
EXPENSE_CATEGORIES = ["Rent", "Electricity", "Salaries", "Transport", "Marketing",
                      "Maintenance", "Stock Purchase", "Miscellaneous"]


def get_api_key():
    """Return the Gemini API key or None. The key is never logged or displayed."""
    key = os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")
    if not key:
        try:
            import streamlit as st

            key = st.secrets.get("GEMINI_API_KEY")
        except Exception:  # no secrets file / not running inside Streamlit
            key = None
    key = str(key or "").strip()
    if not key or key.lower().startswith("your_"):
        return None
    return key


def fmt_money(value) -> str:
    try:
        return f"{CURRENCY} {float(value):,.0f}"
    except (TypeError, ValueError):
        return f"{CURRENCY} 0"
