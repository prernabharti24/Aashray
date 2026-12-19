"""
AASHRAY Floor Plan Dimension Detection Service
Traditional Computer Vision & OpenCV Pipeline (No AI / ML models)

Strictly adheres to:
1. Image preprocessing: Grayscale, Gaussian / Median Blur, Adaptive & Otsu Thresholding.
2. Wall & boundary detection: Morphological kernels (horizontal/vertical), HoughLinesP line detection, OpenCV contour analysis.
3. Dimension calculation & scale calibration: External boundary pixel extraction with proportional meter conversion upon user reference or scale ratio.
4. No AI/ML: 100% deterministic OpenCV image processing without neural networks, PyTorch, TensorFlow, ONNX, or external AI services.
"""

import re
import os
import json
import tempfile
import subprocess
import cv2
import numpy as np
import base64
from typing import Optional, Tuple, List, Dict, Any
import pypdfium2 as pdfium


def load_file_to_image(file_bytes: bytes, filename: str) -> np.ndarray:
    """
    Loads PNG, JPG, JPEG, or PDF bytes into a BGR numpy image.
    Validates file format and raises ValueError for corrupt/unsupported files.
    """
    if not file_bytes:
        raise ValueError("Uploaded file is empty.")

    lower_name = filename.lower()
    allowed_exts = ('.png', '.jpg', '.jpeg', '.pdf')
    if not any(lower_name.endswith(ext) for ext in allowed_exts):
        raise ValueError(f"Unsupported file format '{filename}'. Allowed: PNG, JPG, JPEG, PDF.")

    if lower_name.endswith('.pdf'):
        # Render first page of PDF using pypdfium2 at 150 DPI (scale 2.08)
        try:
            pdf = pdfium.PdfDocument(file_bytes)
            if len(pdf) == 0:
                raise ValueError("PDF document is empty (0 pages).")
            page = pdf[0]
            bitmap = page.render(scale=2.0)
            pil_image = bitmap.to_pil()
            img = np.array(pil_image)
            if len(img.shape) == 2:
                img_bgr = cv2.cvtColor(img, cv2.COLOR_GRAY2BGR)
            elif img.shape[2] == 4:
                img_bgr = cv2.cvtColor(img, cv2.COLOR_RGBA2BGR)
            else:
                img_bgr = cv2.cvtColor(img, cv2.COLOR_RGB2BGR)
            return img_bgr
        except Exception as e:
            raise ValueError(f"Failed to decode PDF floor plan: {str(e)}")
    else:
        nparr = np.frombuffer(file_bytes, np.uint8)
        img = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
        if img is None:
            raise ValueError("Could not decode image file. The file may be corrupted or not a valid image.")
        return img


def image_to_base64_data_url(image_bgr: np.ndarray, ext: str = ".png") -> str:
    """
    Encodes OpenCV BGR image to a base64 data URL string.
    """
    success, buffer = cv2.imencode(ext, image_bgr)
    if not success:
        return ""
    b64_str = base64.b64encode(buffer).decode("utf-8")
    mime = "image/png" if ext == ".png" else "image/jpeg"
    return f"data:{mime};base64,{b64_str}"


def parse_scale_string(text: str) -> Optional[float]:
    """
    Detects scale ratios like 1:100, 1:50, 1/100, Scale: 1:50.
    Returns the numeric ratio (e.g. 100.0 for 1:100).
    """
    if not text:
        return None
    match = re.search(r'(?:scale\s*[:/]?\s*)?1\s*[:/]\s*(\d{1,4})\b', text, re.IGNORECASE)
    if match:
        try:
            return float(match.group(1))
        except ValueError:
            pass
    return None


def parse_dimension_value(text: str) -> Optional[Tuple[float, str]]:
    """
    Extracts a dimension value in meters and its detected unit.
    Returns (meters, unit_str).
    """
    if not text:
        return None
    text = re.sub(r'(?<=\d),(?=\d{3}\b)', '', text.strip()).replace(',', '.')

    # Meters: e.g. "6.5 m", "6.5m", "6.50 meters", "6.50mtr"
    m_match = re.search(r'\b(\d+(?:\.\d+)?)\s*(?:m|meter|meters|mtr|mtrs)\b', text, re.IGNORECASE)
    if m_match:
        val = float(m_match.group(1))
        if 0.5 <= val <= 100.0:
            return (val, "m")

    # Millimeters: e.g. "6500 mm", "6500mm"
    mm_match = re.search(r'\b(\d+(?:\.\d+)?)\s*(?:mm|millimeter|millimeters)\b', text, re.IGNORECASE)
    if mm_match:
        val = float(mm_match.group(1))
        if 500.0 <= val <= 100000.0:
            return (val / 1000.0, "mm")

    # Centimeters: e.g. "650 cm", "650cm"
    cm_match = re.search(r'\b(\d+(?:\.\d+)?)\s*(?:cm|centimeter|centimeters)\b', text, re.IGNORECASE)
    if cm_match:
        val = float(cm_match.group(1))
        if 50.0 <= val <= 10000.0:
            return (val / 100.0, "cm")

    # Feet and inches: e.g. 15' 6" or 15ft
    ft_match = re.search(r'(\d+(?:\.\d+)?)\s*(?:\'|ft|feet)\s*(?:-?\s*(\d+(?:\.\d+)?)\s*(?:\"|in|inch|inches)?)?', text, re.IGNORECASE)
    if ft_match:
        feet = float(ft_match.group(1))
        inches = float(ft_match.group(2)) if ft_match.group(2) else 0.0
        val_m = (feet * 0.3048) + (inches * 0.0254)
        if 0.5 <= val_m <= 100.0:
            return (val_m, "ft/in")

    # Raw numbers (including unitless mm >= 1000 and OCR-spaced/comma numbers):
    cleaned_num = re.sub(r'(?<=\d)[,\s](?=\d{3}\b)', '', text)
    num_match = re.search(r'^\s*(\d+(?:\.\d+)?)\s*$', cleaned_num)
    if num_match:
        val = float(num_match.group(1))
        if 1000.0 <= val <= 100000.0:
            return (round((val / 1000.0) + 1e-9, 2), "mm (inferred)")
        elif 800.0 <= val < 1000.0 and val.is_integer():
            return (val / 1000.0, "mm (inferred)")
        elif 1.5 <= val <= 35.0 and '.' in num_match.group(1):
            return (val, "m (inferred)")

    return None


