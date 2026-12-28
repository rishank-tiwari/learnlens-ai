"""Single-source-of-truth millimeter geometry for LearnLens AI OMR Answer Sheet v1.

All coordinates use a top-left origin in millimeters (x right, y down) on an A4 sheet
(210 x 297 mm). Both the ReportLab PDF renderer and the computer-vision OMR reader
import these exact constants so bubble alignment stays locked at sub-millimeter precision.
"""

from __future__ import annotations

LAYOUT_VERSION = "v1"

PAGE_WIDTH_MM = 210.0
PAGE_HEIGHT_MM = 297.0

# Canonical warped raster resolution (6 px / mm -> 1260 x 1782 grayscale)
CANONICAL_PX_PER_MM = 6.0
CANONICAL_WIDTH_PX = int(round(PAGE_WIDTH_MM * CANONICAL_PX_PER_MM))   # 1260
CANONICAL_HEIGHT_PX = int(round(PAGE_HEIGHT_MM * CANONICAL_PX_PER_MM))  # 1782

# Four corner solid black fiducial squares (8 mm x 8 mm)
FIDUCIAL_SIZE_MM = 8.0
FIDUCIAL_CENTERS_MM: dict[str, tuple[float, float]] = {
    "tl": (14.0, 14.0),
    "tr": (196.0, 14.0),
    "bl": (14.0, 283.0),
    "br": (196.0, 283.0),
}

# QR code box (top-right inside header — also serves as orientation anchor!)
QR_LEFT_MM = 158.0
QR_TOP_MM = 24.0
QR_SIZE_MM = 28.0
QR_CENTER_MM = (QR_LEFT_MM + QR_SIZE_MM / 2.0, QR_TOP_MM + QR_SIZE_MM / 2.0)

# Two-column bubble grid (supports up to 50 single-answer MCQs: 2 x 25)
OPTION_KEYS: tuple[str, ...] = ("A", "B", "C", "D")
MAX_ROWS_PER_COL = 25
MAX_OMR_QUESTIONS = MAX_ROWS_PER_COL * 2  # 50

COL_X_START_MM: tuple[float, float] = (24.0, 112.0)  # Question label left X
LABEL_TO_BUBBLE_A_MM = 16.0  # Distance from question label left to Bubble A center
BUBBLE_SPACING_X_MM = 13.0   # Center-to-center horizontal distance A -> B -> C -> D
GRID_TOP_FIRST_ROW_Y_MM = 84.0
ROW_PITCH_MM = 7.4           # Center-to-center vertical distance between rows
BUBBLE_RADIUS_MM = 2.35      # 4.7 mm diameter circle
BUBBLE_STROKE_MM = 0.42


def bubble_center_mm(slot_index: int, option_index: int) -> tuple[float, float]:
    """Return (x_mm, y_mm) center from top-left origin for 0-based slot_index & option_index."""
    if not (0 <= slot_index < MAX_OMR_QUESTIONS):
        raise ValueError(f"OMR slot_index out of range: {slot_index}")
    if not (0 <= option_index < len(OPTION_KEYS)):
        raise ValueError(f"OMR option_index out of range: {option_index}")
    col = slot_index // MAX_ROWS_PER_COL
    row = slot_index % MAX_ROWS_PER_COL
    x_mm = COL_X_START_MM[col] + LABEL_TO_BUBBLE_A_MM + option_index * BUBBLE_SPACING_X_MM
    y_mm = GRID_TOP_FIRST_ROW_Y_MM + row * ROW_PITCH_MM
    return x_mm, y_mm


def question_label_anchor_mm(slot_index: int) -> tuple[float, float]:
    """Return (x_mm, y_mm) left-center anchor for the question number label."""
    col = slot_index // MAX_ROWS_PER_COL
    row = slot_index % MAX_ROWS_PER_COL
    return COL_X_START_MM[col], GRID_TOP_FIRST_ROW_Y_MM + row * ROW_PITCH_MM


def mm_to_canonical_px(x_mm: float, y_mm: float) -> tuple[float, float]:
    """Convert top-left mm coordinates into canonical warped image pixel coordinates."""
    return x_mm * CANONICAL_PX_PER_MM, y_mm * CANONICAL_PX_PER_MM


def mm_to_reportlab_pt(x_mm: float, y_mm: float) -> tuple[float, float]:
    """Convert top-left mm coordinates into ReportLab bottom-left point coordinates."""
    mm_pt = 72.0 / 25.4
    return x_mm * mm_pt, (PAGE_HEIGHT_MM - y_mm) * mm_pt
