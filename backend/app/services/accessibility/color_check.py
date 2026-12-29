import io
from dataclasses import dataclass

import numpy as np
from PIL import Image

# Simplified Machado (2009) full-severity linear RGB simulation matrices.
_PROTANOPIA_MATRIX = np.array(
    [
        [0.152286, 1.052583, -0.204868],
        [0.114503, 0.786281, 0.099216],
        [-0.003882, -0.048116, 1.051998],
    ]
)

_DEUTERANOPIA_MATRIX = np.array(
    [
        [0.367322, 0.860646, -0.227968],
        [0.280085, 0.672501, 0.047413],
        [-0.011820, 0.042940, 0.968881],
    ]
)

_TRITANOPIA_MATRIX = np.array(
    [
        [1.255528, -0.076749, -0.178779],
        [-0.078411, 0.930809, 0.147602],
        [0.004733, 0.691367, 0.303900],
    ]
)


@dataclass
class ImageColorAnalysis:
    possible_color_reliance: bool
    affected_subtypes: list[str]
    max_shift_ratio: float
    note: str


def _simulate_cvd(rgb: np.ndarray, matrix: np.ndarray) -> np.ndarray:
    simulated = rgb @ matrix.T
    return np.clip(simulated, 0.0, 255.0)


def analyze_image_color_safety(
    image_bytes: bytes,
    shift_threshold: float = 18.0,
) -> ImageColorAnalysis:
    """Estimate whether an image has distinct saturated red/green/blue regions that collapse under CVD.

    This is a heuristic signal only; faculty must manually confirm whether meaning relies on color alone.
    """
    try:
        with Image.open(io.BytesIO(image_bytes)) as img:
            thumb = img.convert("RGB").resize((64, 64))
            arr = np.asarray(thumb, dtype=np.float32)
    except Exception:
        return ImageColorAnalysis(
            possible_color_reliance=False,
            affected_subtypes=[],
            max_shift_ratio=0.0,
            note="Could not decode image pixels for color-safety heuristic.",
        )

    pixels = arr.reshape(-1, 3)
    # Ignore near-white background and near-black text/line art.
    chroma = pixels.max(axis=1) - pixels.min(axis=1)
    saturated = pixels[chroma > 45.0]
    if len(saturated) < 25:
        return ImageColorAnalysis(
            possible_color_reliance=False,
            affected_subtypes=[],
            max_shift_ratio=0.0,
            note="Mostly monochrome or low-saturation image; low color-reliance risk.",
        )

    # Check red-green / blue-yellow spread collapse across saturated pixels.
    orig_spread = float(np.mean(np.std(saturated, axis=0)))
    if orig_spread < 1.0:
        return ImageColorAnalysis(
            possible_color_reliance=False,
            affected_subtypes=[],
            max_shift_ratio=0.0,
            note="Uniform color region detected.",
        )

    affected: list[str] = []
    max_shift = 0.0
    for label, mat in (
        ("colorblind_protanopia", _PROTANOPIA_MATRIX),
        ("colorblind_deuteranopia", _DEUTERANOPIA_MATRIX),
        ("colorblind_tritanopia", _TRITANOPIA_MATRIX),
    ):
        sim = _simulate_cvd(saturated, mat)
        diff = float(np.mean(np.linalg.norm(saturated - sim, axis=1)))
        max_shift = max(max_shift, diff)
        if diff >= shift_threshold:
            affected.append(label)

    if affected:
        return ImageColorAnalysis(
            possible_color_reliance=True,
            affected_subtypes=affected,
            max_shift_ratio=round(max_shift, 2),
            note=(
                f"Detected saturated colors with perceptual shift ({round(max_shift, 1)}) under CVD simulation "
                f"({', '.join(affected)}). Verify labels/patterns do not rely on color alone."
            ),
        )

    return ImageColorAnalysis(
        possible_color_reliance=False,
        affected_subtypes=[],
        max_shift_ratio=round(max_shift, 2),
        note="No strong color-shift risk detected by heuristic.",
    )


def relative_luminance(rgb: tuple[int, int, int]) -> float:
    """Compute WCAG 2.2 relative luminance for an sRGB triplet."""
    def _channel(c: int) -> float:
        s = c / 255.0
        return s / 12.92 if s <= 0.03928 else ((s + 0.055) / 1.055) ** 2.4

    r, g, b = rgb
    return 0.2126 * _channel(r) + 0.7152 * _channel(g) + 0.0722 * _channel(b)


def wcag_contrast_ratio(fg: tuple[int, int, int], bg: tuple[int, int, int]) -> float:
    """Compute WCAG 2.2 contrast ratio between two sRGB colors."""
    l1 = relative_luminance(fg)
    l2 = relative_luminance(bg)
    lighter, darker = (l1, l2) if l1 >= l2 else (l2, l1)
    return round((lighter + 0.05) / (darker + 0.05), 2)