def parse_dual_dimensions(text: str) -> Optional[Tuple[float, float, str]]:
    """
    Checks for dual dimension strings like "6.0 x 4.0 m", "6000 x 4000 mm".
    Returns (dim1_m, dim2_m, unit).
    """
    if not text:
        return None
    dual_pattern = r'(\d+(?:\.\d+)?)\s*(mm|cm|m)?\s*[xX*×]\s*(\d+(?:\.\d+)?)\s*(mm|cm|m)?'
    match = re.search(dual_pattern, text, re.IGNORECASE)
    if match:
        v1 = float(match.group(1))
        u1 = (match.group(2) or "").lower()
        v2 = float(match.group(3))
        u2 = (match.group(4) or "").lower()

        unit = u2 or u1 or ""
        if unit == "mm" or (not unit and v1 >= 500 and v2 >= 500):
            return (v1 / 1000.0, v2 / 1000.0, "mm")
        elif unit == "cm" or (not unit and 50 <= v1 <= 2000 and 50 <= v2 <= 2000 and not ('.' in match.group(1))):
            return (v1 / 100.0, v2 / 100.0, "cm")
        elif unit == "m" or (not unit and 1.0 <= v1 <= 40.0 and 1.0 <= v2 <= 40.0):
            return (v1, v2, "m")
    return None


# ==============================================================================
# OPENCV WALL & EXTERNAL BOUNDARY DETECTION PIPELINE
# ==============================================================================

def preprocess_floorplan(img_bgr: np.ndarray) -> Tuple[np.ndarray, np.ndarray, float]:
    """
    Pipeline Step A: Image Preprocessing
    - Resizes large images appropriately to avoid excessive compute and keep lines crisp.
    - Converts image to grayscale.
    - Applies noise reduction using Gaussian Blur.
    - Computes combined Otsu + Adaptive Thresholding for wall extraction.
    Returns (resized_bgr, binary_walls, scale_factor).
    """
    h, w = img_bgr.shape[:2]
    max_dim = 1800
    scale_factor = 1.0

    if max(h, w) > max_dim:
        scale_factor = max_dim / float(max(h, w))
        new_w = int(w * scale_factor)
        new_h = int(h * scale_factor)
        img_bgr = cv2.resize(img_bgr, (new_w, new_h), interpolation=cv2.INTER_AREA)

    # Convert to grayscale
    gray = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2GRAY)

    # Noise reduction
    blurred = cv2.GaussianBlur(gray, (5, 5), 0)

    # Adaptive thresholding to segment dark architectural lines on light paper
    # cv2.THRESH_BINARY_INV produces white foreground lines on black background
    adaptive = cv2.adaptiveThreshold(
        blurred, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY_INV, 15, 3
    )

    # Otsu thresholding as second pass
    _, otsu = cv2.threshold(blurred, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)

    # Combine both thresholds to ensure solid line continuity
    binary = cv2.bitwise_or(adaptive, otsu)

    return img_bgr, binary, scale_factor


