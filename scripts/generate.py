#!/usr/bin/env python3
"""
High-detail animated ASCII GitHub profile banner generator for hensmth/hensmth.

Decomposes a looping animation via temporal-median layer separation:
  1. Static denoised foreground portrait (Perfect Cell) extracted via hole-filled
     largest-connected-component segmentation, rendered with 2D font-template
     shape-matched pure geometric ASCII + Difference-of-Gaussians anime ink carving.
  2. Dynamic pulsing golden energy aura layer mapped to rising energy ASCII glyphs.
  3. Dynamic crackling electric lightning layer extracted via temporal spikes and
     high-contrast bright ridges, composited in blazing cyan/white on top.
  4. Minimal right-hand typography: crisp geometric HENSMTH wordmark + syntax-colored
     tokenize("hensmth") with a loop-synced blinking block cursor.

Encodes dark and light GitHub-native GIFs via ffmpeg flat-palette optimization.
"""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import tempfile
from collections import deque
from pathlib import Path
from typing import Dict, List, Tuple

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont


# ---------------------------------------------------------------------------
# Canvas & Typography Constants
# ---------------------------------------------------------------------------

CANVAS_W = 1160
CANVAS_H = 460

# Left-hand ASCII viewport for Perfect Cell
ASCII_X = 14
ASCII_Y = 10
ASCII_W = 612
ASCII_H = 440

# Right-hand typography area
TEXT_X = 668

# Pure graphic/geometric ASCII glyph set (no letter soup, no blobby '@' overload)
SHAPE_CHARS = " .'`^\",:;!~+-_=<>/\\|()[]{}*#%"

# Dedicated rising-energy glyphs for golden aura columns (symbols + visible digits)
AURA_SYMBOLS = " .,:;!|^*+"
AURA_DIGITS = "0123456789"

# Dedicated sharp jagged glyphs for crackling lightning arcs + occasional spark digits
LIGHTNING_CHARS = "/\\~^*+=#%"
SPARK_DIGITS = "01479"

# Crisp digits woven into Cell's dark crown/arm spots & broad dark chest armor
SPOT_DIGITS = "0123456789"

# 5-row geometric block alphabet for HENSMTH (uniform height=5, crisp pixel blocks)
BLOCK_GLYPHS: Dict[str, List[str]] = {
    "H": [
        "10001",
        "10001",
        "11111",
        "10001",
        "10001",
    ],
    "E": [
        "11111",
        "10000",
        "11110",
        "10000",
        "11111",
    ],
    "N": [
        "10001",
        "11001",
        "10101",
        "10011",
        "10001",
    ],
    "S": [
        "01111",
        "10000",
        "01110",
        "00001",
        "11110",
    ],
    "M": [
        "10001",
        "11011",
        "10101",
        "10001",
        "10001",
    ],
    "T": [
        "11111",
        "00100",
        "00100",
        "00100",
        "00100",
    ],
}

# Theme definitions matching GitHub native Dark & Light canvases
THEMES = {
    "dark": {
        "bg": (13, 17, 23),            # #0d1117 GitHub dark
        "wordmark": (240, 246, 252),   # #f0f6fc crisp white
        "fn": (121, 192, 255),         # #79c0ff electric cyan
        "punct": (139, 148, 158),      # #8b949e muted slate
        "str": (242, 204, 96),         # #f2cc60 warm gold
        "cursor": (201, 209, 217),     # #c9d1d9 terminal cursor
        # Cell shading ramp (subtle shadow -> crisp luminous ink)
        "cell_mono": [
            (54, 62, 72),              # #363e48 soft shadow
            (92, 102, 114),            # #5c6672 dark slate
            (136, 146, 158),           # #88929e midtone
            (178, 188, 200),           # #b2bcc8 bright mid
            (218, 226, 235),           # #dae2eb crisp silver
            (244, 248, 252),           # #f4f8fc crisp white
        ],
        # Subtle desaturated anime accent palette (--palette anime)
        "cell_green": [
            (44, 78, 48),
            (72, 134, 78),
            (114, 186, 106),
            (164, 224, 142),
        ],
        "cell_spot_digit": (96, 174, 102),   # crisp readable emerald digits inside dark spots
        "cell_armor_digit": (108, 120, 134), # subtle readable slate digits on dark chest
        "cell_purple": [
            (120, 78, 152),
            (172, 124, 218),
        ],
        "cell_chin": [
            (178, 146, 62),
            (228, 194, 96),
        ],
        # Aura energy ramp (faint -> hot)
        "aura": [
            (130, 92, 20),
            (188, 140, 32),
            (234, 188, 70),
            (254, 234, 144),
        ],
        # Lightning ramp (halo -> blazing core)
        "lightning": [
            (88, 166, 255),            # #58a6ff electric blue
            (121, 192, 255),           # #79c0ff bright cyan
            (208, 236, 255),           # #d0ecff ice cyan
            (255, 255, 255),           # #ffffff arc core
        ],
        "is_light": False,
    },
    "light": {
        "bg": (255, 255, 255),         # #ffffff GitHub light
        "wordmark": (31, 35, 40),      # #1f2328 crisp ink
        "fn": (9, 105, 218),           # #0969da cobalt cyan
        "punct": (87, 96, 106),        # #57606a muted ink
        "str": (154, 103, 0),          # #9a6700 warm ochre
        "cursor": (31, 35, 40),        # #1f2328 cursor
        # Light mode ink ramp (light -> dark ink)
        "cell_mono": [
            (202, 208, 216),
            (148, 156, 166),
            (102, 110, 120),
            (66, 74, 83),
            (36, 41, 47),
            (16, 20, 26),
        ],
        "cell_green": [
            (136, 184, 132),
            (76, 136, 74),
            (40, 98, 44),
            (22, 64, 26),
        ],
        "cell_spot_digit": (24, 86, 32),     # crisp dark emerald digits inside light-mode spots
        "cell_armor_digit": (86, 96, 108),   # subtle readable ink digits on dark chest
        "cell_purple": [
            (136, 86, 188),
            (92, 48, 146),
        ],
        "cell_chin": [
            (196, 154, 50),
            (148, 104, 16),
        ],
        "aura": [
            (226, 188, 96),
            (198, 144, 24),
            (168, 112, 0),
            (130, 82, 0),
        ],
        "lightning": [
            (84, 174, 255),
            (33, 139, 255),
            (9, 105, 218),
            (5, 80, 174),
        ],
        "is_light": True,
    },
}


