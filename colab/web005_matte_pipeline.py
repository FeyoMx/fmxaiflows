"""
FMX AI Flows — WEB-005-MATTE (Temporal Rotoscoping via Meta SAM 2.1, Apache 2.0)

Removes ALL workshop/Christmas tree backgrounds while preserving the approved
sequence, characters, FMX chest logo, timing (~9.63s @ 24fps) and transformation:
  - shot1a:      3.50-4.20 s (Maxi Toy wave)
  - shot1b_act2: 9.52-13.52 s (continuous single shot: Maxi -> energy core -> Max Mazinger)
  - shot3:       18.60-21.35 s (crop_bottom=0.708, Max Mazinger hero close, 0 subtitles)

VFX finish:
  - Per-shot temporal SAM 2.1 video predictor (`sam2.1_hiera_large.pt`, Apache 2.0)
  - Checkpoints (`alphas.npz`) per shot so re-runs skip already-tracked masks
  - Internal hole filling + temporal alpha smoothing [0.18, 0.64, 0.18] + soft 1.2px feather
  - Warm-edge de-spill on semi-transparent borders (removes amber/brown workshop halos)
  - Additive extraction of REAL cyan energy arcs/sparks around the robot during Act 2
  - Continuous obsidian/indigo FMX studio background (#040714 -> #0D0720), contact shadow,
    subtle parallax lines & clean cyan/violet particles outside face/logo safe zone
  - Silent scrub-friendly MP4 H.264 + WebM VP9 (GOP=6, -bf 0, +faststart, -an)
  - Posters + RGB 6-moment review + pure Alpha B/W audit sheet + manifest JSON
"""

from __future__ import annotations

import argparse
import gc
import hashlib
import json
import math
import shutil
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont


# Normalized anchor coordinates verified against scratch/web005_matte_anchors.jpg
SHOT_ANCHORS: dict[str, list[dict[str, Any]]] = {
    "shot1a": [
        {
            "frac": 0.0,
            "pos": [(0.52, 0.18), (0.50, 0.34), (0.17, 0.32), (0.85, 0.35), (0.12, 0.44), (0.22, 0.56), (0.52, 0.58), (0.81, 0.70), (0.36, 0.80), (0.66, 0.80), (0.32, 0.91), (0.68, 0.91)],
            "neg": [(0.05, 0.05), (0.95, 0.05), (0.50, 0.05), (0.05, 0.70), (0.06, 0.92), (0.94, 0.52), (0.94, 0.85), (0.50, 0.84)],
        },
    ],
    "shot1b_act2": [
        {
            "frac": 0.0,
            "pos": [(0.54, 0.22), (0.53, 0.34), (0.24, 0.33), (0.82, 0.35), (0.16, 0.44), (0.52, 0.56), (0.76, 0.64), (0.36, 0.82), (0.66, 0.83)],
            "neg": [(0.05, 0.06), (0.95, 0.06), (0.50, 0.08), (0.06, 0.62), (0.92, 0.55), (0.08, 0.93), (0.92, 0.93), (0.51, 0.77), (0.50, 0.95)],
        },
        {
            "frac": 0.33,
            "pos": [(0.51, 0.18), (0.51, 0.32), (0.20, 0.32), (0.82, 0.32), (0.20, 0.58), (0.52, 0.55), (0.82, 0.58), (0.36, 0.80), (0.66, 0.80), (0.34, 0.88), (0.68, 0.88)],
            "neg": [(0.05, 0.06), (0.95, 0.06), (0.05, 0.50), (0.95, 0.50), (0.08, 0.94), (0.92, 0.94), (0.51, 0.84), (0.50, 0.96)],
        },
        {
            "frac": 0.64,
            "pos": [(0.51, 0.12), (0.51, 0.26), (0.17, 0.24), (0.84, 0.25), (0.17, 0.38), (0.52, 0.42), (0.85, 0.38), (0.11, 0.58), (0.90, 0.58), (0.50, 0.55), (0.34, 0.72), (0.68, 0.72), (0.34, 0.92), (0.70, 0.92)],
            "neg": [(0.05, 0.05), (0.95, 0.05), (0.04, 0.32), (0.96, 0.32), (0.22, 0.65), (0.80, 0.65), (0.51, 0.80), (0.05, 0.92), (0.95, 0.92)],
        },
        {
            "frac": 1.0,
            "pos": [(0.50, 0.16), (0.20, 0.30), (0.52, 0.34), (0.80, 0.30), (0.12, 0.52), (0.50, 0.50), (0.89, 0.52), (0.33, 0.68), (0.67, 0.68), (0.31, 0.90), (0.70, 0.90)],
            "neg": [(0.05, 0.05), (0.95, 0.05), (0.24, 0.15), (0.76, 0.15), (0.22, 0.55), (0.78, 0.55), (0.50, 0.76), (0.06, 0.90), (0.94, 0.90)],
        },
    ],
    "shot3": [
        {
            "frac": 0.0,
            "pos": [(0.52, 0.14), (0.24, 0.30), (0.54, 0.38), (0.78, 0.34), (0.22, 0.62), (0.52, 0.64), (0.84, 0.62), (0.38, 0.88), (0.68, 0.88)],
            "neg": [(0.05, 0.06), (0.95, 0.06), (0.24, 0.12), (0.82, 0.14), (0.05, 0.45), (0.95, 0.45), (0.06, 0.88), (0.95, 0.88), (0.53, 0.96)],
        },
        {
            "frac": 1.0,
            "pos": [(0.54, 0.28), (0.22, 0.52), (0.58, 0.60), (0.88, 0.55), (0.15, 0.82), (0.56, 0.90), (0.90, 0.88)],
            "neg": [(0.05, 0.06), (0.95, 0.06), (0.50, 0.06), (0.18, 0.24), (0.88, 0.24), (0.05, 0.42), (0.96, 0.38)],
        },
    ],
}