def detect_walls_and_envelope(
    binary: np.ndarray,
    img_bgr: np.ndarray
) -> Tuple[Optional[Tuple[int, int, int, int]], List[Tuple[int, int, int, int]]]:
    """
    Pipeline Step B: Wall and Boundary Detection
    - Uses directional morphological operations to extract horizontal & vertical architectural walls.
    - Uses Hough Line Transform (cv2.HoughLinesP) to detect prominent wall segments.
    - Filters out small furniture, symbols, doors, and decorative elements.
    - Uses OpenCV contour analysis to find the main outer structural envelope of the building.
    Returns (outer_bounding_box (x, y, w, h), list_of_detected_hough_wall_lines).
    """
    h, w = binary.shape[:2]
    total_area = h * w

    # Morphological kernels designed to isolate structural walls (>= 20px)
    # Floor plan walls are long straight lines; furniture/symbols are small or curved.
    kernel_len = max(15, int(min(h, w) * 0.025))
    h_kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (kernel_len, 1))
    v_kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (1, kernel_len))

    # Detect horizontal and vertical lines
    h_walls = cv2.morphologyEx(binary, cv2.MORPH_OPEN, h_kernel)
    v_walls = cv2.morphologyEx(binary, cv2.MORPH_OPEN, v_kernel)

    # Combine horizontal and vertical wall structures
    wall_structure = cv2.bitwise_or(h_walls, v_walls)

    # Morphological close to bridge gaps at wall intersections and door openings
    close_kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (7, 7))
    connected_walls = cv2.morphologyEx(wall_structure, cv2.MORPH_CLOSE, close_kernel)

    # Hough Line Transform to detect distinct structural wall lines
    detected_wall_lines: List[Tuple[int, int, int, int]] = []
    min_line_len = max(30, int(min(h, w) * 0.04))
    lines = cv2.HoughLinesP(
        connected_walls,
        rho=1,
        theta=np.pi / 180,
        threshold=40,
        minLineLength=min_line_len,
        maxLineGap=15
    )

    if lines is not None:
        for line in lines:
            pts = line.reshape(-1)
            if len(pts) >= 4:
                x1, y1, x2, y2 = int(pts[0]), int(pts[1]), int(pts[2]), int(pts[3])
                dx = abs(x2 - x1)
                dy = abs(y2 - y1)
                # Filter for predominantly horizontal or vertical lines (architectural walls)
                # Angle within ~15 deg of horizontal (dy <= dx * 0.28) or vertical (dx <= dy * 0.28)
                if dy <= dx * 0.28 or dx <= dy * 0.28:
                    detected_wall_lines.append((x1, y1, x2, y2))

    # Contour detection to locate outer building boundary
    # Dilate connected walls slightly to form a closed outer perimeter
    dilation_kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (5, 5))
    dilated_for_contour = cv2.dilate(connected_walls, dilation_kernel, iterations=2)

    contours, _ = cv2.findContours(
        dilated_for_contour, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE
    )

    if not contours:
        # Fallback to direct binary contour search
        contours, _ = cv2.findContours(binary, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

    valid_boxes = []
    for c in contours:
        x, y, bw, bh = cv2.boundingRect(c)
        area = bw * bh
        # The main shelter envelope must be substantial (>= 3% of drawing area),
        # but must not encompass the outer margin frame (> 94% of drawing area)
        if 0.03 * total_area <= area <= 0.94 * total_area:
            # Aspect ratio check: architectural rooms/buildings are rarely needle-thin (> 1:12)
            aspect = float(bw) / max(bh, 1)
            if 0.1 <= aspect <= 10.0:
                valid_boxes.append((x, y, bw, bh, area))

    if valid_boxes:
        # Choose the most prominent candidate (largest structural footprint)
        valid_boxes.sort(key=lambda b: b[4], reverse=True)
        outer_box = (valid_boxes[0][0], valid_boxes[0][1], valid_boxes[0][2], valid_boxes[0][3])
        return outer_box, detected_wall_lines

    # If no single contour matched, use Hough lines bounding envelope if available
    if detected_wall_lines:
        all_x = [pt for l in detected_wall_lines for pt in (l[0], l[2])]
        all_y = [pt for l in detected_wall_lines for pt in (l[1], l[3])]
        min_x, max_x = min(all_x), max(all_x)
        min_y, max_y = min(all_y), max(all_y)
        bw = max_x - min_x
        bh = max_y - min_y
        if bw * bh >= 0.03 * total_area and bw * bh <= 0.95 * total_area:
            return (min_x, min_y, bw, bh), detected_wall_lines

    # Fallback to largest non-trivial contour
    if contours:
        largest_c = max(contours, key=cv2.contourArea)
        x, y, bw, bh = cv2.boundingRect(largest_c)
        if bw * bh >= 0.02 * total_area:
            return (x, y, bw, bh), detected_wall_lines

    return None, detected_wall_lines


# ==============================================================================
# OCR PREPROCESSING, DIMENSION PARSING & ROOM/LAYOUT EXTRACTION
# ==============================================================================

_ROOM_KEYWORD_MAP: List[Tuple[str, str, str]] = [
    (r'\bMASTER\s*BED(?:ROOM)?\b', 'Master Bedroom', 'bedroom'),
    (r'\bBED\s*ROOM\b|\bBEDROOM\b|\bBED\b', 'Bedroom', 'bedroom'),
    (r'\bLIVING\s*(?:ROOM|AREA)?\b|\bLOUNGE\b|\bDRAWING\b', 'Living Area', 'living'),
    (r'\bDINING\s*(?:ROOM|AREA)?\b', 'Dining', 'dining'),
    (r'\bKITCHEN\b|\bPANTRY\b', 'Kitchen', 'kitchen'),
    (r'\bBATH\s*ROOM\b|\bBATHROOM\b|\bTOILET\b|\bWC\b|\bWASHROOM\b', 'Bathroom', 'bathroom'),
    (r'\bUTILITY\b|\bSTORE\b|\bSTORAGE\b|\bLAUNDRY\b', 'Utility / Storage', 'storage'),
    (r'\bSTUDY\b|\bOFFICE\b|\bWORKSHOP\b', 'Study / Office', 'custom'),
    (r'\bFOYER\b|\bENTRY\b|\bPORCH\b|\bLOBBY\b', 'Entry Foyer', 'vestibule'),
    (r'\bCORRIDOR\b|\bPASSAGE\b|\bHALLWAY\b', 'Corridor', 'circulation'),
    (r'\bBALCONY\b|\bVERANDAH\b|\bSITOUT\b|\bTERRACE\b', 'Verandah / Balcony', 'waiting'),
    (r'\bHALL\b|\bCOMMUNAL\b', 'Communal Hall', 'communal'),
]


def _prepare_ocr_image(img_bgr: np.ndarray) -> Tuple[np.ndarray, float]:
    """
    Upscales small/low-res floor plans and applies CLAHE + unsharp sharpening
    so small edge dimension labels (e.g., 7000, 11725) remain crisp for OCR.
    Returns (enhanced_gray_or_bgr, ocr_scale_factor).
    """
    h, w = img_bgr.shape[:2]
    ocr_scale = 1.0
    min_side = min(h, w)
    max_side = max(h, w)
    if min_side < 1400 and max_side < 3200:
        target_scale = min(2.5, 1600.0 / max(min_side, 1), 3400.0 / max(max_side, 1))
        if target_scale > 1.15:
            ocr_scale = target_scale
            img_bgr = cv2.resize(
                img_bgr,
                (int(round(w * ocr_scale)), int(round(h * ocr_scale))),
                interpolation=cv2.INTER_CUBIC,
            )

    gray = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2GRAY)
    clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
    enhanced = clahe.apply(gray)
    blurred = cv2.GaussianBlur(enhanced, (0, 0), sigmaX=1.2)
    sharpened = cv2.addWeighted(enhanced, 1.55, blurred, -0.55, 0)
    return cv2.cvtColor(sharpened, cv2.COLOR_GRAY2BGR), ocr_scale


def _invoke_windows_ocr_on_image(img_bgr: np.ndarray) -> List[Dict[str, Any]]:
    """
    Uses built-in Windows.Media.Ocr.OcrEngine (offline, zero external dependencies)
    to extract word tokens and bounding boxes from an image.
    Returns [] gracefully on non-Windows hosts or if WinRT OCR is unavailable.
    """
    if os.name != "nt":
        return []

    ps_path = os.path.join(os.path.dirname(__file__), "win_ocr.ps1")
    if not os.path.isfile(ps_path):
        return []

    tmp_path = None
    try:
        fd, tmp_path = tempfile.mkstemp(suffix=".png")
        os.close(fd)
        if not cv2.imwrite(tmp_path, img_bgr):
            return []

        creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        proc = subprocess.run(
            ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", ps_path, tmp_path],
            capture_output=True,
            text=True,
            timeout=10,
            creationflags=creationflags,
        )
        if proc.returncode != 0 or not proc.stdout.strip():
            return []
        raw = json.loads(proc.stdout.strip())
        if isinstance(raw, dict):
            raw = [raw]
        if not isinstance(raw, list):
            return []
        return [t for t in raw if isinstance(t, dict) and str(t.get("text", "")).strip()]
    except Exception:
        return []
    finally:
        if tmp_path and os.path.exists(tmp_path):
            try:
                os.remove(tmp_path)
            except OSError:
                pass