# ---------------------------------------------------------------------------
# Font Helpers
# ---------------------------------------------------------------------------

def find_mono_font(bold: bool = False) -> str:
    """Locate a crisp installed monospace font on Windows/macOS/Linux."""
    candidates = (
        [
            r"C:\Windows\Fonts\consolab.ttf",
            r"C:\Windows\Fonts\CascadiaMono.ttf",
            r"C:\Windows\Fonts\FiraMono-Regular.ttf",
            r"C:\Windows\Fonts\consola.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf",
            "/System/Library/Fonts/Menlo.ttc",
        ]
        if bold
        else [
            r"C:\Windows\Fonts\CascadiaMono.ttf",
            r"C:\Windows\Fonts\FiraMono-Regular.ttf",
            r"C:\Windows\Fonts\consola.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf",
            "/System/Library/Fonts/Menlo.ttc",
        ]
    )
    for path in candidates:
        if os.path.exists(path):
            return path
    raise FileNotFoundError("No suitable monospace TTF font found on this system.")


# ---------------------------------------------------------------------------
# 2D Font-Template Shape Matcher (Vectorized NumPy)
# ---------------------------------------------------------------------------

class ShapeMatcher:
    """Matches each (sub_h x sub_w) image cell patch to the best ASCII glyph."""

    def __init__(
        self,
        chars: str,
        font_path: str,
        render_size: int = 24,
        sub_h: int = 5,
        sub_w: int = 3,
    ) -> None:
        self.chars = chars
        self.sub_h = sub_h
        self.sub_w = sub_w

        font = ImageFont.truetype(font_path, render_size)
        bbox = font.getbbox("M")
        cw = max(1, int(round(font.getlength("M"))))
        ch = max(1, int(round(render_size * 1.18)))

        vectors = []
        for ch_str in chars:
            img = Image.new("L", (cw, ch), 0)
            draw = ImageDraw.Draw(img)
            draw.text((0, int(-bbox[1] * 0.35)), ch_str, fill=255, font=font)
            small = img.resize((sub_w, sub_h), Image.Resampling.BOX)
            vec = np.asarray(small, dtype=np.float32).ravel() / 255.0
            vectors.append(vec)

        raw = np.stack(vectors, axis=0)
        max_val = float(np.max(raw)) or 1.0
        self.templates = np.clip(raw / max_val, 0.0, 1.0)
        self.templates[0] = 0.0
        self.template_sq = np.sum(self.templates * self.templates, axis=1)

    def match_grid(self, target_grid: np.ndarray) -> np.ndarray:
        rows, cols = target_grid.shape[:2]
        flat = target_grid.reshape(rows * cols, self.sub_h * self.sub_w)
        x_sq = np.sum(flat * flat, axis=1, keepdims=True)
        dists = x_sq + self.template_sq[None, :] - 2.0 * (flat @ self.templates.T)
        return np.argmin(dists, axis=1).reshape(rows, cols)


# ---------------------------------------------------------------------------
# Connected-Component & Segmentation Helpers
# ---------------------------------------------------------------------------

def flood_fill_from_borders(cand: np.ndarray, max_y_side: int | None = None) -> np.ndarray:
    """4-connected flood-fill of `cand` seeded along top, left, and right borders."""
    H, W = cand.shape
    side_limit = H if max_y_side is None else min(H, max_y_side)
    visited = np.zeros((H, W), dtype=bool)
    q: deque[Tuple[int, int]] = deque()

    def seed(y: int, x: int) -> None:
        if cand[y, x] and not visited[y, x]:
            visited[y, x] = True
            q.append((y, x))

    for x in range(W):
        seed(0, x)
        seed(1, x)
    for y in range(side_limit):
        seed(y, 0)
        seed(y, 1)
        seed(y, W - 1)
        seed(y, W - 2)

    while q:
        y, x = q.popleft()
        if y > 0 and cand[y - 1, x] and not visited[y - 1, x]:
            visited[y - 1, x] = True
            q.append((y - 1, x))
        if y + 1 < H and cand[y + 1, x] and not visited[y + 1, x]:
            visited[y + 1, x] = True
            q.append((y + 1, x))
        if x > 0 and cand[y, x - 1] and not visited[y, x - 1]:
            visited[y, x - 1] = True
            q.append((y, x - 1))
        if x + 1 < W and cand[y, x + 1] and not visited[y, x + 1]:
            visited[y, x + 1] = True
            q.append((y, x + 1))

    return visited