def configure_stdio() -> None:
    for s in (sys.stdout, sys.stderr):
        try:
            s.reconfigure(line_buffering=True)
        except Exception:
            pass


def ensure_sam2_path() -> None:
    """Ensure editable /content/sam2 repo is importable before importing sam2."""
    sam2_root = "/content/sam2"
    if sam2_root not in sys.path:
        sys.path.insert(0, sam2_root)


def log(msg: str) -> None:
    print(f"[{time.strftime('%H:%M:%S')}] {msg}", flush=True)


def parse_size(val: str) -> tuple[int, int]:
    w_s, h_s = val.lower().split("x")
    w, h = int(w_s), int(h_s)
    return w - (w % 2), h - (h % 2)


def parse_trim(val: str) -> tuple[float, float]:
    a_s, b_s = val.split(":")
    a, b = float(a_s), float(b_s)
    if b <= a:
        raise ValueError(f"Invalid trim range: {val}")
    return a, b


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest().upper()


def probe_video(path: Path) -> dict[str, Any]:
    ffprobe = shutil.which("ffprobe")
    if ffprobe:
        out = subprocess.check_output(
            [
                ffprobe, "-v", "error",
                "-show_entries", "format=duration,size:stream=codec_type,codec_name,width,height,r_frame_rate,avg_frame_rate,nb_frames",
                "-of", "json", str(path),
            ],
            text=True,
        )
        d = json.loads(out)
        streams = d.get("streams", [])
        vs = next((s for s in streams if s.get("codec_type") == "video"), {})
        return {
            "path": str(path),
            "bytes": path.stat().st_size,
            "duration": round(float(d.get("format", {}).get("duration", 0.0) or 0.0), 3),
            "width": int(vs.get("width", 0)),
            "height": int(vs.get("height", 0)),
            "codec": vs.get("codec_name", ""),
            "r_frame_rate": vs.get("r_frame_rate", ""),
            "nb_frames": int(vs.get("nb_frames", 0) or 0),
            "has_audio": any(s.get("codec_type") == "audio" for s in streams),
        }
    return {"path": str(path), "bytes": path.stat().st_size, "has_audio": False}


def read_resampled_segment(path: Path, t_start: float, t_end: float, n_frames: int, crop_bottom: float = 1.0) -> list[np.ndarray]:
    cap = cv2.VideoCapture(str(path))
    if not cap.isOpened():
        raise RuntimeError(f"Cannot open video: {path}")
    fps = float(cap.get(cv2.CAP_PROP_FPS) or 29.756)
    total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
    f0 = max(0, int(round(t_start * fps)))
    f1 = min(max(total - 1, f0), int(round(t_end * fps)))
    raw: list[np.ndarray] = []
    cap.set(cv2.CAP_PROP_POS_FRAMES, f0)
    for _ in range(f0, f1 + 1):
        ok, fr = cap.read()
        if not ok:
            break
        if crop_bottom < 0.999:
            fr = fr[: max(2, int(round(fr.shape[0] * crop_bottom))), :]
        raw.append(fr)
    cap.release()
    if not raw:
        raise RuntimeError(f"Decoded 0 frames from {path} [{t_start}..{t_end}]")
    idxs = np.linspace(0, len(raw) - 1, n_frames)
    return [raw[int(round(i))] for i in idxs]


# ---------------- Pure VFX & Mask Post-Processing Helpers ----------------

def fill_internal_holes(alpha_01: np.ndarray, thr: float = 0.45) -> np.ndarray:
    """Fill dark internal holes (black visor / dark joints) so robot stays 100% solid."""
    binary = (alpha_01 >= thr).astype(np.uint8) * 255
    h, w = binary.shape
    flood = binary.copy()
    mask = np.zeros((h + 2, w + 2), np.uint8)
    # Flood exterior from all 4 borders
    for x in range(0, w, 4):
        if flood[0, x] == 0:
            cv2.floodFill(flood, mask, (x, 0), 255)
        if flood[h - 1, x] == 0:
            cv2.floodFill(flood, mask, (x, h - 1), 255)
    for y in range(0, h, 4):
        if flood[y, 0] == 0:
            cv2.floodFill(flood, mask, (0, y), 255)
        if flood[y, w - 1] == 0:
            cv2.floodFill(flood, mask, (w - 1, y), 255)
    holes = cv2.bitwise_not(flood)
    filled = cv2.bitwise_or(binary, holes)
    # Keep soft alpha near original edges, force 1.0 strictly inside filled holes
    out = alpha_01.copy()
    out[holes > 0] = np.maximum(out[holes > 0], 1.0)
    # Remove tiny stray islands (< 0.15% of frame area)
    num, labels, stats, _ = cv2.connectedComponentsWithStats((filled > 127).astype(np.uint8), connectivity=8)
    min_area = int(h * w * 0.0015)
    keep = np.zeros((h, w), dtype=bool)
    for lbl in range(1, num):
        if int(stats[lbl, cv2.CC_STAT_AREA]) >= min_area:
            keep[labels == lbl] = True
    out = np.where(keep, out, 0.0)
    return out.astype(np.float32)