def _extract_ocr_tokens(img_bgr: np.ndarray) -> List[Dict[str, Any]]:
    """
    Extracts OCR tokens (with original-image pixel coordinates) across both
    horizontal (0°) and vertical (90° CW rotated) orientations so vertical edge
    dimensions (e.g. 11725 along the left/right border) are also captured.
    """
    orig_h, orig_w = img_bgr.shape[:2]
    prep_bgr, ocr_scale = _prepare_ocr_image(img_bgr)
    pad = 48
    prep_padded = cv2.copyMakeBorder(prep_bgr, pad, pad, pad, pad, cv2.BORDER_CONSTANT, value=(255, 255, 255))
    prep_h, prep_w = prep_padded.shape[:2]

    tokens: List[Dict[str, Any]] = []
    # Pass 1: 0 degrees
    for tok in _invoke_windows_ocr_on_image(prep_padded):
        ox = max(0.0, (float(tok["x"]) - pad) / ocr_scale)
        oy = max(0.0, (float(tok["y"]) - pad) / ocr_scale)
        tokens.append({
            "text": str(tok["text"]).strip(),
            "x": ox,
            "y": oy,
            "w": float(tok["w"]) / ocr_scale,
            "h": float(tok["h"]) / ocr_scale,
            "axis": "x",
        })

    # Pass 2: 90 degrees clockwise (makes vertical edge text horizontal)
    rot_bgr = cv2.rotate(prep_padded, cv2.ROTATE_90_CLOCKWISE)
    for tok in _invoke_windows_ocr_on_image(rot_bgr):
        rx, ry, rw, rh = float(tok["x"]), float(tok["y"]), float(tok["w"]), float(tok["h"])
        # Map 90° CW coords back to prep_padded, then remove pad
        ox = max(0.0, (ry - pad) / ocr_scale)
        oy = max(0.0, ((prep_h - (rx + rw)) - pad) / ocr_scale)
        ow = max(1.0, rh / ocr_scale)
        oh = max(1.0, rw / ocr_scale)
        if ox < orig_w and oy < orig_h:
            tokens.append({
                "text": str(tok["text"]).strip(),
                "x": ox,
                "y": oy,
                "w": ow,
                "h": oh,
                "axis": "y",
            })

    return tokens


def _normalize_ocr_number_text(raw: str) -> str:
    s = raw.strip()
    # Fix common OCR letter-for-digit confusions inside numeric strings
    if re.search(r'\d', s):
        s = re.sub(r'(?<=\d)[oO](?=[\d.,]|$)|^[oO](?=\d)', '0', s)
        s = re.sub(r'(?<=\d)[lI](?=[\d.,]|$)|^[lI](?=\d)', '1', s)
    return s


def _extract_outer_dimensions_from_ocr(
    tokens: List[Dict[str, Any]],
    outer_box: Optional[Tuple[int, int, int, int]],
    img_w: int,
    img_h: int,
) -> Dict[str, Any]:
    """
    Infers outer building dimensions (in meters) and optional scale ratio from
    OCR tokens, including unitless millimeter numbers >= 1000 (e.g. 7000, 11725).
    """
    bx, by, bw, bh = outer_box if outer_box else (int(img_w * 0.1), int(img_h * 0.1), int(img_w * 0.8), int(img_h * 0.8))
    horiz_cands: List[Tuple[float, str, Dict[str, Any]]] = []
    vert_cands: List[Tuple[float, str, Dict[str, Any]]] = []
    detected_scale: Optional[str] = None

    # Merge adjacent tokens on similar baseline for dual or unit-suffixed strings (e.g. "7000 mm")
    for idx, tok in enumerate(tokens):
        raw = _normalize_ocr_number_text(tok["text"])
        if not detected_scale:
            sc = parse_scale_string(raw)
            if sc:
                detected_scale = f"1:{int(sc)}"

        parsed = parse_dimension_value(raw)
        if not parsed and idx + 1 < len(tokens):
            nxt = tokens[idx + 1]
            if abs((tok["y"] + tok["h"] / 2) - (nxt["y"] + nxt["h"] / 2)) < max(tok["h"], nxt["h"]) * 0.8:
                combined = f"{raw} {_normalize_ocr_number_text(nxt['text'])}"
                parsed = parse_dimension_value(combined)

        if not parsed:
            continue
        val_m, unit = parsed
        if val_m < 1.5 or val_m > 80.0:
            continue

        cx = tok["x"] + tok["w"] / 2.0
        cy = tok["y"] + tok["h"] / 2.0

        is_horiz_zone = (cy <= by + bh * 0.18 or cy >= by + bh * 0.82) and (bx - bw * 0.15 <= cx <= bx + bw * 1.15)
        is_vert_zone = (cx <= bx + bw * 0.18 or cx >= bx + bw * 0.82) and (by - bh * 0.15 <= cy <= by + bh * 1.15)

        if tok.get("axis") == "y" or (is_vert_zone and not is_horiz_zone):
            if is_vert_zone:
                vert_cands.append((val_m, unit, tok))
        elif is_horiz_zone:
            horiz_cands.append((val_m, unit, tok))

    dim_h: Optional[float] = max((c[0] for c in horiz_cands), default=None)
    dim_v: Optional[float] = max((c[0] for c in vert_cands), default=None)
    unit_used = (
        (max(horiz_cands, key=lambda c: c[0])[1] if horiz_cands else None)
        or (max(vert_cands, key=lambda c: c[0])[1] if vert_cands else None)
    )

    annotations: List[Dict[str, Any]] = []
    for val_m, unit, tok in horiz_cands + vert_cands:
        annotations.append({
            "text": f"{tok['text']} ({val_m:.2f} m)",
            "value_m": round(val_m, 2),
            "unit": unit,
            "orientation": "vertical" if tok.get("axis") == "y" else "horizontal",
            "box": [int(tok["x"]), int(tok["y"]), int(tok["w"]), int(tok["h"])],
        })

    length_m: Optional[float] = None
    width_m: Optional[float] = None
    if dim_h and dim_v:
        length_m = round(max(dim_h, dim_v), 2)
        width_m = round(min(dim_h, dim_v), 2)
    elif dim_h and bw > 0 and bh > 0:
        other = dim_h * (bh / float(bw))
        length_m = round(max(dim_h, other), 2)
        width_m = round(min(dim_h, other), 2)
    elif dim_v and bw > 0 and bh > 0:
        other = dim_v * (bw / float(bh))
        length_m = round(max(dim_v, other), 2)
        width_m = round(min(dim_v, other), 2)

    return {
        "length_m": length_m,
        "width_m": width_m,
        "unit": unit_used,
        "detected_scale": detected_scale,
        "annotations": annotations,
    }


