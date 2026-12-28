"""Local QR decoding, perspective correction, and OMR bubble evaluation engine.

Uses Pillow + NumPy + zxing-cpp (zero OpenCV bloat, zero external AI APIs, zero raw image storage).
"""

from __future__ import annotations

from dataclasses import dataclass
import hashlib
from io import BytesIO
import re
import time
from typing import Any

import numpy as np
from PIL import Image, ImageOps
import zxingcpp

from app.services.omr.layout import (
    BUBBLE_RADIUS_MM,
    CANONICAL_HEIGHT_PX,
    CANONICAL_PX_PER_MM,
    CANONICAL_WIDTH_PX,
    FIDUCIAL_CENTERS_MM,
    OPTION_KEYS,
    QR_CENTER_MM,
    bubble_center_mm,
    mm_to_canonical_px,
)

# Upload limits (safely below Vercel Serverless 4.5 MB request body cap)
MAX_IMAGE_BYTES = 4 * 1024 * 1024  # 4 MB
MAX_IMAGE_PIXELS = 40_000_000
MAX_WORK_EDGE_PX = 2000
MIN_IMAGE_DIM_PX = 500
ALLOWED_FORMATS = frozenset({"JPEG", "PNG", "WEBP"})
QR_TOKEN_RE = re.compile(r"^ll_[A-Za-z0-9_-]{16,80}$")

# Calibrated local-background-normalized bubble fill thresholds
GRAY_ZONE_LOW = 0.20       # Above this -> possible faint mark or erased smudge
MARK_THRESHOLD = 0.36      # Above this -> marked bubble (captures light-to-medium pencil & pen)
STRONG_MARK_THRESHOLD = 0.56
MIN_MARGIN = 0.14          # Required gap between top and second-highest bubble for high confidence


@dataclass(frozen=True)
class ScanError(Exception):
    """Domain-safe validation error produced while decoding a worksheet photograph."""

    message: str
    code: str = "scan_invalid"


@dataclass(frozen=True)
class QrDecodeResult:
    """Decoded QR token plus its center coordinates inside the working image."""

    token: str
    center_xy: tuple[float, float]


@dataclass(frozen=True)
class BubbleDetection:
    """Detection outcome for a single eligible MCQ question row."""

    question_id: str
    question_order: int
    skill: str
    detected_option: str | None
    status: str  # marked | blank | multiple_marked | low_confidence
    confidence: float
    needs_review: bool
    bubble_scores: dict[str, float]
    marked_options: list[str]


@dataclass(frozen=True)
class OmrScanOutput:
    """Complete result of decoding and analyzing one uploaded response sheet."""

    image_sha256: str
    qr_token: str
    alignment_status: str
    quality_metrics: dict[str, Any]
    detections: list[BubbleDetection]
    elapsed_ms: int