def temporal_smooth_alphas(alphas_u8: list[np.ndarray], feather_sigma: float = 1.0) -> list[np.ndarray]:
    """Apply [0.18, 0.64, 0.18] temporal smoothing + subtle anti-aliased edge feather."""
    n = len(alphas_u8)
    if n == 0:
        return []
    flt = [a.astype(np.float32) / 255.0 for a in alphas_u8]
    out: list[np.ndarray] = []
    for i in range(n):
        if n == 1:
            cur = flt[0]
        elif i == 0:
            cur = 0.80 * flt[0] + 0.20 * flt[1]
        elif i == n - 1:
            cur = 0.20 * flt[n - 2] + 0.80 * flt[n - 1]
        else:
            cur = 0.18 * flt[i - 1] + 0.64 * flt[i] + 0.18 * flt[i + 1]
        if feather_sigma > 0.05:
            cur = cv2.GaussianBlur(cur, (0, 0), sigmaX=feather_sigma, sigmaY=feather_sigma)
        # Keep interior fully opaque and exterior clean zero
        cur = np.clip((cur - 0.04) / 0.92, 0.0, 1.0)
        out.append(np.clip(cur * 255.0, 0, 255).astype(np.uint8))
    return out


def despill_edges(bgr_01: np.ndarray, alpha_01: np.ndarray) -> np.ndarray:
    """Attenuate warm amber/brown workshop spill on semi-transparent silhouette edges."""
    edge = ((alpha_01 > 0.03) & (alpha_01 < 0.88)).astype(np.float32)
    if edge.max() <= 0.0:
        return bgr_01
    out = bgr_01.copy()
    b, g, r = out[:, :, 0], out[:, :, 1], out[:, :, 2]
    excess = np.maximum(0.0, r - b * 1.05) * edge
    out[:, :, 2] = np.clip(r - excess * 0.65, 0.0, 1.0)
    out[:, :, 1] = np.clip(g - excess * 0.20, 0.0, 1.0)
    out[:, :, 0] = np.clip(b + excess * 0.18, 0.0, 1.0)
    return out


def extract_cyan_energy(bgr_01: np.ndarray, alpha_01: np.ndarray, radius_px: int = 56) -> np.ndarray:
    """Extract REAL electric cyan arcs/sparks in a halo around the robot (excludes warm tree lights)."""
    k_size = max(3, radius_px | 1)
    ker = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (k_size, k_size))
    halo = cv2.dilate((alpha_01 > 0.35).astype(np.uint8), ker, iterations=1)
    ring = (halo > 0) & (alpha_01 < 0.80)
    if not np.any(ring):
        return np.zeros_like(bgr_01)

    bgr_u8 = np.clip(bgr_01 * 255.0, 0, 255).astype(np.uint8)
    hsv = cv2.cvtColor(bgr_u8, cv2.COLOR_BGR2HSV)
    hue = hsv[:, :, 0].astype(np.float32)
    sat = hsv[:, :, 1].astype(np.float32) / 255.0
    b, g, r = bgr_01[:, :, 0], bgr_01[:, :, 1], bgr_01[:, :, 2]

    cyan_m = ring & (hue >= 84) & (hue <= 114) & (sat > 0.32) & (b > 0.56) & (g > 0.46) & (b > r * 1.25)
    energy = np.zeros_like(bgr_01)
    energy[cyan_m] = bgr_01[cyan_m]
    energy = cv2.GaussianBlur(energy, (0, 0), sigmaX=1.4, sigmaY=1.4)
    return np.clip(energy, 0.0, 1.0)


def color_grade_subject(bgr_01: np.ndarray, energy: float) -> np.ndarray:
    """Subtle cool balance keeping pearl white armor, purple trim & cyan eyes faithful."""
    b, g, r = bgr_01[:, :, 0], bgr_01[:, :, 1], bgr_01[:, :, 2]
    luma = 0.114 * b + 0.587 * g + 0.299 * r
    shadow_w = np.clip(1.0 - luma * 1.35, 0.0, 1.0)
    b = np.clip(b + shadow_w * (0.032 + 0.025 * energy), 0.0, 1.0)
    g = np.clip(g + shadow_w * (0.008 + 0.012 * energy), 0.0, 1.0)
    r = np.clip(r - shadow_w * 0.030, 0.0, 1.0)
    out = np.stack([b, g, r], axis=-1)
    return np.clip((out - 0.5) * 1.04 + 0.502, 0.0, 1.0)


# ---------------- SAM 2.1 Video Predictor ----------------