def _match_room_label(text: str) -> Optional[Tuple[str, str]]:
    for pattern, label, purpose in _ROOM_KEYWORD_MAP:
        if re.search(pattern, text, re.IGNORECASE):
            return label, purpose
    return None


def extract_floorplan_layout(
    binary: np.ndarray,
    outer_box_proc: Optional[Tuple[int, int, int, int]],
    wall_lines: List[Tuple[int, int, int, int]],
    length_m: Optional[float],
    width_m: Optional[float],
    ocr_tokens: List[Dict[str, Any]],
    scale_factor: float,
) -> Optional[Dict[str, Any]]:
    """
    Extracts actual internal rooms, semantic labels, and internal partition walls
    from the uploaded floor plan inside outer_box_proc.
    Returns None if layout extraction cannot reliably find internal zones.
    """
    if not outer_box_proc or not length_m or not width_m or length_m <= 0 or width_m <= 0:
        return None

    bx, by, bw, bh = outer_box_proc
    if bw < 40 or bh < 40:
        return None

    # Determine orientation mapping so longer axis maps to X (length_m) and shorter to Z (width_m)
    transpose = bh > bw
    wall_t = 0.23
    pt = 0.12

    def _px_to_meters(px_x: float, px_y: float) -> Tuple[float, float]:
        nx = max(0.0, min(1.0, (px_x - bx) / float(bw)))
        nz = max(0.0, min(1.0, (px_y - by) / float(bh)))
        if transpose:
            return nz * length_m, nx * width_m
        return nx * length_m, nz * width_m

    def _span_to_meters(pw: float, ph: float) -> Tuple[float, float]:
        if transpose:
            return (ph / float(bh)) * length_m, (pw / float(bw)) * width_m
        return (pw / float(bw)) * length_m, (ph / float(bh)) * width_m

    # Build enclosed interior room mask inside outer_box_proc
    roi = binary[by:by + bh, bx:bx + bw]
    k_len = max(11, int(min(bw, bh) * 0.025))
    h_k = cv2.getStructuringElement(cv2.MORPH_RECT, (k_len, 1))
    v_k = cv2.getStructuringElement(cv2.MORPH_RECT, (1, k_len))
    walls_roi = cv2.bitwise_or(cv2.morphologyEx(roi, cv2.MORPH_OPEN, h_k), cv2.morphologyEx(roi, cv2.MORPH_OPEN, v_k))
    # Bridge door gaps (~18px) so enclosed rooms separate cleanly
    gap_k = max(9, int(min(bw, bh) * 0.03))
    walls_closed = cv2.bitwise_or(
        cv2.morphologyEx(walls_roi, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_RECT, (gap_k, 3))),
        cv2.morphologyEx(walls_roi, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_RECT, (3, gap_k))),
    )
    free_space = cv2.bitwise_not(walls_closed)
    # Seal 2px outer border so interior rooms stay inside outer_box
    free_space[:2, :] = 0
    free_space[-2:, :] = 0
    free_space[:, :2] = 0
    free_space[:, -2:] = 0

    num_labels, _, stats, _ = cv2.connectedComponentsWithStats(free_space, connectivity=4)
    roi_area = float(bw * bh)
    raw_rooms: List[Dict[str, Any]] = []
    for idx in range(1, num_labels):
        rx = int(stats[idx, cv2.CC_STAT_LEFT])
        ry = int(stats[idx, cv2.CC_STAT_TOP])
        rw = int(stats[idx, cv2.CC_STAT_WIDTH])
        rh = int(stats[idx, cv2.CC_STAT_HEIGHT])
        area = int(stats[idx, cv2.CC_STAT_AREA])
        if area < 0.022 * roi_area or area > 0.96 * roi_area:
            continue
        x_m, z_m = _px_to_meters(bx + rx, by + ry)
        w_m, d_m = _span_to_meters(rw, rh)
        if w_m < 0.8 or d_m < 0.8:
            continue
        raw_rooms.append({
            "rx_proc": bx + rx,
            "ry_proc": by + ry,
            "rw_proc": rw,
            "rh_proc": rh,
            "x": round(max(wall_t, min(length_m - wall_t - 0.6, x_m)), 4),
            "z": round(max(wall_t, min(width_m - wall_t - 0.6, z_m)), 4),
            "width_m": round(min(w_m, length_m - 2 * wall_t), 4),
            "depth_m": round(min(d_m, width_m - 2 * wall_t), 4),
        })

    # Convert OCR tokens to proc coordinates and match room labels inside outer_box
    ocr_room_hits: List[Dict[str, Any]] = []
    for tok in ocr_tokens:
        if tok.get("axis") == "y":
            continue
        tx = tok["x"] * scale_factor
        ty = tok["y"] * scale_factor
        tw = tok["w"] * scale_factor
        th = tok["h"] * scale_factor
        cx = tx + tw / 2.0
        cy = ty + th / 2.0
        if bx <= cx <= bx + bw and by <= cy <= by + bh:
            matched = _match_room_label(tok["text"])
            if matched:
                ocr_room_hits.append({"label": matched[0], "purpose": matched[1], "cx": cx, "cy": cy})

    # If OpenCV merged rooms into <=1 giant component but OCR found >=2 room labels,
    # partition the interior into clean zones around the OCR room centers.
    if len(raw_rooms) <= 1 and len(ocr_room_hits) >= 2:
        raw_rooms = []
        hits_sorted = sorted(ocr_room_hits, key=lambda h: (round(h["cy"] / max(bh * 0.25, 1.0)), h["cx"]))
        n = len(hits_sorted)
        cols = 2 if n >= 2 else 1
        rows_cnt = int(np.ceil(n / float(cols)))
        in_l = max(1.0, length_m - 2 * wall_t)
        in_w = max(1.0, width_m - 2 * wall_t)
        cell_w = in_l / cols
        cell_d = in_w / rows_cnt
        for idx, hit in enumerate(hits_sorted):
            r_i = idx // cols
            c_i = idx % cols
            rx_m = wall_t + c_i * cell_w
            rz_m = wall_t + r_i * cell_d
            raw_rooms.append({
                "x": round(rx_m, 4),
                "z": round(rz_m, 4),
                "width_m": round(max(0.8, cell_w - (pt if c_i < cols - 1 else 0.0)), 4),
                "depth_m": round(max(0.8, cell_d - (pt if r_i < rows_cnt - 1 else 0.0)), 4),
                "label": hit["label"],
                "purpose": hit["purpose"],
            })

    if not raw_rooms:
        return None

    # Assign labels to OpenCV-segmented rooms from OCR tokens inside each room
    used_counts: Dict[str, int] = {}
    rooms_out: List[Dict[str, Any]] = []
    for idx, rm in enumerate(raw_rooms):
        label = rm.get("label")
        purpose = rm.get("purpose")
        if not label and "rx_proc" in rm:
            rx0, ry0, rw0, rh0 = rm["rx_proc"], rm["ry_proc"], rm["rw_proc"], rm["rh_proc"]
            hits = [h for h in ocr_room_hits if rx0 <= h["cx"] <= rx0 + rw0 and ry0 <= h["cy"] <= ry0 + rh0]
            if hits:
                label = hits[0]["label"]
                purpose = hits[0]["purpose"]
        if not label:
            label = f"Zone {idx + 1}"
            purpose = "custom"
        used_counts[label] = used_counts.get(label, 0) + 1
        final_label = label if used_counts[label] == 1 else f"{label} {used_counts[label]}"
        rooms_out.append({
            "id": f"fp_room_{idx + 1}",
            "label": final_label,
            "purpose": purpose or "custom",
            "x": rm["x"],
            "z": rm["z"],
            "width_m": rm["width_m"],
            "depth_m": rm["depth_m"],
            "area_m2": round(rm["width_m"] * rm["depth_m"], 2),
            "is_open": False,
        })

    # Extract internal partition walls from interior Hough lines
    partitions_out: List[Dict[str, Any]] = []
    margin_px = max(12, int(min(bw, bh) * 0.04))
    seen_parts: List[Tuple[str, float, float, float]] = []
    for x1, y1, x2, y2 in wall_lines:
        mx = (x1 + x2) / 2.0
        my = (y1 + y2) / 2.0
        if not (bx + margin_px <= mx <= bx + bw - margin_px and by + margin_px <= my <= by + bh - margin_px):
            continue
        dx = abs(x2 - x1)
        dy = abs(y2 - y1)
        is_img_horiz = dx >= dy
        p1x, p1z = _px_to_meters(min(x1, x2), min(y1, y2))
        p2x, p2z = _px_to_meters(max(x1, x2), max(y1, y2))
        axis = ("z" if is_img_horiz else "x") if transpose else ("x" if is_img_horiz else "z")
        if axis == "x":
            seg_len = abs(p2x - p1x)
            if seg_len < 0.7:
                continue
            px_m = max(wall_t, min(length_m - wall_t - seg_len, min(p1x, p2x)))
            pz_m = max(wall_t + 0.3, min(width_m - wall_t - 0.3, (p1z + p2z) / 2.0))
            sig = ("x", round(pz_m, 1), round(px_m, 1), round(seg_len, 1))
            if any(s[0] == "x" and abs(s[1] - sig[1]) < 0.35 and abs(s[2] - sig[2]) < 0.5 for s in seen_parts):
                continue
            seen_parts.append(sig)
            partitions_out.append({
                "id": f"fp_part_{len(partitions_out) + 1}",
                "role": "partition",
                "axis": "x",
                "x": round(px_m, 4),
                "z": round(pz_m, 4),
                "length_m": round(seg_len, 4),
                "thickness_m": pt,
                "height_m": 2.8,
                "y_bottom_m": 0.15,
                "facade": "interior",
                "material_id": "mud_brick",
                "has_insulation": False,
                "insulation_thickness_m": 0.0,
                "is_open": False,
            })
        else:
            seg_len = abs(p2z - p1z)
            if seg_len < 0.7:
                continue
            px_m = max(wall_t + 0.3, min(length_m - wall_t - 0.3, (p1x + p2x) / 2.0))
            pz_m = max(wall_t, min(width_m - wall_t - seg_len, min(p1z, p2z)))
            sig = ("z", round(px_m, 1), round(pz_m, 1), round(seg_len, 1))
            if any(s[0] == "z" and abs(s[1] - sig[1]) < 0.35 and abs(s[2] - sig[2]) < 0.5 for s in seen_parts):
                continue
            seen_parts.append(sig)
            partitions_out.append({
                "id": f"fp_part_{len(partitions_out) + 1}",
                "role": "partition",
                "axis": "z",
                "x": round(px_m, 4),
                "z": round(pz_m, 4),
                "length_m": pt,
                "thickness_m": round(seg_len, 4),
                "height_m": 2.8,
                "y_bottom_m": 0.15,
                "facade": "interior",
                "material_id": "mud_brick",
                "has_insulation": False,
                "insulation_thickness_m": 0.0,
                "is_open": False,
            })

    return {
        "source": "floorplan_cv_ocr",
        "rooms": rooms_out,
        "partitions": partitions_out,
    }