def keep_largest_component(mask: np.ndarray) -> np.ndarray:
    """Keep only the single largest 4-connected foreground component (Perfect Cell)."""
    H, W = mask.shape
    labels = np.zeros((H, W), dtype=np.int32)
    cur_label = 0
    best_label = 0
    best_size = 0

    for y0 in range(H):
        row = mask[y0]
        for x0 in range(W):
            if not row[x0] or labels[y0, x0] != 0:
                continue
            cur_label += 1
            q: deque[Tuple[int, int]] = deque([(y0, x0)])
            labels[y0, x0] = cur_label
            size = 0
            while q:
                y, x = q.popleft()
                size += 1
                if y > 0 and mask[y - 1, x] and labels[y - 1, x] == 0:
                    labels[y - 1, x] = cur_label
                    q.append((y - 1, x))
                if y + 1 < H and mask[y + 1, x] and labels[y + 1, x] == 0:
                    labels[y + 1, x] = cur_label
                    q.append((y + 1, x))
                if x > 0 and mask[y, x - 1] and labels[y, x - 1] == 0:
                    labels[y, x - 1] = cur_label
                    q.append((y, x - 1))
                if x + 1 < W and mask[y, x + 1] and labels[y, x + 1] == 0:
                    labels[y, x + 1] = cur_label
                    q.append((y, x + 1))
            if size > best_size:
                best_size = size
                best_label = cur_label

    return labels == best_label


def fill_interior_holes(mask: np.ndarray) -> np.ndarray:
    """Fill any enclosed holes inside foreground mask (protects Cell's white face/hand)."""
    H, W = mask.shape
    bg = ~mask
    visited = np.zeros((H, W), dtype=bool)
    q: deque[Tuple[int, int]] = deque()

    def seed(y: int, x: int) -> None:
        if bg[y, x] and not visited[y, x]:
            visited[y, x] = True
            q.append((y, x))

    for x in range(W):
        seed(0, x)
        seed(H - 1, x)
    for y in range(H):
        seed(y, 0)
        seed(y, W - 1)

    while q:
        y, x = q.popleft()
        if y > 0 and bg[y - 1, x] and not visited[y - 1, x]:
            visited[y - 1, x] = True
            q.append((y - 1, x))
        if y + 1 < H and bg[y + 1, x] and not visited[y + 1, x]:
            visited[y + 1, x] = True
            q.append((y + 1, x))
        if x > 0 and bg[y, x - 1] and not visited[y, x - 1]:
            visited[y, x - 1] = True
            q.append((y, x - 1))
        if x + 1 < W and bg[y, x + 1] and not visited[y, x + 1]:
            visited[y, x + 1] = True
            q.append((y, x + 1))

    return ~visited


def load_gif_frames(gif_path: Path) -> Tuple[np.ndarray, float]:
    """Load RGB frames (T, H, W, 3) float32 and average frame duration in ms."""
    im = Image.open(gif_path)
    frames = []
    durations = []
    for i in range(im.n_frames):
        im.seek(i)
        frames.append(np.asarray(im.convert("RGB"), dtype=np.float32))
        durations.append(float(im.info.get("duration", 50)))
    arr = np.stack(frames, axis=0)
    avg_ms = float(np.mean(durations)) if durations else 50.0
    return arr, avg_ms


def build_cell_foreground_mask(median_rgb: np.ndarray) -> np.ndarray:
    """
    Spotless foreground mask for Perfect Cell from the temporal median frame.
    Protects Cell's dark outlines, green crown, purple cheeks, AND neutral-white
    face/hand skin while cleanly flood-filling cyan-blue sky & outer golden aura.
    """
    H, W, _ = median_rgb.shape
    R, G, B = median_rgb[:, :, 0], median_rgb[:, :, 1], median_rgb[:, :, 2]
    luma = 0.299 * R + 0.587 * G + 0.114 * B

    ink = luma < 118.0
    ink_barrier = (
        np.asarray(
            Image.fromarray((ink.astype(np.uint8) * 255), mode="L").filter(ImageFilter.MaxFilter(5)),
            dtype=np.uint8,
        )
        > 0
    )
    cell_green = (G > B + 18.0) & (B < 148.0) & (G > 65.0)
    cell_purple = (R > G + 12.0) & (B > G + 12.0) & (luma < 180.0)
    # Neutral white skin (face, hand, neck) NEVER has strong cyan-blue sky cast
    cell_white_skin = (
        (luma > 185.0)
        & (np.abs(R - G) < 16.0)
        & ((B - R) < 22.0)
        & ((R - B) < 20.0)
    )
    protected = ink_barrier | cell_green | cell_purple | cell_white_skin

    is_blue_sky = (B > 150.0) & (G > 140.0) & ((B - R) >= 16.0) & ((G - R) >= 12.0)
    xx = np.broadcast_to(np.arange(W)[None, :], (H, W))
    yy = np.broadcast_to(np.arange(H)[:, None], (H, W))
    in_outer_sky = (
        (xx < int(W * 0.30))
        | (xx > int(W * 0.85))
        | ((xx > int(W * 0.78)) & (yy < int(H * 0.45)))
    )
    is_outer_aura = in_outer_sky & (R > 165.0) & (G > 165.0) & ((np.minimum(R, G) - B) > 15.0)

    sky_cand = (is_blue_sky | is_outer_aura) & (~protected)
    sky_mask = flood_fill_from_borders(sky_cand, max_y_side=int(H * 0.78))
    fg = keep_largest_component(~sky_mask)
    fg = fill_interior_holes(fg)
    return fg


