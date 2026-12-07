"""Paths, constants and the chart palette used across the project."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA_RAW = ROOT / "data" / "raw"
DATA_GEN = ROOT / "data" / "generated"
ARTIFACTS = ROOT / "artifacts"

SOURCE_XLSX = DATA_RAW / "Student_Performance_Dataset_200.xlsx"
SOURCE_SHEET = "Student Performance Data"

SEED = 42

SUBJECTS = ["Mathematics", "Physics", "Chemistry", "Computer Science", "English"]

# 12 weeks of study history ending the day before the "today" of the app
HISTORY_WEEKS = 12
TODAY = "2026-10-05"
EXAM_DATE = "2026-11-02"          # 4 weeks of runway for a study plan

PASS_MARK = 40
MASTERY_TARGET = 70               # a topic counts as mastered at/above this
MASTERY_HALFLIFE = 2              # attempts; recent attempts weigh more

# Categorical palette, stepped for the dark graphite panel surface (#181816) and
# validated with the dataviz validate_palette.js across ALL pairs (any two
# subjects can share a chart): worst CVD dE 8.5, normal-vision dE 17.2, every
# slot inside the OKLCH L 0.48-0.67 band and clear of 3:1 against the surface.
# The slot names are kept so existing callers do not change.
C_BLUE = "#4b7ed6"       # slate blue
C_ORANGE = "#d56944"     # terracotta
C_AQUA = "#00a37b"       # jade
C_YELLOW = "#7d6300"     # bronze
C_MAGENTA = "#944a75"    # plum
SERIES = [C_BLUE, C_ORANGE, C_AQUA, C_YELLOW, C_MAGENTA]

# Status colours are reserved and always ship with an icon or a text label
S_GOOD = "#4aa06a"     # deutan dE 6.9 against critical (was 4.1); always labelled
S_WARNING = "#fab219"
S_SERIOUS = "#ec835a"
S_CRITICAL = "#d03b3b"

# Sequential ramp: one desaturated slate hue (OKLCH h 250), L 0.30 -> 0.82. On a
# dark surface it runs dark -> light, so low values recede toward the background
# rather than glowing against it.
SEQ_BLUE = ["#1c2f44", "#284561", "#365b80", "#46729e", "#5e8dbe", "#7ba9d8", "#a5c8ed"]

# Warm graphite neutrals - shared with src/ui.py and .streamlit/config.toml
INK = "#edebe7"
INK2 = "#adaba5"
MUTED = "#85837d"
GRID = "#262523"
SURFACE = "#181816"
CANVAS = "#111110"

RISK_BANDS = [("At risk", S_CRITICAL), ("Borderline", S_WARNING), ("On track", S_GOOD)]