def segment_shot_sam2(
    predictor: Any,
    shot_name: str,
    frames_bgr: list[np.ndarray],
    work_dir: Path,
    force: bool = False,
) -> tuple[list[np.ndarray], dict[str, Any]]:
    import torch

    shot_dir = work_dir / shot_name
    shot_dir.mkdir(parents=True, exist_ok=True)
    ckpt_npz = shot_dir / "alphas.npz"
    n_frames = len(frames_bgr)

    if (not force) and ckpt_npz.exists():
        data = np.load(str(ckpt_npz))
        arr = data["alphas"]
        if arr.shape[0] == n_frames and arr.shape[1:] == frames_bgr[0].shape[:2]:
            log(f"[CKPT] Reusing SAM 2.1 masks for {shot_name}: {ckpt_npz.name} ({n_frames} frames)")
            return [arr[i] for i in range(n_frames)], {"reused": True, "frames": n_frames, "seconds": 0.0}

    t0 = time.time()
    jpeg_dir = shot_dir / "jpegs"
    if jpeg_dir.exists():
        shutil.rmtree(jpeg_dir)
    jpeg_dir.mkdir(parents=True, exist_ok=True)
    h, w, _ = frames_bgr[0].shape
    for i, fr in enumerate(frames_bgr):
        cv2.imwrite(str(jpeg_dir / f"{i:05d}.jpg"), fr, [int(cv2.IMWRITE_JPEG_QUALITY), 95])

    log(f"[SAM2:{shot_name}] Tracking {n_frames} frames ({w}x{h})...")
    autocast_dtype = torch.bfloat16 if (torch.cuda.is_available() and torch.cuda.is_bf16_supported()) else torch.float16
    raw_alphas: list[np.ndarray] = [np.zeros((h, w), dtype=np.uint8) for _ in range(n_frames)]

    with torch.inference_mode(), torch.autocast("cuda", dtype=autocast_dtype):
        state = predictor.init_state(video_path=str(jpeg_dir))
        try:
            anchors = SHOT_ANCHORS[shot_name]
            for anc in anchors:
                fidx = min(n_frames - 1, max(0, int(round(float(anc["frac"]) * (n_frames - 1)))))
                pos = anc["pos"]
                neg = anc["neg"]
                pts = np.array([[x * w, y * h] for x, y in (pos + neg)], dtype=np.float32)
                lbls = np.array(([1] * len(pos)) + ([0] * len(neg)), dtype=np.int32)
                predictor.add_new_points_or_box(
                    inference_state=state,
                    frame_idx=fidx,
                    obj_id=1,
                    points=pts,
                    labels=lbls,
                    clear_old_points=True,
                    normalize_coords=True,
                )
                log(f"[SAM2:{shot_name}] Anchor frame={fidx} (+{len(pos)} / -{len(neg)} pts)")

            # Propagate forward from frame 0 across the entire shot
            for fidx, obj_ids, mask_logits in predictor.propagate_in_video(state, start_frame_idx=0):
                logits = mask_logits[0, 0].detach().float().cpu().numpy()
                # Smooth probability instead of harsh binary step
                prob = 1.0 / (1.0 + np.exp(-np.clip(logits / 1.15, -20.0, 20.0)))
                prob = fill_internal_holes(prob, thr=0.45)
                raw_alphas[int(fidx)] = np.clip(prob * 255.0, 0, 255).astype(np.uint8)
        finally:
            predictor.reset_state(state)
            del state
            gc.collect()
            if torch.cuda.is_available():
                torch.cuda.empty_cache()

    smoothed = temporal_smooth_alphas(raw_alphas, feather_sigma=1.0)
    np.savez_compressed(str(ckpt_npz), alphas=np.stack(smoothed, axis=0))
    # Clean temporary JPEGs once checkpoint is safely written
    shutil.rmtree(jpeg_dir, ignore_errors=True)
    sec = round(time.time() - t0, 2)
    cov = [round(float((a > 127).mean()), 3) for a in (smoothed[0], smoothed[len(smoothed) // 2], smoothed[-1])]
    log(f"[SAM2:{shot_name}] Done in {sec}s | alpha coverage [start,mid,end]={cov} -> {ckpt_npz.name}")
    return smoothed, {"reused": False, "frames": n_frames, "seconds": sec, "coverage_start_mid_end": cov}


# ---------------- Studio Background & Compositing ----------------

def make_bg_grid(w: int, h: int) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    xn = xx / max(w - 1, 1)
    yn = yy / max(h - 1, 1)
    top = np.array([0.078, 0.027, 0.016], dtype=np.float32)  # BGR #040714
    bot = np.array([0.125, 0.027, 0.051], dtype=np.float32)  # BGR #0D0720
    bg = top[None, None, :] * (1.0 - yn[:, :, None]) + bot[None, None, :] * yn[:, :, None]
    return bg, xn, yn


def make_particles(count: int, seed: int = 42) -> dict[str, np.ndarray]:
    rng = np.random.default_rng(seed)
    return {
        "x": rng.uniform(0.0, 1.0, count).astype(np.float32),
        "y": rng.uniform(0.0, 1.0, count).astype(np.float32),
        "vy": rng.uniform(0.025, 0.090, count).astype(np.float32),
        "size": rng.uniform(1.4, 3.8, count).astype(np.float32),
        "phase": rng.uniform(0.0, 2.0 * math.pi, count).astype(np.float32),
        "is_cyan": (rng.random(count) > 0.35),
    }


def draw_particles(canvas: np.ndarray, parts: dict[str, np.ndarray], t: float, energy: float, safe: tuple[float, float, float]) -> None:
    h, w, _ = canvas.shape
    cx, rx, ry = safe
    cy = 0.48
    overlay = canvas.copy()
    alpha = 0.25 + 0.40 * energy
    for i in range(len(parts["x"])):
        px = (float(parts["x"][i]) + 0.012 * math.sin(t * 1.3 + float(parts["phase"][i]))) % 1.0
        py = (float(parts["y"][i]) - float(parts["vy"][i]) * t) % 1.0
        if ((px - cx) / max(rx, 0.05)) ** 2 + ((py - cy) / max(ry, 0.05)) ** 2 < 1.0:
            continue
        x_i = int(px * (w - 1))
        y_i = int(py * (h - 1))
        rad = max(1, int(round(float(parts["size"][i]) * (1.0 + 0.40 * energy))))
        col = (1.0, 0.85, 0.10) if bool(parts["is_cyan"][i]) else (0.93, 0.28, 0.50)
        cv2.circle(overlay, (x_i, y_i), rad, col, -1, lineType=cv2.LINE_AA)
    cv2.addWeighted(overlay, alpha, canvas, 1.0 - alpha, 0.0, dst=canvas)


def build_studio_bg(bg_base: np.ndarray, xn: np.ndarray, yn: np.ndarray, progress: float, energy: float, pulse: float, desktop: bool) -> np.ndarray:
    h, w, _ = bg_base.shape
    canvas = bg_base.copy()
    d_c = np.sqrt(((xn - 0.50) / (0.32 if desktop else 0.58)) ** 2 + ((yn - 0.48) / 0.54) ** 2)
    aura_c = np.exp(-d_c * d_c * 1.9) * (0.14 + 0.30 * energy + 0.32 * pulse)
    d_v = np.sqrt(((xn - 0.56) / (0.38 if desktop else 0.62)) ** 2 + ((yn - 0.58) / 0.58) ** 2)
    aura_v = np.exp(-d_v * d_v * 1.7) * (0.12 + 0.22 * energy)
    canvas[:, :, 0] += aura_c * 1.00 + aura_v * 0.90
    canvas[:, :, 1] += aura_c * 0.78 + aura_v * 0.22
    canvas[:, :, 2] += aura_c * 0.05 + aura_v * 0.54

    if desktop:
        # Subtle parallax architectural lines on outer wings
        shift = progress * 0.12
        for lx in (0.10, 0.18, 0.82, 0.90):
            px = int(((lx + (shift if lx > 0.5 else -shift)) % 1.0) * (w - 1))
            cv2.line(canvas, (px, int(h * 0.08)), (px, int(h * 0.92)), (0.26, 0.13, 0.08), 1, cv2.LINE_AA)
    return canvas


def composite_robot_on_studio(
    src_bgr: np.ndarray,
    alpha_u8: np.ndarray,
    bg_base: np.ndarray,
    xn: np.ndarray,
    yn: np.ndarray,
    parts: dict[str, np.ndarray],
    progress: float,
    energy: float,
    pulse: float,
    t_sec: float,
    desktop: bool,
    keep_cyan_halo: bool,
    add_floor_shadow: bool,
) -> np.ndarray:
    h, w, _ = bg_base.shape
    canvas = build_studio_bg(bg_base, xn, yn, progress, energy, pulse, desktop=desktop)

    if add_floor_shadow:
        sh_d = np.sqrt(((xn - 0.50) / (0.18 if desktop else 0.34)) ** 2 + ((yn - 0.94) / 0.045) ** 2)
        shadow = np.exp(-sh_d * sh_d * 2.0) * 0.55
        canvas *= (1.0 - shadow[:, :, None])

    src_01 = src_bgr.astype(np.float32) / 255.0
    a_01 = alpha_u8.astype(np.float32) / 255.0
    src_clean = despill_edges(src_01, a_01)
    src_graded = color_grade_subject(src_clean, energy)
    cyan_glow = extract_cyan_energy(src_01, a_01, radius_px=56) if keep_cyan_halo else None

    sh, sw, _ = src_bgr.shape
    if desktop:
        zoom = 1.0 + 0.04 * math.sin(progress * math.pi)
        target_h = int(round(h * 0.96 * zoom))
        target_w = int(round(sw * (target_h / max(sh, 1))))
    else:
        zoom = 1.0 + 0.03 * math.sin(progress * math.pi)
        scale = max(w / max(sw, 1), h / max(sh, 1)) * zoom
        target_w, target_h = int(round(sw * scale)), int(round(sh * scale))

    fg = cv2.resize(src_graded, (target_w, target_h), interpolation=cv2.INTER_CUBIC)
    am = cv2.resize(a_01, (target_w, target_h), interpolation=cv2.INTER_LINEAR)[:, :, None]
    cg = cv2.resize(cyan_glow, (target_w, target_h), interpolation=cv2.INTER_LINEAR) if cyan_glow is not None else None

    # Center horizontally and align slightly above bottom for Desktop (full feet visible)
    y0 = (h - target_h) // 2 if not desktop else max(0, (h - target_h) // 2)
    x0 = (w - target_w) // 2
    sy0 = max(0, -y0)
    sx0 = max(0, -x0)
    dy0 = max(0, y0)
    dx0 = max(0, x0)
    ch = min(h - dy0, target_h - sy0)
    cw = min(w - dx0, target_w - sx0)

    roi = canvas[dy0 : dy0 + ch, dx0 : dx0 + cw]
    am_c = am[sy0 : sy0 + ch, sx0 : sx0 + cw]
    fg_c = fg[sy0 : sy0 + ch, sx0 : sx0 + cw]
    # Clean composite over pure obsidian/indigo studio
    out_roi = roi * (1.0 - am_c) + fg_c * am_c
    # Screen-blend extracted REAL cyan energy arcs on top of studio background
    if cg is not None:
        cg_c = cg[sy0 : sy0 + ch, sx0 : sx0 + cw] * 0.92
        out_roi = 1.0 - (1.0 - np.clip(out_roi, 0.0, 1.0)) * (1.0 - np.clip(cg_c, 0.0, 1.0))
    canvas[dy0 : dy0 + ch, dx0 : dx0 + cw] = out_roi

    if pulse > 0.01:
        beam = np.exp(-((yn - 0.50) / 0.08) ** 2) * pulse * 0.34
        canvas[:, :, 0] += beam * 1.00
        canvas[:, :, 1] += beam * 0.86
        canvas[:, :, 2] += beam * 0.12

    draw_particles(canvas, parts, t_sec, energy, safe=(0.50, 0.21 if desktop else 0.34, 0.38))
    return np.clip(canvas * 255.0, 0, 255).astype(np.uint8)


def encode_raw_pipe(frames_bgr: list[np.ndarray], w: int, h: int, fps: int, out_path: Path, codec_args: list[str]) -> None:
    cmd = [
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
        "-f", "rawvideo", "-pix_fmt", "bgr24",
        "-s", f"{w}x{h}", "-r", str(fps), "-i", "-",
        "-an", *codec_args, str(out_path),
    ]
    log(f"Encoding {out_path.name} ({w}x{h}, {len(frames_bgr)} frames @ {fps}fps)...")
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    assert proc.stdin is not None
    for fr in frames_bgr:
        proc.stdin.write(fr.tobytes())
    proc.stdin.close()
    rc = proc.wait()
    if rc != 0:
        raise RuntimeError(f"ffmpeg failed ({rc}) for {out_path}")
    log(f"OK {out_path.name} ({out_path.stat().st_size:,d} B)")


def build_review_sheets(
    d_tiles: list[np.ndarray],
    m_tiles: list[np.ndarray],
    a_tiles: list[np.ndarray],
    labels: list[str],
    out_rgb: Path,
    out_alpha: Path,
) -> None:
    try:
        tf = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 28)
        sf = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 16)
        lf = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 15)
    except Exception:
        tf = ImageFont.load_default()
        sf = ImageFont.load_default()
        lf = ImageFont.load_default()

    # 1) RGB 6-moment review (Desktop 16:9 top, Mobile 9:16 bottom)
    W, H = 2400, 1240
    board = Image.new("RGB", (W, H), (4, 7, 20))
    draw = ImageDraw.Draw(board)
    draw.text((24, 18), "WEB-005-MATTE — ROTOSCOPIA META SAM 2.1 (FONDO OBSIDIANA/ÍNDIGO LIMPIO)", fill=(248, 250, 252), font=tf)
    draw.text((24, 54), "Sin taller · Sin árbol ni Navidad · Energía cian real preservada · Desktop 16:9 (arriba) & Móvil 9:16 (abajo)", fill=(148, 163, 184), font=sf)
    n = len(d_tiles)
    pad = 20
    cw = (W - pad * (n + 1)) // n
    for i in range(n):
        x0 = pad + i * (cw + pad)
        di = Image.fromarray(cv2.cvtColor(d_tiles[i], cv2.COLOR_BGR2RGB))
        di.thumbnail((cw, 300), Image.LANCZOS)
        board.paste(di, (x0 + (cw - di.width) // 2, 92))
        draw.text((x0 + 4, 404), f"D · {labels[i]}", fill=(0, 217, 255), font=lf)

        mi = Image.fromarray(cv2.cvtColor(m_tiles[i], cv2.COLOR_BGR2RGB))
        mi.thumbnail((cw, 740), Image.LANCZOS)
        board.paste(mi, (x0 + (cw - mi.width) // 2, 444))
        draw.text((x0 + 4, 1196), f"M · {labels[i]}", fill=(167, 139, 250), font=lf)
    board.save(out_rgb, quality=92)

    # 2) Pure Alpha B/W audit sheet
    AW, AH = 2400, 760
    aboard = Image.new("RGB", (AW, AH), (10, 12, 24))
    adraw = ImageDraw.Draw(aboard)
    adraw.text((24, 18), "WEB-005-MATTE — AUDITORÍA DE MÁSCARA ALPHA PURA (META SAM 2.1, APACHE 2.0)", fill=(248, 250, 252), font=tf)
    for i in range(n):
        x0 = pad + i * (cw + pad)
        ai = Image.fromarray(a_tiles[i], mode="L").convert("RGB")
        ai.thumbnail((cw, 640), Image.LANCZOS)
        aboard.paste(ai, (x0 + (cw - ai.width) // 2, 74))
        adraw.text((x0 + 4, 724), labels[i], fill=(34, 211, 238), font=lf)
    aboard.save(out_alpha, quality=92)
    log(f"OK review sheets -> {out_rgb.name}, {out_alpha.name}")


def run_preflight(args: argparse.Namespace) -> dict[str, Any]:
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    log("=== PREFLIGHT WEB-005-MATTE ===")
    rep: dict[str, Any] = {
        "python": sys.version.split()[0],
        "ffmpeg": shutil.which("ffmpeg"),
        "ffprobe": shutil.which("ffprobe"),
        "cv2": cv2.__version__,
        "sam2_license": "Apache-2.0",
        "sam2_cfg": args.sam2_cfg,
        "sam2_ckpt": args.sam2_ckpt,
        "sam2_ckpt_exists": Path(args.sam2_ckpt).exists(),
        "sam2_ckpt_bytes": Path(args.sam2_ckpt).stat().st_size if Path(args.sam2_ckpt).exists() else 0,
        "cuda_available": False,
        "gpu_name": "none",
        "bfloat16_supported": False,
        "sam2_import_ok": False,
        "reel_ok": False,
    }
    try:
        import torch

        rep["torch"] = torch.__version__
        rep["cuda_available"] = bool(torch.cuda.is_available())
        if torch.cuda.is_available():
            rep["gpu_name"] = torch.cuda.get_device_name(0)
            rep["bfloat16_supported"] = bool(torch.cuda.is_bf16_supported())
    except Exception as exc:
        rep["torch_error"] = f"{type(exc).__name__}: {exc}"

    ensure_sam2_path()
    try:
        from sam2.build_sam import build_sam2_video_predictor  # noqa: F401
        rep["sam2_import_ok"] = True
    except Exception as exc:
        rep["sam2_error"] = f"{type(exc).__name__}: {exc}"

    rp = Path(args.source_reel)
    if rp.exists():
        rep["reel"] = {**probe_video(rp), "sha256": sha256_file(rp)}
        rep["reel_ok"] = True
    else:
        rep["reel_error"] = f"Missing source reel: {rp}"

    (out_dir / "preflight-matte.json").write_text(json.dumps(rep, indent=2), encoding="utf-8")
    log(json.dumps(rep, indent=2))

    ok = (
        rep["cuda_available"]
        and rep["sam2_import_ok"]
        and rep["sam2_ckpt_exists"]
        and rep["sam2_ckpt_bytes"] > 100_000_000
        and rep["reel_ok"]
        and bool(rep["ffmpeg"])
        and bool(rep["ffprobe"])
    )
    if not ok:
        raise RuntimeError("PREFLIGHT FAILED: check preflight-matte.json for missing requirements.")
    log("PREFLIGHT PASSED.")
    return rep


def main() -> None:
    configure_stdio()
    p = argparse.ArgumentParser(description="FMX WEB-005-MATTE SAM 2.1 Video Rotoscoping Pipeline")
    p.add_argument("--source-reel", default="/content/web005_inputs/FMX-Navidad-2026-Evolucion.mp4")
    p.add_argument("--work", default="/content/web005_matte_work")
    p.add_argument("--out", default="/content/web005_matte_out")
    p.add_argument("--sam2-cfg", default="configs/sam2.1/sam2.1_hiera_l.yaml")
    p.add_argument("--sam2-ckpt", default="/content/sam2/checkpoints/sam2.1_hiera_large.pt")
    p.add_argument("--fps", type=int, default=24)
    p.add_argument("--gop", type=int, default=6)
    p.add_argument("--desktop-size", default="1280x720")
    p.add_argument("--mobile-size", default="720x1280")
    p.add_argument("--act1a-trim", default="3.50:4.20")
    p.add_argument("--act1b-trim", default="9.52:10.42")
    p.add_argument("--act2-trim", default="10.42:13.52")
    p.add_argument("--act3-trim", default="18.60:21.35")
    p.add_argument("--act3-crop-bottom", type=float, default=0.708)
    p.add_argument("--preflight-only", action="store_true")
    p.add_argument("--force-sam2", action="store_true")
    p.add_argument("--skip-webm", action="store_true")
    args = p.parse_args()

    pf = run_preflight(args)
    if args.preflight_only:
        return

    ensure_sam2_path()
    import torch
    from sam2.build_sam import build_sam2_video_predictor

    reel = Path(args.source_reel)
    work_dir = Path(args.work)
    out_dir = Path(args.out)
    work_dir.mkdir(parents=True, exist_ok=True)
    out_dir.mkdir(parents=True, exist_ok=True)

    fps = int(args.fps)
    t1a = parse_trim(args.act1a_trim)
    t1b = parse_trim(args.act1b_trim)
    t2 = parse_trim(args.act2_trim)
    t3 = parse_trim(args.act3_trim)
    crop3 = float(args.act3_crop_bottom)

    # Exact frame counts matching approved ac85e46 timeline (~9.63s @ 24fps)
    n1a = max(1, int(round((t1a[1] - t1a[0]) * fps))) + 7
    n1b = max(1, int(round((t1b[1] - t1b[0]) * fps))) + 12
    n2 = max(1, int(round((t2[1] - t2[0]) * fps))) + 20
    n3 = max(1, int(round((t3[1] - t3[0]) * fps))) + 13

    log(f"Decoding shots: shot1a={n1a}, shot1b_act2={n1b + n2} ({n1b}+{n2}), shot3={n3}")
    frames_1a = read_resampled_segment(reel, t1a[0], t1a[1], n1a, crop_bottom=1.0)
    frames_1b2 = read_resampled_segment(reel, t1b[0], t2[1], n1b + n2, crop_bottom=1.0)
    frames_3 = read_resampled_segment(reel, t3[0], t3[1], n3, crop_bottom=crop3)

    log(f"Loading Meta SAM 2.1 ({args.sam2_cfg}, {Path(args.sam2_ckpt).name}, Apache 2.0)...")
    predictor = build_sam2_video_predictor(args.sam2_cfg, args.sam2_ckpt)

    sam2_stats: dict[str, Any] = {}
    alphas_1a, sam2_stats["shot1a"] = segment_shot_sam2(predictor, "shot1a", frames_1a, work_dir, force=args.force_sam2)
    alphas_1b2, sam2_stats["shot1b_act2"] = segment_shot_sam2(predictor, "shot1b_act2", frames_1b2, work_dir, force=args.force_sam2)
    alphas_3, sam2_stats["shot3"] = segment_shot_sam2(predictor, "shot3", frames_3, work_dir, force=args.force_sam2)

    del predictor
    gc.collect()
    if torch.cuda.is_available():
        torch.cuda.empty_cache()

    dw, dh = parse_size(args.desktop_size)
    mw, mh = parse_size(args.mobile_size)
    bg_d, xn_d, yn_d = make_bg_grid(dw, dh)
    bg_m, xn_m, yn_m = make_bg_grid(mw, mh)
    parts_d = make_particles(42, seed=2025)
    parts_m = make_particles(26, seed=2026)

    # Render each shot onto the continuous obsidian/indigo studio BEFORE crossfading 1A -> 1B
    xf = min(5, len(frames_1a) // 3, n1b // 3)
    cut1 = (len(frames_1a) - xf) + n1b
    cut2 = (len(frames_1a) - xf) + len(frames_1b2)
    total_frames = cut2 + len(frames_3)

    def render_pair(src: np.ndarray, alp: np.ndarray, i_global: int, keep_halo: bool, floor_sh: bool) -> tuple[np.ndarray, np.ndarray]:
        prog = i_global / max(total_frames - 1, 1)
        t_sec = i_global / float(fps)
        if i_global < cut1:
            energy = 0.22 * (i_global / max(cut1, 1))
        elif i_global < cut2:
            energy = 0.25 + 0.75 * math.sin(((i_global - cut1) / max(cut2 - cut1, 1)) * math.pi)
        else:
            energy = 0.18 * (1.0 - (i_global - cut2) / max(total_frames - cut2, 1))
        pulse = float(math.exp(-((i_global - cut2) / 3.0) ** 2)) if abs(i_global - cut2) < 9 else 0.0
        df = composite_robot_on_studio(src, alp, bg_d, xn_d, yn_d, parts_d, prog, energy, pulse, t_sec, True, keep_halo, floor_sh)
        mf = composite_robot_on_studio(src, alp, bg_m, xn_m, yn_m, parts_m, prog, energy, pulse, t_sec, False, keep_halo, floor_sh)
        return df, mf

    log(f"Compositing {total_frames} frames onto clean obsidian/indigo studio...")
    d_1a, m_1a = [], []
    for k in range(len(frames_1a)):
        df, mf = render_pair(frames_1a[k], alphas_1a[k], k, keep_halo=False, floor_sh=True)
        d_1a.append(df); m_1a.append(mf)

    d_1b2, m_1b2 = [], []
    for k in range(len(frames_1b2)):
        gi = (len(frames_1a) - xf) + k
        is_act2 = k >= (n1b - 8)
        df, mf = render_pair(frames_1b2[k], alphas_1b2[k], gi, keep_halo=is_act2, floor_sh=True)
        d_1b2.append(df); m_1b2.append(mf)

    # Smooth 5-frame crossfade on already-matted studio frames (zero background jump!)
    for k in range(xf):
        a = (k + 1) / float(xf + 1)
        d_1b2[k] = cv2.addWeighted(d_1a[len(d_1a) - xf + k], 1.0 - a, d_1b2[k], a, 0.0)
        m_1b2[k] = cv2.addWeighted(m_1a[len(m_1a) - xf + k], 1.0 - a, m_1b2[k], a, 0.0)

    d_3, m_3 = [], []
    for k in range(len(frames_3)):
        gi = cut2 + k
        df, mf = render_pair(frames_3[k], alphas_3[k], gi, keep_halo=False, floor_sh=False)
        d_3.append(df); m_3.append(mf)

    d_frames = d_1a[:-xf] + d_1b2 + d_3
    m_frames = m_1a[:-xf] + m_1b2 + m_3
    all_alphas = alphas_1a[:-xf] + alphas_1b2 + alphas_3

    gop = str(int(args.gop))
    outputs: list[Path] = []
    d_mp4 = out_dir / "fmx-evolution-desktop-16x9.mp4"
    m_mp4 = out_dir / "fmx-evolution-mobile-9x16.mp4"
    encode_raw_pipe(d_frames, dw, dh, fps, d_mp4, [
        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-profile:v", "high",
        "-crf", "21", "-preset", "medium", "-g", gop, "-keyint_min", gop,
        "-sc_threshold", "0", "-bf", "0", "-movflags", "+faststart",
    ])
    outputs.append(d_mp4)
    encode_raw_pipe(m_frames, mw, mh, fps, m_mp4, [
        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-profile:v", "main",
        "-crf", "22", "-preset", "medium", "-g", gop, "-keyint_min", gop,
        "-sc_threshold", "0", "-bf", "0", "-movflags", "+faststart",
    ])
    outputs.append(m_mp4)

    if not args.skip_webm:
        d_webm = out_dir / "fmx-evolution-desktop-16x9.webm"
        m_webm = out_dir / "fmx-evolution-mobile-9x16.webm"
        encode_raw_pipe(d_frames, dw, dh, fps, d_webm, [
            "-c:v", "libvpx-vp9", "-pix_fmt", "yuv420p", "-crf", "32", "-b:v", "0",
            "-g", gop, "-deadline", "good", "-cpu-used", "4", "-row-mt", "1", "-threads", "0",
        ])
        outputs.append(d_webm)
        encode_raw_pipe(m_frames, mw, mh, fps, m_webm, [
            "-c:v", "libvpx-vp9", "-pix_fmt", "yuv420p", "-crf", "33", "-b:v", "0",
            "-g", gop, "-deadline", "good", "-cpu-used", "4", "-row-mt", "1", "-threads", "0",
        ])
        outputs.append(m_webm)

    for name, frame in [
        ("poster-desktop-16x9", d_frames[0]),
        ("final-desktop-16x9", d_frames[-1]),
        ("poster-mobile-9x16", m_frames[0]),
        ("final-mobile-9x16", m_frames[-1]),
    ]:
        im = Image.fromarray(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
        wp = out_dir / f"{name}.webp"
        im.save(wp, quality=86)
        outputs.append(wp)
        if name.startswith("poster-"):
            jp = out_dir / f"{name}.jpg"
            im.save(jp, quality=88)
            outputs.append(jp)

    pick = [
        (0, "0% · MAXI SALUDO"),
        (max(0, cut1 - 12), "20% · ACTIVACIÓN"),
        (cut1 + int((cut2 - cut1) * 0.25), "40% · NÚCLEO ENERGÍA"),
        (cut1 + int((cut2 - cut1) * 0.65), "58% · TRANSFORMACIÓN"),
        (min(len(d_frames) - 1, cut2 + 4), "72% · REVEAL MAZINGER"),
        (len(d_frames) - 1, "100% · CIERRE HEROICO"),
    ]
    out_rgb = out_dir / "web005-matte-keyframes-review.png"
    out_alpha = out_dir / "web005-matte-alpha-audit.png"
    build_review_sheets(
        [d_frames[i] for i, _ in pick],
        [m_frames[i] for i, _ in pick],
        [all_alphas[i] for i, _ in pick],
        [lbl for _, lbl in pick],
        out_rgb,
        out_alpha,
    )
    outputs.extend([out_rgb, out_alpha])

    manifest = {
        "version": "web-005-matte-sam2.1",
        "noHunyuan": True,
        "segmentationModel": "Meta SAM 2.1 (sam2.1_hiera_large.pt)",
        "segmentationLicense": "Apache-2.0",
        "gpuName": pf.get("gpu_name"),
        "fps": fps,
        "totalFrames": len(d_frames),
        "durationSeconds": round(len(d_frames) / float(fps), 3),
        "gop": int(args.gop),
        "bFrames": 0,
        "hasAudio": False,
        "act3CropBottom": crop3,
        "sam2Stats": sam2_stats,
        "sourceReel": pf.get("reel"),
        "outputs": {},
    }
    for op in outputs:
        info: dict[str, Any] = {"bytes": op.stat().st_size, "sha256": sha256_file(op)}
        if op.suffix.lower() in (".mp4", ".webm"):
            info["probe"] = probe_video(op)
        manifest["outputs"][op.name] = info
    (out_dir / "manifest-web005-matte.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    log("=== WEB-005-MATTE COMPLETE ===")


if __name__ == "__main__":
    main()