def extract_lightning_and_aura(
    frame_rgb: np.ndarray,
    median_rgb: np.ndarray,
    cell_mask: np.ndarray,
) -> Tuple[np.ndarray, np.ndarray]:
    """
    Returns [0, 1] intensity maps at full frame resolution:
      - lightning_map: crackling blue-white electric arcs
      - aura_map: pulsing golden Super Saiyan energy columns
    """
    R, G, B = frame_rgb[:, :, 0], frame_rgb[:, :, 1], frame_rgb[:, :, 2]
    mR, mG, mB = median_rgb[:, :, 0], median_rgb[:, :, 1], median_rgb[:, :, 2]

    luma = 0.299 * R + 0.587 * G + 0.114 * B
    med_luma = 0.299 * mR + 0.587 * mG + 0.114 * mB
    delta = luma - med_luma

    cool_white = (B >= R - 10.0) & (B >= 200.0) & (luma >= 214.0)
    # On Cell's body: require strong transient flash over median so static white skin never triggers
    lightning_on_cell = cell_mask & cool_white & (delta > 62.0)
    # In sky/aura region: crisp electric arcs
    lightning_in_sky = (~cell_mask) & cool_white & (
        (delta > 30.0) | ((luma > 238.0) & (B >= G - 3.0) & (B >= R + 3.0))
    )

    lightning_raw = np.zeros_like(luma, dtype=np.float32)
    lightning_raw[lightning_on_cell] = np.clip((delta[lightning_on_cell] - 50.0) / 145.0, 0.35, 1.0)
    lightning_raw[lightning_in_sky] = np.clip(
        np.maximum((delta[lightning_in_sky] - 22.0) / 90.0, (luma[lightning_in_sky] - 224.0) / 32.0),
        0.35,
        1.0,
    )

    yellow_excess = np.minimum(R, G) - B
    aura_sky = (~cell_mask) & (R > 162.0) & (G > 162.0) & (yellow_excess > 26.0)
    aura_burst_on_cell = (
        cell_mask
        & (delta > 38.0)
        & (yellow_excess > 50.0)
        & (R > 185.0)
        & (G > 180.0)
    )
    aura_raw = np.zeros_like(luma, dtype=np.float32)
    aura_raw[aura_sky] = np.clip((yellow_excess[aura_sky] - 22.0) / 95.0, 0.0, 1.0)
    aura_raw[aura_burst_on_cell] = np.clip((delta[aura_burst_on_cell] - 32.0) / 100.0, 0.0, 0.85)
    aura_raw[lightning_raw > 0.3] = 0.0

    return lightning_raw, aura_raw


def enhance_cell_luminance(
    median_rgb: np.ndarray,
    cell_mask: np.ndarray,
    render_style: str = "ink",
    is_light: bool = False,
) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    """
    Build anime-grade tonal + ink-carved density target [0, 1] for 2D shape matching.

    render_style:
      - "ink": Negative-space manga-ink engraving (white face/hand stays clean/subtle while
               dark anime contours, eyes, smirk, fingers, crown spots & helmet pop crisply!
               Works identically on both dark & light themes with razor-sharp anime legibility.)
      - "shaded": Cel-shaded positive luminance on dark background with strong carved dark lines.
    """
    R, G, B = median_rgb[:, :, 0], median_rgb[:, :, 1], median_rgb[:, :, 2]
    luma = (0.299 * R + 0.587 * G + 0.114 * B) / 255.0

    luma_u8 = np.clip(luma * 255.0, 0, 255).astype(np.uint8)
    luma_img = Image.fromarray(luma_u8, mode="L")

    # Difference-of-Gaussians anime dark-stroke detector
    blur_img = luma_img.filter(ImageFilter.GaussianBlur(radius=3.0))
    blur = np.asarray(blur_img, dtype=np.float32) / 255.0
    dark_stroke = np.clip((blur - luma - 0.035) * 4.2, 0.0, 1.0)
    ds_img = Image.fromarray(np.clip(dark_stroke * 255.0, 0, 255).astype(np.uint8), mode="L")
    dark_stroke_bold = np.asarray(ds_img.filter(ImageFilter.MaxFilter(3)), dtype=np.float32) / 255.0

    sharp = (
        np.asarray(
            luma_img.filter(ImageFilter.UnsharpMask(radius=1.4, percent=140, threshold=3)),
            dtype=np.float32,
        )
        / 255.0
    )

    if render_style == "ink" or is_light:
        # Manga-ink contour & tonal engraving:
        # Dark shadows & anime ink lines -> crisp dense glyphs; bright white skin -> clean open space
        # framed by sharp eyes, nose, smirk, and finger contours!
        inv = 1.0 - sharp
        mapped = np.power(np.clip(inv, 0.0, 1.0), 1.05) * 0.78
        mapped = np.clip(mapped + dark_stroke_bold * 0.85, 0.0, 0.96)
        tone = np.clip(inv * 0.85 + dark_stroke_bold * 0.65, 0.0, 1.0)
    else:
        # Cel-shaded positive luminance on dark background with aggressive ink carving
        pure_ink = (luma < 0.24) & (dark_stroke_bold > 0.16)
        mapped = np.where(
            sharp < 0.18,
            sharp * 0.35,
            0.14 + 0.68 * np.power(np.clip((sharp - 0.16) / 0.84, 0.0, 1.0), 1.15),
        )
        mapped = mapped * (1.0 - 0.92 * dark_stroke_bold)
        mapped = np.where(pure_ink, 0.0, mapped)
        tone = np.clip(sharp, 0.0, 1.0)

    mapped = np.where(cell_mask, mapped, 0.0)
    tone = np.where(cell_mask, tone, 0.0)

    # Semantic color-zone map (0=neutral, 1=green crown/arm, 2=purple cheek, 3=yellow chin)
    zones = np.zeros(median_rgb.shape[:2], dtype=np.uint8)
    is_green = cell_mask & (G > B + 20.0) & (G > R + 2.0) & (G > 62.0) & (B < 148.0)
    is_purple = cell_mask & (R > G + 14.0) & (B > G + 12.0) & (luma < 0.65)
    is_chin = cell_mask & (R > 188.0) & (G > 168.0) & (B < 152.0) & (R >= G - 2.0)
    zones[is_green] = 1
    zones[is_purple] = 2
    zones[is_chin] = 3

    return np.clip(mapped, 0.0, 1.0), tone, zones