def load_and_validate_image(raw_bytes: bytes) -> tuple[Image.Image, str, dict[str, Any]]:
    """Validate byte size, magic-byte image format, dimensions, and EXIF orientation."""
    if not raw_bytes:
        raise ScanError("The uploaded file is empty.", code="empty_file")
    if len(raw_bytes) > MAX_IMAGE_BYTES:
        raise ScanError(
            "Image is too large (max 4 MB per upload). Please use a smaller or compressed photo.",
            code="file_too_large",
        )

    sha256 = hashlib.sha256(raw_bytes).hexdigest()
    Image.MAX_IMAGE_PIXELS = MAX_IMAGE_PIXELS
    try:
        with Image.open(BytesIO(raw_bytes)) as img:
            fmt = (img.format or "").upper()
            if fmt not in ALLOWED_FORMATS:
                raise ScanError(
                    "Unsupported image format. Upload a JPG, PNG, or WEBP photograph.",
                    code="unsupported_format",
                )
            transposed = ImageOps.exif_transpose(img)
            gray_img = transposed.convert("L")
    except ScanError:
        raise
    except Image.DecompressionBombError as exc:
        raise ScanError("Image resolution exceeds safe processing limits.", code="image_too_large") from exc
    except Exception as exc:
        raise ScanError("Could not read this file as a valid image. Please upload a clear photo.", code="corrupt_image") from exc

    orig_w, orig_h = gray_img.size
    if min(orig_w, orig_h) < MIN_IMAGE_DIM_PX:
        raise ScanError(
            f"Image resolution is too low ({orig_w}×{orig_h}). Use a photo at least {MIN_IMAGE_DIM_PX} px wide.",
            code="low_resolution",
        )

    # Downscale oversized photos to keep serverless memory & runtime small
    max_side = max(orig_w, orig_h)
    if max_side > MAX_WORK_EDGE_PX:
        scale = MAX_WORK_EDGE_PX / float(max_side)
        gray_img = gray_img.resize(
            (max(1, int(round(orig_w * scale))), max(1, int(round(orig_h * scale)))),
            Image.Resampling.BILINEAR,
        )

    arr = np.asarray(gray_img, dtype=np.float32)
    brightness = float(np.mean(arr))
    p5, p95 = np.percentile(arr, [5, 95])
    contrast = float(p95 - p5)
    # Discrete 2D Laplacian variance as sharpness/blur indicator
    lap = (
        arr[:-2, 1:-1] + arr[2:, 1:-1] + arr[1:-1, :-2] + arr[1:-1, 2:] - 4.0 * arr[1:-1, 1:-1]
    )
    blur_score = float(np.var(lap))

    warnings: list[str] = []
    if brightness < 85:
        warnings.append("Image appears dark — brighter even lighting improves bubble accuracy.")
    elif brightness > 235:
        warnings.append("Image appears overexposed — avoid glare or direct flash.")
    if contrast < 55:
        warnings.append("Low contrast detected — keep the white sheet flat on a darker surface.")
    if blur_score < 28:
        warnings.append("Image may be slightly blurry — hold the camera steady above the sheet.")

    quality = {
        "format": fmt,
        "original_width": orig_w,
        "original_height": orig_h,
        "processed_width": gray_img.size[0],
        "processed_height": gray_img.size[1],
        "file_size_bytes": len(raw_bytes),
        "brightness": round(brightness, 1),
        "contrast": round(contrast, 1),
        "blur_score": round(blur_score, 1),
        "warnings": warnings,
    }
    return gray_img, sha256, quality


def _integral_image(arr: np.ndarray) -> np.ndarray:
    """Return (H+1, W+1) float64 summed-area table for O(1) rectangular sums."""
    padded = np.zeros((arr.shape[0] + 1, arr.shape[1] + 1), dtype=np.float64)
    np.cumsum(np.cumsum(arr.astype(np.float64), axis=0), axis=1, out=padded[1:, 1:])
    return padded


def _box_mean(ii: np.ndarray, half_w: int, half_h: int) -> np.ndarray:
    """Compute local mean over (2*half_h+1) x (2*half_w+1) centered window."""
    h = ii.shape[0] - 1
    w = ii.shape[1] - 1
    ys = np.arange(h)
    xs = np.arange(w)
    y0 = np.clip(ys - half_h, 0, h)
    y1 = np.clip(ys + half_h + 1, 0, h)
    x0 = np.clip(xs - half_w, 0, w)
    x1 = np.clip(xs + half_w + 1, 0, w)
    sums = (
        ii[np.ix_(y1, x1)]
        - ii[np.ix_(y0, x1)]
        - ii[np.ix_(y1, x0)]
        + ii[np.ix_(y0, x0)]
    )
    areas = np.outer(y1 - y0, x1 - x0).astype(np.float64)
    return sums / np.maximum(areas, 1.0)


def _adaptive_dark_mask(gray: np.ndarray, half_win: int = 24, offset: float = 18.0) -> np.ndarray:
    """Shadow-immune binary mask where True indicates dark ink/marks."""
    ii = _integral_image(gray)
    local_mean = _box_mean(ii, half_win, half_win)
    return gray < (local_mean - offset)