def draw_architectural_annotations(
    img_bgr: np.ndarray,
    outer_box: Optional[Tuple[int, int, int, int]],
    wall_lines: List[Tuple[int, int, int, int]],
    length_m: Optional[float],
    width_m: Optional[float],
    pixel_length: float,
    pixel_width: float,
    has_dimensions: bool,
    detected_scale: Optional[str],
    extracted_rooms: Optional[List[Dict[str, Any]]] = None,
) -> np.ndarray:
    """
    Renders non-obscuring verification overlays:
    - Places AASHRAY dimension summary badges in an external top header strip
      so edge dimension numbers on the drawing are NEVER covered.
    - Draws subtle outer boundary outline without opaque blocks over edge text.
    """
    top_pad = 44
    side_pad = 12
    bot_pad = 12
    annotated = cv2.copyMakeBorder(
        img_bgr,
        top_pad,
        bot_pad,
        side_pad,
        side_pad,
        cv2.BORDER_CONSTANT,
        value=(242, 248, 250),
    )

    # Top header bar (completely outside the original floor plan)
    cv2.rectangle(annotated, (0, 0), (annotated.shape[1], top_pad - 2), (6, 76, 66), -1)
    if has_dimensions and length_m and width_m:
        header_txt = f"Detected Footprint: {length_m:.2f} m x {width_m:.2f} m"
        if detected_scale:
            header_txt += f"  |  Scale {detected_scale}"
        if extracted_rooms:
            header_txt += f"  |  {len(extracted_rooms)} Rooms Extracted"
    else:
        header_txt = f"Envelope: {int(pixel_length)} px x {int(pixel_width)} px (Calibration Required)"
    cv2.putText(
        annotated,
        header_txt,
        (14, 27),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.55,
        (255, 255, 255),
        1,
        cv2.LINE_AA,
    )

    # Subtle structural wall highlights (shifted by padding)
    for x1, y1, x2, y2 in wall_lines:
        cv2.line(
            annotated,
            (x1 + side_pad, y1 + top_pad),
            (x2 + side_pad, y2 + top_pad),
            (200, 140, 40),
            1,
            cv2.LINE_AA,
        )

    # Thin outer envelope outline with corner brackets (does not cover edge text)
    if outer_box:
        bx, by, bw, bh = outer_box
        bx += side_pad
        by += top_pad
        cv2.rectangle(annotated, (bx, by), (bx + bw, by + bh), (34, 130, 75), 2)
        corner_len = min(18, bw // 6, bh // 6)
        cv2.line(annotated, (bx, by), (bx + corner_len, by), (6, 76, 66), 3)
        cv2.line(annotated, (bx, by), (bx, by + corner_len), (6, 76, 66), 3)
        cv2.line(annotated, (bx + bw, by + bh), (bx + bw - corner_len, by + bh), (6, 76, 66), 3)
        cv2.line(annotated, (bx + bw, by + bh), (bx + bw, by + bh - corner_len), (6, 76, 66), 3)

    return annotated


def analyze_floorplan_image(
    file_bytes: bytes,
    filename: str,
    reference_length_m: Optional[float] = None,
    reference_pixel_span: Optional[float] = None,
    scale_ratio: Optional[str] = None
) -> Dict[str, Any]:
    """
    Main Computer Vision Floor Plan Dimension & Layout Detection Engine.
    Executes deterministic OpenCV + OCR processing:
    1. Preprocessing (Grayscale, blur, adaptive & Otsu binarization)
    2. Wall & Boundary Detection (Morphological kernels, HoughLinesP, external contour)
    3. OCR Dimension Extraction (including unitless mm >= 1000) & Scale Calibration
    4. Internal Room & Partition Layout Extraction
    5. Non-obscuring Visual Verification Generation
    """
    # 1. Load and validate
    img_bgr = load_file_to_image(file_bytes, filename)
    orig_h, orig_w = img_bgr.shape[:2]

    # 2. Preprocess
    img_proc, binary, scale_factor = preprocess_floorplan(img_bgr)

    # 3. Detect walls and outer building boundary
    outer_box_proc, wall_lines = detect_walls_and_envelope(binary, img_proc)

    # Scale outer_box back to original image coordinates if image was resized
    outer_box: Optional[Tuple[int, int, int, int]] = None
    if outer_box_proc:
        ob_x = int(outer_box_proc[0] / scale_factor)
        ob_y = int(outer_box_proc[1] / scale_factor)
        ob_w = int(outer_box_proc[2] / scale_factor)
        ob_h = int(outer_box_proc[3] / scale_factor)
        outer_box = (ob_x, ob_y, ob_w, ob_h)
        pixel_length = float(max(ob_w, ob_h))
        pixel_width = float(min(ob_w, ob_h))
    else:
        pixel_length = float(int(orig_w * 0.75))
        pixel_width = float(int(orig_h * 0.75))

    # 4. Run OCR for dimensions, scale, and room labels
    ocr_tokens = _extract_ocr_tokens(img_bgr)
    ocr_dims = _extract_outer_dimensions_from_ocr(ocr_tokens, outer_box, orig_w, orig_h)

    # Targeted edge-strip OCR fallback if one axis dimension is missing near outer_box
    if outer_box and (len(ocr_dims.get("annotations", [])) < 2):
        bx, by, bw, bh = outer_box
        strips = [
            ("left", 0, 0, max(10, bx - 4), orig_h, "y"),
            ("right", min(orig_w - 1, bx + bw + 4), 0, orig_w, orig_h, "y"),
            ("top", 0, 0, orig_w, max(10, by - 4), "x"),
            ("bottom", 0, min(orig_h - 1, by + bh + 4), orig_w, orig_h, "x"),
        ]
        added_strip = False
        for _, sx0, sy0, sx1, sy1, ax in strips:
            if sx1 - sx0 < 20 or sy1 - sy0 < 20:
                continue
            crop = img_bgr[sy0:sy1, sx0:sx1]
            prep_c, sc_c = _prepare_ocr_image(crop)
            pad_c = 40
            prep_c = cv2.copyMakeBorder(prep_c, pad_c, pad_c, pad_c, pad_c, cv2.BORDER_CONSTANT, value=(255, 255, 255))
            for tok in _invoke_windows_ocr_on_image(prep_c):
                tx = sx0 + max(0.0, (float(tok["x"]) - pad_c) / sc_c)
                ty = sy0 + max(0.0, (float(tok["y"]) - pad_c) / sc_c)
                ocr_tokens.append({
                    "text": str(tok["text"]).strip(),
                    "x": tx,
                    "y": ty,
                    "w": float(tok["w"]) / sc_c,
                    "h": float(tok["h"]) / sc_c,
                    "axis": ax,
                })
                added_strip = True
        if added_strip:
            ocr_dims = _extract_outer_dimensions_from_ocr(ocr_tokens, outer_box, orig_w, orig_h)

    # 5. Dimension calculation & Scale calibration
    length_m: Optional[float] = None
    width_m: Optional[float] = None
    detected_unit: Optional[str] = None
    detected_scale: Optional[str] = None
    confidence = 0.0
    has_dimensions = False
    message = ""
    annotations: List[Dict[str, Any]] = ocr_dims.get("annotations", [])

    parsed_scale = parse_scale_string(scale_ratio) if scale_ratio else None
    if parsed_scale:
        detected_scale = f"1:{int(parsed_scale)}"
    elif ocr_dims.get("detected_scale"):
        detected_scale = ocr_dims["detected_scale"]
        parsed_scale = parse_scale_string(detected_scale)

    # CASE A: User provided a known reference measurement in meters (e.g. 6.0m)
    if reference_length_m and reference_length_m > 0:
        ref_span = reference_pixel_span if (reference_pixel_span and reference_pixel_span > 0) else pixel_length
        meters_per_pixel = reference_length_m / max(ref_span, 1.0)
        length_m = round(reference_length_m, 2)
        width_m = round(pixel_width * meters_per_pixel, 2)
        detected_unit = "m (user calibrated)"
        has_dimensions = True
        confidence = 0.95
        message = (
            f"Successfully calibrated floor plan from reference measurement of {reference_length_m:.2f} m: "
            f"detected Length = {length_m} m, Width = {width_m} m ({int(pixel_length)}px × {int(pixel_width)}px)."
        )

    # CASE B: OCR automatically detected outer dimensions (including unitless mm >= 1000)
    elif ocr_dims.get("length_m") and ocr_dims.get("width_m"):
        length_m = ocr_dims["length_m"]
        width_m = ocr_dims["width_m"]
        detected_unit = ocr_dims.get("unit") or "mm (inferred)"
        has_dimensions = True
        confidence = 0.90 if len(annotations) >= 2 else 0.84
        message = (
            f"Automatically detected floor plan dimensions ({detected_unit}): "
            f"Length = {length_m:.2f} m, Width = {width_m:.2f} m."
        )

    # CASE C: Drawing scale ratio provided or detected via OCR (e.g. 1:100, 1:50)
    elif parsed_scale and outer_box:
        dpi = 144.0 if filename.lower().endswith('.pdf') else 96.0
        meters_per_pixel = (0.0254 / dpi) * parsed_scale
        calc_l = outer_box[2] * meters_per_pixel
        calc_w = outer_box[3] * meters_per_pixel
        length_m = round(max(calc_l, calc_w), 2)
        width_m = round(min(calc_l, calc_w), 2)
        detected_unit = "m (from scale)"
        has_dimensions = True
        confidence = 0.90
        message = (
            f"Detected architectural scale {detected_scale}. "
            f"Calculated dimensions from floor plan wall geometry: {length_m} m × {width_m} m."
        )

    # CASE D: Pure image with no readable dimension labels or scale
    else:
        has_dimensions = False
        length_m = None
        width_m = None
        detected_unit = "pixels"
        confidence = 0.70 if outer_box else 0.30
        message = (
            f"Floor plan boundary detected ({int(pixel_length)}px × {int(pixel_width)}px). "
            f"A 2D floor-plan image alone cannot reveal real-world meters without scale. "
            f"Please enter one known reference measurement (e.g. length in meters) or scale ratio below to calibrate."
        )

    # 6. Extract internal rooms and partitions when dimensions are known
    extracted_layout = extract_floorplan_layout(
        binary=binary,
        outer_box_proc=outer_box_proc,
        wall_lines=wall_lines,
        length_m=length_m,
        width_m=width_m,
        ocr_tokens=ocr_tokens,
        scale_factor=scale_factor,
    )

    # 7. Render non-obscuring visual dimension verification preview
    annotated = draw_architectural_annotations(
        img_proc,
        outer_box_proc,
        wall_lines,
        length_m,
        width_m,
        pixel_length,
        pixel_width,
        has_dimensions,
        detected_scale,
        extracted_rooms=extracted_layout.get("rooms") if extracted_layout else None,
    )

    preview_b64 = image_to_base64_data_url(annotated, ".png")
    raw_preview_b64 = image_to_base64_data_url(img_proc, ".png")

    return {
        "success": True,
        "has_dimensions": has_dimensions,
        "length_m": length_m,
        "width_m": width_m,
        "pixel_length": pixel_length,
        "pixel_width": pixel_width,
        "detected_unit": detected_unit,
        "detected_scale": detected_scale,
        "confidence": confidence,
        "message": message,
        "annotations": annotations,
        "extracted_layout": extracted_layout,
        "preview_image": preview_b64,
        "raw_preview_image": raw_preview_b64,
        "image_width": orig_w,
        "image_height": orig_h,
        "outer_box": {
            "x": outer_box[0],
            "y": outer_box[1],
            "width": outer_box[2],
            "height": outer_box[3]
        } if outer_box else None
    }