def detect_cell_spots(median_rgb: np.ndarray, cell_mask: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
    """
    Detect low-impact regions on Perfect Cell suitable for subtle, crisp visible digits:
      1. spot_mask: Cell's iconic dark-green leopard spots on his crown & green forearm.
      2. armor_mask: Broad dark chest/shoulder armor flats (strictly avoiding face & hand).
    """
    H, W, _ = median_rgb.shape
    R, G, B = median_rgb[:, :, 0], median_rgb[:, :, 1], median_rgb[:, :, 2]
    luma = (0.299 * R + 0.587 * G + 0.114 * B) / 255.0

    # Local neighborhood brightness (radius=7) catches interior dark leopard spots cleanly
    luma_img = Image.fromarray(np.clip(luma * 255.0, 0, 255).astype(np.uint8), mode="L")
    local_bg = np.asarray(luma_img.filter(ImageFilter.GaussianBlur(radius=7.0)), dtype=np.float32) / 255.0

    # Green armor region (dilated slightly to encompass the dark spots sitting inside it)
    green_skin = cell_mask & (G > B + 18.0) & (G > R + 2.0) & (G > 75.0) & (B < 148.0)
    green_hood = (
        np.asarray(
            Image.fromarray((green_skin.astype(np.uint8) * 255), mode="L").filter(ImageFilter.MaxFilter(15)),
            dtype=np.uint8,
        )
        > 0
    )

    # Dark leopard spots: inside green armor neighborhood, darker than surrounding green skin,
    # and greenish-dark (not black outline on white face)
    spot_mask = (
        cell_mask
        & green_hood
        & (luma < 0.42)
        & (luma > 0.10)
        & ((local_bg - luma) > 0.10)
        & (G >= B + 4.0)
    )

    # Broad dark chest/shoulder armor (lower 32% of frame, neutral dark gray, not green arm)
    yy = np.broadcast_to(np.arange(H)[:, None], (H, W))
    armor_mask = (
        cell_mask
        & (yy > int(H * 0.68))
        & (~green_hood)
        & (luma > 0.14)
        & (luma < 0.46)
        & (np.abs(R - G) < 16.0)
    )

    return spot_mask, armor_mask


# ---------------------------------------------------------------------------
# Grid Resampling & Composition
# ---------------------------------------------------------------------------

def resample_to_subcells(arr: np.ndarray, rows: int, cols: int, sub_h: int, sub_w: int) -> np.ndarray:
    img = Image.fromarray(np.clip(arr * 255.0, 0, 255).astype(np.uint8), mode="L")
    resized = img.resize((cols * sub_w, rows * sub_h), Image.Resampling.LANCZOS)
    data = np.asarray(resized, dtype=np.float32) / 255.0
    return data.reshape(rows, sub_h, cols, sub_w).transpose(0, 2, 1, 3)


def resample_mean(arr: np.ndarray, rows: int, cols: int) -> np.ndarray:
    img = Image.fromarray(np.clip(arr * 255.0, 0, 255).astype(np.uint8), mode="L")
    resized = img.resize((cols, rows), Image.Resampling.BOX)
    return np.asarray(resized, dtype=np.float32) / 255.0


def resample_max(arr: np.ndarray, rows: int, cols: int) -> np.ndarray:
    H, W = arr.shape
    ys = np.linspace(0, H, rows + 1).astype(int)
    xs = np.linspace(0, W, cols + 1).astype(int)
    out = np.zeros((rows, cols), dtype=np.float32)
    for r in range(rows):
        y0, y1 = ys[r], max(ys[r] + 1, ys[r + 1])
        for c in range(cols):
            x0, x1 = xs[c], max(xs[c] + 1, xs[c + 1])
            out[r, c] = float(arr[y0:y1, x0:x1].max())
    return out


def build_edge_vignette(rows: int, cols: int) -> np.ndarray:
    y = np.linspace(0.0, 1.0, rows)[:, None]
    x = np.linspace(0.0, 1.0, cols)[None, :]
    fade_left = np.clip(x / 0.05, 0.0, 1.0)
    fade_right = np.clip((1.0 - x) / 0.10, 0.0, 1.0)
    fade_top = np.clip(y / 0.03, 0.0, 1.0)
    fade_bot = np.clip((1.0 - y) / 0.05, 0.0, 1.0)
    return fade_left * fade_right * fade_top * fade_bot


def draw_wordmark(
    draw: ImageDraw.ImageDraw,
    word: str,
    x0: int,
    y0: int,
    cell_px: int,
    gap_px: int,
    color: Tuple[int, int, int],
) -> Tuple[int, int]:
    cx = x0
    height = 5 * cell_px
    for ch in word:
        pattern = BLOCK_GLYPHS[ch]
        w_cols = len(pattern[0])
        for r_idx, row_str in enumerate(pattern):
            for c_idx, bit in enumerate(row_str):
                if bit == "1":
                    rx0 = cx + c_idx * cell_px
                    ry0 = y0 + r_idx * cell_px
                    draw.rectangle(
                        [rx0, ry0, rx0 + cell_px - 1, ry0 + cell_px - 1],
                        fill=color,
                    )
        cx += w_cols * cell_px + gap_px
    total_w = cx - x0 - gap_px
    return total_w, height


def draw_right_panel(
    draw: ImageDraw.ImageDraw,
    theme: dict,
    code_font: ImageFont.FreeTypeFont,
    cursor_on: bool,
) -> None:
    cell_px = 10
    gap_px = 14
    wm_w = 7 * (5 * cell_px) + 6 * gap_px  # 434 px
    wm_h = 5 * cell_px                     # 50 px

    line_h = 26
    stack_h = wm_h + 28 + line_h
    y_top = (CANVAS_H - stack_h) // 2 - 4
    x_start = TEXT_X + max(0, (CANVAS_W - TEXT_X - 36 - wm_w) // 2)

    draw_wordmark(draw, "HENSMTH", x_start, y_top, cell_px, gap_px, theme["wordmark"])

    y_code = y_top + wm_h + 28
    tokens = [
        ("tokenize", theme["fn"]),
        ("(", theme["punct"]),
        ('"hensmth"', theme["str"]),
        (")", theme["punct"]),
    ]
    cx = float(x_start)
    for text, color in tokens:
        draw.text((cx, y_code), text, fill=color, font=code_font)
        cx += code_font.getlength(text)

    if cursor_on:
        cur_x = int(round(cx + 4))
        cur_y = y_code + 5
        draw.rectangle([cur_x, cur_y, cur_x + 9, cur_y + 20], fill=theme["cursor"])


def blend_rgb(
    bg: Tuple[int, int, int],
    fg: Tuple[int, int, int],
    alpha: float,
) -> Tuple[int, int, int]:
    a = max(0.0, min(1.0, alpha))
    return (
        int(round(bg[0] + (fg[0] - bg[0]) * a)),
        int(round(bg[1] + (fg[1] - bg[1]) * a)),
        int(round(bg[2] + (fg[2] - bg[2]) * a)),
    )


def pick_ramp_color(ramp: List[Tuple[int, int, int]], val: float) -> Tuple[int, int, int]:
    idx = int(round(max(0.0, min(1.0, val)) * (len(ramp) - 1)))
    return ramp[idx]


# ---------------------------------------------------------------------------
# Main Rendering Engine
# ---------------------------------------------------------------------------

def render_theme_gif(
    frames_rgb: np.ndarray,
    median_rgb: np.ndarray,
    cell_mask: np.ndarray,
    avg_ms: float,
    theme_name: str,
    palette_mode: str,
    render_style: str,
    cols: int,
    fps_step: int,
    out_gif: Path | None,
    preview_dir: Path | None = None,
    preview_prefix: str | None = None,
    only_preview_frames: List[int] | None = None,
) -> Dict[str, object]:
    theme = THEMES[theme_name]
    bg = theme["bg"]

    mono_path = find_mono_font(bold=False)
    bold_path = find_mono_font(bold=True)

    # Trim outer margins cleanly (also trims bottom-right corner watermark)
    H0, W0 = median_rgb.shape[:2]
    crop_med = median_rgb[0 : H0 - 12, 4 : W0 - 14]
    crop_mask = cell_mask[0 : H0 - 12, 4 : W0 - 14]
    crop_frames = frames_rgb[:, 0 : H0 - 12, 4 : W0 - 14]

    font_size = 10
    ascii_font = ImageFont.truetype(mono_path, font_size)
    char_w = ASCII_W / cols
    src_h, src_w = crop_med.shape[:2]
    char_h = char_w * 1.38
    rows = int(round((ASCII_W * (src_h / src_w)) / char_h))
    if rows * char_h > ASCII_H:
        scale = ASCII_H / (rows * char_h)
        char_w *= scale
        char_h *= scale
        font_size = max(8, int(round(font_size * scale)))
        ascii_font = ImageFont.truetype(mono_path, font_size)

    digit_font = ImageFont.truetype(bold_path, font_size)

    grid_w = int(round(cols * char_w))
    grid_h = int(round(rows * char_h))
    off_x = ASCII_X + (ASCII_W - grid_w) // 2
    off_y = ASCII_Y + (ASCII_H - grid_h) // 2

    code_font = ImageFont.truetype(mono_path, 22)

    matcher = ShapeMatcher(SHAPE_CHARS, mono_path, render_size=24, sub_h=5, sub_w=3)
    cell_density_hr, cell_tone_hr, cell_zones = enhance_cell_luminance(
        crop_med, crop_mask, render_style=render_style, is_light=theme["is_light"]
    )
    sub_grid = resample_to_subcells(cell_density_hr, rows, cols, 5, 3)
    cell_char_idx = matcher.match_grid(sub_grid)
    cell_tone = resample_mean(cell_tone_hr, rows, cols)
    cell_cov = resample_mean(crop_mask.astype(np.float32), rows, cols)
    zone_green = resample_mean((cell_zones == 1).astype(np.float32), rows, cols)
    zone_purple = resample_mean((cell_zones == 2).astype(np.float32), rows, cols)
    zone_chin = resample_mean((cell_zones == 3).astype(np.float32), rows, cols)
    spot_hr, armor_hr = detect_cell_spots(crop_med, crop_mask)
    spot_cov = resample_mean(spot_hr.astype(np.float32), rows, cols)
    armor_cov = resample_mean(armor_hr.astype(np.float32), rows, cols)
    vignette = build_edge_vignette(rows, cols)

    # Pre-render static rock-solid Perfect Cell base canvas ONCE
    base_canvas = Image.new("RGB", (CANVAS_W, CANVAS_H), bg)
    base_draw = ImageDraw.Draw(base_canvas)

    for r in range(rows):
        py = off_y + r * char_h
        for c in range(cols):
            if cell_cov[r, c] < 0.30:
                continue
            vig = float(vignette[r, c])
            if vig < 0.08:
                continue
            px = off_x + c * char_w

            # Low-impact visible digits woven cleanly inside Cell's dark leopard spots
            # (deterministic spatial pattern so digits stay legible and spaced, never clumped)
            if spot_cov[r, c] > 0.38 and ((r * 3 + c * 5) % 3 == 0):
                d_ch = SPOT_DIGITS[(r * 7 + c * 13) % len(SPOT_DIGITS)]
                spot_fg = (
                    theme["cell_spot_digit"]
                    if palette_mode == "anime"
                    else theme["cell_armor_digit"]
                )
                base_draw.text((px, py), d_ch, fill=blend_rgb(bg, spot_fg, vig), font=digit_font)
                continue

            # Sparse subtle digits scattered on Cell's broad lower dark chest armor
            if armor_cov[r, c] > 0.55 and ((r * 11 + c * 7) % 13 == 0):
                d_ch = SPOT_DIGITS[(r * 5 + c * 17) % len(SPOT_DIGITS)]
                base_draw.text(
                    (px, py),
                    d_ch,
                    fill=blend_rgb(bg, theme["cell_armor_digit"], vig),
                    font=digit_font,
                )
                continue

            ch = SHAPE_CHARS[cell_char_idx[r, c]]
            if ch == " ":
                continue

            val = float(cell_tone[r, c])
            if palette_mode == "anime" and zone_green[r, c] > 0.40:
                fg = pick_ramp_color(theme["cell_green"], val)
            elif palette_mode == "anime" and zone_purple[r, c] > 0.40:
                fg = pick_ramp_color(theme["cell_purple"], val)
            elif palette_mode == "anime" and zone_chin[r, c] > 0.45:
                fg = pick_ramp_color(theme["cell_chin"], val)
            else:
                fg = pick_ramp_color(theme["cell_mono"], val)

            color = blend_rgb(bg, fg, vig)
            base_draw.text((px, py), ch, fill=color, font=ascii_font)

    bolt_matcher = ShapeMatcher(" " + LIGHTNING_CHARS, bold_path, render_size=24, sub_h=5, sub_w=3)
    bolt_font = ImageFont.truetype(bold_path, font_size)

    selected_indices = list(range(0, len(crop_frames), fps_step))
    out_fps = 1000.0 / (avg_ms * fps_step)
    prefix = preview_prefix or f"preview_{theme_name}"

    with tempfile.TemporaryDirectory() as tmpdir:
        tmp = Path(tmpdir)
        for frame_num, src_idx in enumerate(selected_indices):
            if only_preview_frames is not None and frame_num not in only_preview_frames:
                continue

            frame_rgb = crop_frames[src_idx]
            lightning_raw, aura_raw = extract_lightning_and_aura(frame_rgb, crop_med, crop_mask)

            canvas = base_canvas.copy()
            draw = ImageDraw.Draw(canvas)

            aura_grid = resample_mean(aura_raw, rows, cols)
            bolt_max = resample_max(lightning_raw, rows, cols)
            bolt_sub = resample_to_subcells(lightning_raw, rows, cols, 5, 3)
            bolt_idx = bolt_matcher.match_grid(bolt_sub)

            for r in range(rows):
                py = off_y + r * char_h
                for c in range(cols):
                    vig = float(vignette[r, c])
                    if vig < 0.08:
                        continue
                    px = off_x + c * char_w

                    # 1) Crackling lightning bolts on top (with occasional crisp spark digits)
                    b_val = float(bolt_max[r, c])
                    if b_val > 0.30:
                        draw.rectangle(
                            [int(px), int(py), int(px + char_w + 1), int(py + char_h + 1)],
                            fill=bg,
                        )
                        if b_val > 0.62 and ((r * 7 + c * 11 + frame_num * 3) % 5 == 0):
                            b_ch = SPARK_DIGITS[(r * 3 + c * 5 + frame_num) % len(SPARK_DIGITS)]
                        else:
                            b_ch_i = int(bolt_idx[r, c])
                            if b_ch_i == 0:
                                b_ch = LIGHTNING_CHARS[
                                    min(len(LIGHTNING_CHARS) - 1, int(b_val * len(LIGHTNING_CHARS)))
                                ]
                            else:
                                b_ch = (" " + LIGHTNING_CHARS)[b_ch_i]

                        if palette_mode == "mono":
                            bolt_col = pick_ramp_color(theme["cell_mono"], min(1.0, 0.75 + 0.25 * b_val))
                        else:
                            bolt_col = pick_ramp_color(theme["lightning"], b_val)
                        draw.text((px, py), b_ch, fill=blend_rgb(bg, bolt_col, vig), font=bolt_font)
                        continue

                    # 2) Pulsing golden Saiyan aura columns (rising visible numbers + energy streaks)
                    a_val = float(aura_grid[r, c])
                    if a_val > 0.16:
                        if cell_cov[r, c] >= 0.45 and a_val < 0.48:
                            continue
                        if cell_cov[r, c] >= 0.45:
                            draw.rectangle(
                                [int(px), int(py), int(px + char_w + 1), int(py + char_h + 1)],
                                fill=bg,
                            )
                        # Seamless upward-drifting numeric flow (period divides 30 frames cleanly: 10)
                        rise_r = r + (frame_num // 3)
                        h = ((rise_r * 73856093) ^ (c * 19349663) ^ ((rise_r + 13) * (c + 7) * 83492791)) & 0xFFFFFFFF
                        use_digit = a_val > 0.28 and ((h % 11) < 5)
                        if use_digit:
                            a_ch = AURA_DIGITS[(h >> 5) % len(AURA_DIGITS)]
                            a_font = digit_font
                            a_tone = min(1.0, a_val * 1.15)
                        else:
                            a_idx = min(len(AURA_SYMBOLS) - 1, max(1, int(a_val * len(AURA_SYMBOLS))))
                            a_ch = AURA_SYMBOLS[a_idx]
                            a_font = ascii_font
                            a_tone = a_val

                        if palette_mode == "mono":
                            a_col = pick_ramp_color(theme["cell_mono"], a_tone * 0.85)
                        else:
                            a_col = pick_ramp_color(theme["aura"], a_tone)
                        draw.text((px, py), a_ch, fill=blend_rgb(bg, a_col, vig * 0.96), font=a_font)

            cursor_on = frame_num < (len(selected_indices) // 2)
            draw_right_panel(draw, theme, code_font, cursor_on)

            if out_gif is not None:
                canvas.save(tmp / f"frame_{frame_num:03d}.png")

            if preview_dir is not None and (
                only_preview_frames is not None
                or frame_num
                in {
                    0,
                    len(selected_indices) // 4,
                    len(selected_indices) // 2,
                    (3 * len(selected_indices)) // 4,
                }
            ):
                preview_dir.mkdir(parents=True, exist_ok=True)
                canvas.save(preview_dir / f"{prefix}_f{frame_num:02d}.png")

        size_bytes = 0
        if out_gif is not None:
            out_gif.parent.mkdir(parents=True, exist_ok=True)
            palette_png = tmp / "palette.png"
            ffmpeg = shutil.which("ffmpeg")
            if not ffmpeg:
                raise RuntimeError("ffmpeg not found in PATH.")

            subprocess.run(
                [
                    ffmpeg,
                    "-y",
                    "-framerate",
                    f"{out_fps:.4f}",
                    "-i",
                    str(tmp / "frame_%03d.png"),
                    "-vf",
                    "palettegen=max_colors=48:stats_mode=diff:reserve_transparent=0",
                    str(palette_png),
                ],
                check=True,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            subprocess.run(
                [
                    ffmpeg,
                    "-y",
                    "-framerate",
                    f"{out_fps:.4f}",
                    "-i",
                    str(tmp / "frame_%03d.png"),
                    "-i",
                    str(palette_png),
                    "-lavfi",
                    "paletteuse=dither=none:diff_mode=rectangle",
                    "-loop",
                    "0",
                    str(out_gif),
                ],
                check=True,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            size_bytes = out_gif.stat().st_size

    return {
        "path": str(out_gif) if out_gif else "(preview only)",
        "theme": theme_name,
        "frames": len(selected_indices),
        "fps": round(out_fps, 2),
        "grid": f"{cols}x{rows}",
        "size_kb": round(size_bytes / 1024.0, 1),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate animated ASCII profile GIFs for hensmth.")
    parser.add_argument("--source", required=True, help="Path to source GIF file.")
    parser.add_argument("--outdir", default="assets", help="Output directory for generated GIFs.")
    parser.add_argument("--theme", choices=["both", "dark", "light"], default="both")
    parser.add_argument(
        "--palette",
        choices=["accent", "anime", "mono"],
        default="anime",
        help="anime = subtle Cell emerald/violet + cyan lightning + gold aura; accent = monochrome Cell + cyan/gold; mono = pure monochrome.",
    )
    parser.add_argument(
        "--style",
        choices=["auto", "ink", "shaded"],
        default="auto",
        help="auto = shaded for dark mode & manga-ink for light mode; or force ink/shaded.",
    )
    parser.add_argument("--cols", type=int, default=110, help="ASCII grid columns for Cell (default: 110).")
    parser.add_argument("--fps-step", type=int, default=1, help="Frame stride (1 = full 20 FPS, 2 = 10 FPS).")
    parser.add_argument("--preview-dir", default=None, help="Optional directory to save sample PNG frames.")
    args = parser.parse_args()

    src_path = Path(args.source)
    outdir = Path(args.outdir)
    preview_dir = Path(args.preview_dir) if args.preview_dir else None

    frames_rgb, avg_ms = load_gif_frames(src_path)
    median_rgb = np.median(frames_rgb, axis=0)
    cell_mask = build_cell_foreground_mask(median_rgb)

    themes = ["dark", "light"] if args.theme == "both" else [args.theme]
    for t in themes:
        out_gif = outdir / f"hensmth-{t}.gif"
        resolved_style = ("shaded" if t == "dark" else "ink") if args.style == "auto" else args.style
        stats = render_theme_gif(
            frames_rgb=frames_rgb,
            median_rgb=median_rgb,
            cell_mask=cell_mask,
            avg_ms=avg_ms,
            theme_name=t,
            palette_mode=args.palette,
            render_style=resolved_style,
            cols=args.cols,
            fps_step=args.fps_step,
            out_gif=out_gif,
            preview_dir=preview_dir,
        )
        print(
            f"[{stats['theme']:5s}] {stats['path']} | {stats['grid']} grid | "
            f"{stats['frames']} frames @ {stats['fps']} FPS | {stats['size_kb']} KB"
        )


if __name__ == "__main__":
    main()