def decode_qr_from_image(gray_img: Image.Image) -> QrDecodeResult:
    """Decode an opaque LearnLens QR token using zxing-cpp across contrast/threshold passes."""
    arr = np.asarray(gray_img, dtype=np.uint8)
    candidates: list[np.ndarray] = [arr]

    # Contrast-stretched pass for dim or low-contrast photos
    p2, p98 = np.percentile(arr, [2, 98])
    if p98 - p2 > 15:
        stretched = np.clip((arr.astype(np.float32) - p2) * (255.0 / (p98 - p2)), 0, 255).astype(np.uint8)
        candidates.append(stretched)

    # Adaptive binary pass for heavy shadows / uneven lighting
    half_win = max(12, min(arr.shape) // 26)
    dark = _adaptive_dark_mask(arr.astype(np.float32), half_win=half_win, offset=14.0)
    candidates.append((~dark).astype(np.uint8) * 255)

    for img_arr in candidates:
        results = zxingcpp.read_barcodes(
            img_arr,
            formats=zxingcpp.BarcodeFormat.QRCode,
            try_rotate=True,
            try_downscale=True,
            try_invert=True,
        )
        for res in results:
            if not res.valid or not res.text:
                continue
            token = res.text.strip()
            pos = res.position
            cx = (pos.top_left.x + pos.top_right.x + pos.bottom_left.x + pos.bottom_right.x) / 4.0
            cy = (pos.top_left.y + pos.top_right.y + pos.bottom_left.y + pos.bottom_right.y) / 4.0
            return QrDecodeResult(token=token, center_xy=(float(cx), float(cy)))

    raise ScanError(
        "No readable QR code was found in this image. Ensure the QR square at the top-right of the OMR sheet is clear and uncropped.",
        code="qr_not_found",
    )


def _solve_perspective_coeffs(src_pts: np.ndarray, dst_pts: np.ndarray) -> tuple[float, ...]:
    """Compute Pillow perspective transform coefficients mapping dst_pts -> src_pts."""
    # Pillow's Image.PERSPECTIVE maps output (x, y) -> input (u, v) via:
    # u = (a*x + b*y + c) / (g*x + h*y + 1), v = (d*x + e*y + f) / (g*x + h*y + 1)
    matrix = []
    rhs = []
    for (x, y), (u, v) in zip(dst_pts, src_pts):
        matrix.append([x, y, 1, 0, 0, 0, -u * x, -u * y])
        matrix.append([0, 0, 0, x, y, 1, -v * x, -v * y])
        rhs.append(u)
        rhs.append(v)
    a = np.asarray(matrix, dtype=np.float64)
    b = np.asarray(rhs, dtype=np.float64)
    coeffs = np.linalg.solve(a, b)
    return tuple(float(c) for c in coeffs)


def _solve_homography_forward(src_pts: np.ndarray, dst_pts: np.ndarray) -> np.ndarray:
    """Compute 3x3 homography mapping src_pts -> dst_pts."""
    matrix = []
    rhs = []
    for (x, y), (u, v) in zip(src_pts, dst_pts):
        matrix.append([x, y, 1, 0, 0, 0, -u * x, -u * y])
        matrix.append([0, 0, 0, x, y, 1, -v * x, -v * y])
        rhs.append(u)
        rhs.append(v)
    h = np.linalg.solve(np.asarray(matrix, dtype=np.float64), np.asarray(rhs, dtype=np.float64))
    return np.array([
        [h[0], h[1], h[2]],
        [h[3], h[4], h[5]],
        [h[6], h[7], 1.0],
    ], dtype=np.float64)


def _order_quad_points(pts: np.ndarray) -> np.ndarray:
    """Order 4 corner points as (tl, tr, br, bl)."""
    s = pts.sum(axis=1)
    diff = pts[:, 0] - pts[:, 1]
    tl = pts[np.argmin(s)]
    br = pts[np.argmax(s)]
    tr = pts[np.argmax(diff)]
    bl = pts[np.argmin(diff)]
    return np.array([tl, tr, br, bl], dtype=np.float64)


def _refine_centroid(gray_full: np.ndarray, cx: float, cy: float, radius_px: int) -> tuple[float, float]:
    """Refine a fiducial square center at full resolution using dark-pixel center of mass."""
    h, w = gray_full.shape
    x0 = max(0, int(round(cx - radius_px)))
    x1 = min(w, int(round(cx + radius_px)))
    y0 = max(0, int(round(cy - radius_px)))
    y1 = min(h, int(round(cy + radius_px)))
    patch = gray_full[y0:y1, x0:x1]
    if patch.size == 0:
        return cx, cy
    p15, p85 = np.percentile(patch, [15, 85])
    if p85 - p15 < 25:
        return cx, cy
    thresh = p15 + 0.45 * (p85 - p15)
    mask = patch < thresh
    ys, xs = np.nonzero(mask)
    if len(xs) < 10:
        return cx, cy
    return float(x0 + np.mean(xs)), float(y0 + np.mean(ys))


def _detect_corner_fiducials(gray_img: Image.Image) -> np.ndarray:
    """Locate the 4 solid black corner fiducial squares across a shadow-tolerant pyramid."""
    gray_full = np.asarray(gray_img, dtype=np.float32)
    full_w, full_h = gray_img.size

    # Coarse search on ~380px max edge (fast & noise-resistant)
    coarse_max = 380.0
    scale = min(1.0, coarse_max / float(max(full_w, full_h)))
    cw = max(80, int(round(full_w * scale)))
    ch = max(80, int(round(full_h * scale)))
    coarse_arr = np.asarray(gray_img.resize((cw, ch), Image.Resampling.BILINEAR), dtype=np.float32)

    half_win = max(14, min(cw, ch) // 14)
    dark = _adaptive_dark_mask(coarse_arr, half_win=half_win, offset=20.0).astype(np.float32)
    ii = _integral_image(dark)

    # Multi-scale square probe (fiducial = 8 mm on 210 mm width => ~3.8% of page width)
    min_dim = float(min(cw, ch))
    radii = sorted({max(3, int(round(min_dim * f))) for f in (0.015, 0.020, 0.026, 0.032)})

    best_score = np.full((ch, cw), -1.0, dtype=np.float32)
    best_radius = np.zeros((ch, cw), dtype=np.int32)
    for r in radii:
        inner_mean = _box_mean(ii, r, r)
        outer_r = max(r + 3, int(round(r * 2.1)))
        outer_mean = _box_mean(ii, outer_r, outer_r)
        inner_area = float((2 * r + 1) ** 2)
        outer_area = float((2 * outer_r + 1) ** 2)
        ring_mean = (outer_mean * outer_area - inner_mean * inner_area) / max(outer_area - inner_area, 1.0)
        # Valid solid black square surrounded by bright white quiet zone
        score = np.where((inner_mean >= 0.72) & (ring_mean <= 0.25), inner_mean - ring_mean, -1.0)
        better = score > best_score
        best_score[better] = score[better]
        best_radius[better] = r

    # Search one strongest fiducial inside each of the 4 outer quadrants
    mid_y, mid_x = ch // 2, cw // 2
    quadrants = [
        ("tl", slice(0, mid_y), slice(0, mid_x)),
        ("tr", slice(0, mid_y), slice(mid_x, cw)),
        ("bl", slice(mid_y, ch), slice(0, mid_x)),
        ("br", slice(mid_y, ch), slice(mid_x, cw)),
    ]
    found: list[tuple[float, float]] = []
    for name, ys, xs in quadrants:
        q_scores = best_score[ys, xs]
        peak_val = float(np.max(q_scores))
        if peak_val < 0.50:
            raise ScanError(
                "Could not locate all four black corner squares on the OMR sheet. "
                "Keep the entire sheet flat and visible against a contrasting surface.",
                code="fiducials_not_found",
            )
        py_local, px_local = np.unravel_index(int(np.argmax(q_scores)), q_scores.shape)
        py = py_local + (ys.start or 0)
        px = px_local + (xs.start or 0)
        r_coarse = int(best_radius[py, px])
        # Map back to full working resolution and refine centroid
        fx = (px + 0.5) / scale
        fy = (py + 0.5) / scale
        refine_r = max(14, int(round(r_coarse * 1.9 / scale)))
        rx, ry = _refine_centroid(gray_full, fx, fy, refine_r)
        found.append((rx, ry))

    pts = np.asarray(found, dtype=np.float64)
    ordered = _order_quad_points(pts)
    # Sanity-check quadrilateral area >= 15% of frame and non-degenerate edges
    top_w = float(np.linalg.norm(ordered[1] - ordered[0]))
    bot_w = float(np.linalg.norm(ordered[2] - ordered[3]))
    left_h = float(np.linalg.norm(ordered[3] - ordered[0]))
    right_h = float(np.linalg.norm(ordered[2] - ordered[1]))
    if min(top_w, bot_w, left_h, right_h) < min(full_w, full_h) * 0.25:
        raise ScanError(
            "Detected sheet corners are too close together or severely clipped. Retake the photo showing the full page.",
            code="alignment_invalid",
        )
    return ordered


def _align_and_upright(
    gray_img: Image.Image,
    src_quad: np.ndarray,
    qr_center_xy: tuple[float, float],
) -> tuple[np.ndarray, int]:
    """Perspective-warp sheet to canonical A4 pixels and rotate upright using the QR anchor."""
    # Map QR center to canonical space first using provisional upright assignment
    dst_quad = np.array([
        mm_to_canonical_px(*FIDUCIAL_CENTERS_MM["tl"]),
        mm_to_canonical_px(*FIDUCIAL_CENTERS_MM["tr"]),
        mm_to_canonical_px(*FIDUCIAL_CENTERS_MM["br"]),
        mm_to_canonical_px(*FIDUCIAL_CENTERS_MM["bl"]),
    ], dtype=np.float64)

    H = _solve_homography_forward(src_quad, dst_quad)
    qx, qy = qr_center_xy
    denom = H[2, 0] * qx + H[2, 1] * qy + H[2, 2]
    can_qx = (H[0, 0] * qx + H[0, 1] * qy + H[0, 2]) / denom
    can_qy = (H[1, 0] * qx + H[1, 1] * qy + H[1, 2]) / denom

    # Determine which quadrant the QR code landed in relative to page center
    is_right = can_qx >= CANONICAL_WIDTH_PX / 2.0
    is_top = can_qy < CANONICAL_HEIGHT_PX / 2.0

    # Rotate src_quad cyclic order so QR always ends up in TOP-RIGHT!
    # src_quad = [tl, tr, br, bl]
    if is_top and is_right:
        shift = 0
        rotation_deg = 0
    elif is_top and not is_right:
        # QR in top-left -> rotate sheet 90 deg CW (bl becomes tl, tl becomes tr)
        shift = 3
        rotation_deg = 90
    elif not is_top and not is_right:
        # QR in bottom-left -> rotate sheet 180 deg
        shift = 2
        rotation_deg = 180
    else:
        # QR in bottom-right -> rotate sheet 270 deg CW (tr becomes tl, br becomes tr)
        shift = 1
        rotation_deg = 270

    rotated_src = np.roll(src_quad, -shift, axis=0)
    # Note: for 90/270 deg rotation of portrait A4, use square-independent mapping via true aspect!
    coeffs = _solve_perspective_coeffs(rotated_src, dst_quad)
    warped = gray_img.transform(
        (CANONICAL_WIDTH_PX, CANONICAL_HEIGHT_PX),
        Image.Transform.PERSPECTIVE,
        coeffs,
        resample=Image.Resampling.BILINEAR,
        fillcolor=255,
    )
    return np.asarray(warped, dtype=np.float32), rotation_deg


def _score_bubble(canvas: np.ndarray, cx: float, cy: float, radius_px: float) -> float:
    """Measure local-background-normalized interior ink fill inside a bubble (excluding stroke ring)."""
    h, w = canvas.shape
    annulus_outer = int(round(radius_px * 1.95))
    x0 = max(0, int(round(cx - annulus_outer)))
    x1 = min(w, int(round(cx + annulus_outer + 1)))
    y0 = max(0, int(round(cy - annulus_outer)))
    y1 = min(h, int(round(cy + annulus_outer + 1)))
    patch = canvas[y0:y1, x0:x1]
    if patch.size == 0:
        return 0.0

    yy, xx = np.ogrid[y0:y1, x0:x1]
    # Local background from bright ring outside printed circle border
    dist2_bg = (xx - cx) ** 2 + (yy - cy) ** 2
    bg_mask = (dist2_bg >= (radius_px * 1.32) ** 2) & (dist2_bg <= (radius_px * 1.90) ** 2)
    bg_pixels = patch[bg_mask]
    if bg_pixels.size < 12:
        return 0.0
    # Use 80th percentile of annulus so adjacent bubble marks don't darken background estimate
    local_bg = float(np.percentile(bg_pixels, 80))
    if local_bg < 40.0:
        return 0.0

    # Small fine-centering search (±4 px, step 2 px) to handle minor paper curl / printer scaling
    inner_r2 = (radius_px * 0.62) ** 2
    best_score = 0.0
    for dy in (-4.0, -2.0, 0.0, 2.0, 4.0):
        for dx in (-4.0, -2.0, 0.0, 2.0, 4.0):
            dist2_in = (xx - (cx + dx)) ** 2 + (yy - (cy + dy)) ** 2
            in_pixels = patch[dist2_in <= inner_r2]
            if in_pixels.size < 10:
                continue
            # Relative darkness of each interior pixel compared to local paper background
            rel_dark = np.clip((local_bg - in_pixels) / local_bg, 0.0, 1.0)
            mean_dark = float(np.mean(rel_dark))
            # Fraction of meaningfully darkened pixels (helps distinguish solid marks from tiny specks)
            filled_ratio = float(np.mean(rel_dark > 0.28))
            combined = 0.62 * mean_dark + 0.38 * filled_ratio
            if combined > best_score:
                best_score = combined
    return round(min(1.0, max(0.0, best_score)), 4)


def _classify_question(scores: dict[str, float]) -> tuple[str | None, str, float, bool, list[str]]:
    """Classify one MCQ row deterministically; never auto-guess ambiguous marks."""
    ordered = sorted(scores.items(), key=lambda kv: kv[1], reverse=True)
    top_opt, top_score = ordered[0]
    sec_opt, sec_score = ordered[1] if len(ordered) > 1 else ("", 0.0)
    margin = top_score - sec_score

    marked = [k for k, v in scores.items() if v >= MARK_THRESHOLD]
    gray_zone = [k for k, v in scores.items() if GRAY_ZONE_LOW <= v < MARK_THRESHOLD]

    # Case 1: Clean blank row
    if not marked and not gray_zone:
        conf = round(max(0.75, min(0.99, 1.0 - (top_score / GRAY_ZONE_LOW) * 0.22)), 3)
        return None, "blank", conf, False, []

    # Case 2: Multiple bubbles clearly marked
    if len(marked) >= 2:
        conf = round(max(0.25, min(0.65, 0.55 - margin * 0.4)), 3)
        return None, "multiple_marked", conf, True, sorted(marked)

    # Case 3: Faint / erased mark (gray zone only, nothing crossed mark threshold)
    if not marked and gray_zone:
        conf = round(max(0.30, min(0.62, top_score / MARK_THRESHOLD * 0.60)), 3)
        return None, "low_confidence", conf, True, sorted(gray_zone)

    # Case 4: Single bubble above MARK_THRESHOLD — check separation from runner-up
    if sec_score >= GRAY_ZONE_LOW or margin < MIN_MARGIN:
        conf = round(max(0.35, min(0.70, 0.45 + margin)), 3)
        return top_opt, "low_confidence", conf, True, sorted([top_opt, sec_opt])

    # Case 5: Clean single marked bubble
    strength = min(1.0, (top_score - MARK_THRESHOLD) / max(STRONG_MARK_THRESHOLD - MARK_THRESHOLD, 0.01))
    sep = min(1.0, margin / 0.35)
    conf = round(max(0.76, min(0.99, 0.76 + 0.13 * strength + 0.10 * sep)), 3)
    return top_opt, "marked", conf, False, [top_opt]


def scan_omr_sheet(
    raw_bytes: bytes,
    eligible_questions: list[dict[str, Any]],
) -> OmrScanOutput:
    """Validate, decode QR, align sheet, and read eligible single-answer MCQ bubbles."""
    t0 = time.perf_counter()
    gray_img, sha256, quality = load_and_validate_image(raw_bytes)
    qr = decode_qr_from_image(gray_img)
    if not QR_TOKEN_RE.match(qr.token):
        raise ScanError(
            "This QR code does not belong to a LearnLens AI worksheet.",
            code="invalid_qr_format",
        )

    src_quad = _detect_corner_fiducials(gray_img)
    warped, rotation_deg = _align_and_upright(gray_img, src_quad, qr.center_xy)
    quality["rotation_applied_deg"] = rotation_deg

    bubble_r_px = BUBBLE_RADIUS_MM * CANONICAL_PX_PER_MM
    detections: list[BubbleDetection] = []
    for slot_idx, q in enumerate(eligible_questions):
        scores: dict[str, float] = {}
        for opt_idx, opt_key in enumerate(OPTION_KEYS):
            bx_mm, by_mm = bubble_center_mm(slot_idx, opt_idx)
            bx_px, by_px = mm_to_canonical_px(bx_mm, by_mm)
            scores[opt_key] = _score_bubble(warped, bx_px, by_px, bubble_r_px)
        detected, status, confidence, needs_review, marked = _classify_question(scores)
        detections.append(
            BubbleDetection(
                question_id=str(q["id"]),
                question_order=int(q["question_order"]),
                skill=str(q.get("skill", "")),
                detected_option=detected,
                status=status,
                confidence=confidence,
                needs_review=needs_review,
                bubble_scores=scores,
                marked_options=marked,
            )
        )

    elapsed_ms = int((time.perf_counter() - t0) * 1000)
    quality["elapsed_ms"] = elapsed_ms
    return OmrScanOutput(
        image_sha256=sha256,
        qr_token=qr.token,
        alignment_status="aligned",
        quality_metrics=quality,
        detections=detections,
        elapsed_ms=elapsed_ms,
    )
