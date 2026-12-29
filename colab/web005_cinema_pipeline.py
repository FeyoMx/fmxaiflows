"""
FMX AI Flows — WEB-005 (Cinemática Premium al Scroll — Sin Hunyuan ni Modelos IA)

Reencuadra, unifica color, compone con parallax/partículas elegantes y exporta un
teaser silencioso de 8–12 s (default 10.0 s @ 24 fps, GOP=6, -bf 0, +faststart)
usando EXCLUSIVAMENTE los clips Gemini Omni originales del Reel navideño FMX
(antes de subtítulos, narración y música):
  - toy_clip.mp4       (Acto 1: Maxi Juguete vivo)
  - transform_clip.mp4 (Acto 2: Transformación real del Reel -> Max Mazinger)
  - adult_clip.mp4     (Acto 3: Cierre épico Max Mazinger con logo FMX claro)

PROHIBIDO degradar a disolvencia de PNG si falta transform_clip.mp4:
`--preflight-only` y `main()` fallan explícitamente (exit 1) si falta cualquier clip.
"""

from __future__ import annotations

import argparse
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


def configure_stdio() -> None:
    for s in (sys.stdout, sys.stderr):
        try:
            s.reconfigure(line_buffering=True)
        except Exception:
            pass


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


def resolve_input_clip(inputs_dir: Path, role: str) -> Path | None:
    candidates = [
        inputs_dir / f"{role}_clip.mp4",
        inputs_dir / f"{role}.mp4",
        inputs_dir / role / "clip.mp4",
    ]
    for c in candidates:
        if c.exists() and c.stat().st_size > 10_000:
            return c
    # Fallback recursive match by folder/filename
    for p in sorted(inputs_dir.rglob("*.mp4")):
        low = str(p.relative_to(inputs_dir)).lower().replace("\\", "/")
        if f"{role}/clip.mp4" in low or p.stem.lower() in (f"{role}_clip", role):
            if p.stat().st_size > 10_000:
                return p
    return None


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
        data = json.loads(out)
        streams = data.get("streams", [])
        vstream = next((s for s in streams if s.get("codec_type") == "video"), {})
        has_audio = any(s.get("codec_type") == "audio" for s in streams)
        dur = float(data.get("format", {}).get("duration", 0.0) or 0.0)
        return {
            "path": str(path),
            "bytes": path.stat().st_size,
            "duration": round(dur, 3),
            "width": int(vstream.get("width", 0)),
            "height": int(vstream.get("height", 0)),
            "codec": vstream.get("codec_name", ""),
            "r_frame_rate": vstream.get("r_frame_rate", ""),
            "nb_frames": int(vstream.get("nb_frames", 0) or 0),
            "has_audio": has_audio,
        }
    cap = cv2.VideoCapture(str(path))
    if not cap.isOpened():
        raise RuntimeError(f"Cannot open video: {path}")
    w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    fps = float(cap.get(cv2.CAP_PROP_FPS) or 24.0)
    nf = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
    cap.release()
    return {
        "path": str(path),
        "bytes": path.stat().st_size,
        "duration": round(nf / max(fps, 1e-3), 3),
        "width": w,
        "height": h,
        "codec": "unknown",
        "r_frame_rate": f"{fps:.2f}/1",
        "nb_frames": nf,
        "has_audio": False,
    }


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest().upper()


def preflight(inputs_dir: Path, out_dir: Path) -> tuple[dict[str, Path], dict[str, Any]]:
    out_dir.mkdir(parents=True, exist_ok=True)
    log("=== PREFLIGHT WEB-005 ===")
    report: dict[str, Any] = {
        "ffmpeg": shutil.which("ffmpeg"),
        "ffprobe": shutil.which("ffprobe"),
        "cv2": cv2.__version__,
        "numpy": np.__version__,
        "clips": {},
        "missing": [],
    }
    found: dict[str, Path] = {}
    for role in ("toy", "transform", "adult"):
        p = resolve_input_clip(inputs_dir, role)
        if p is None:
            report["missing"].append(f"{role}_clip.mp4")
            log(f"ERROR missing required clip: {role}_clip.mp4 in {inputs_dir}")
        else:
            meta = probe_video(p)
            meta["sha256"] = sha256_file(p)
            report["clips"][role] = meta
            found[role] = p
            log(f"OK {role}: {p.name} ({meta['width']}x{meta['height']}, {meta['duration']}s, {meta['bytes']} B)")

    (out_dir / "preflight-web005.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    if report["missing"]:
        log(f"PREFLIGHT FAILED: missing {report['missing']}. Never degrading to PNG crossfade.")
        raise FileNotFoundError(f"Missing required original Reel clips: {report['missing']}")
    if not report["ffmpeg"] or not report["ffprobe"]:
        raise RuntimeError("ffmpeg and ffprobe are required.")
    log("PREFLIGHT PASSED.")
    return found, report


def read_resampled_segment(path: Path, t_start: float, t_end: float, n_frames: int) -> list[np.ndarray]:
    """Read exact BGR frames evenly mapped from [t_start, t_end] into n_frames."""
    cap = cv2.VideoCapture(str(path))
    if not cap.isOpened():
        raise RuntimeError(f"Failed to open {path}")
    fps = float(cap.get(cv2.CAP_PROP_FPS) or 24.0)
    total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
    src_dur = total / max(fps, 1e-3)
    s0 = max(0.0, min(t_start, max(0.0, src_dur - 0.1)))
    s1 = max(s0 + 0.05, min(t_end, src_dur))

    raw_frames: list[np.ndarray] = []
    f0 = int(round(s0 * fps))
    f1 = min(max(total - 1, f0), int(round(s1 * fps)))
    cap.set(cv2.CAP_PROP_POS_FRAMES, f0)
    for _ in range(f0, f1 + 1):
        ok, fr = cap.read()
        if not ok:
            break
        raw_frames.append(fr)
    cap.release()
    if not raw_frames:
        raise RuntimeError(f"Decoded 0 frames from {path} [{s0:.2f}..{s1:.2f}s]")

    idxs = np.linspace(0, len(raw_frames) - 1, n_frames)
    return [raw_frames[int(round(i))] for i in idxs]


def color_grade_fmx(bgr: np.ndarray, energy: float) -> np.ndarray:
    """Shift warm Christmas cast subtly toward cool obsidian/cyan/violet FMX cinema look."""
    f = bgr.astype(np.float32) / 255.0
    # Slight cool balance in shadows/mids while protecting pearl whites and purple/cyan brand colors
    b, g, r = f[:, :, 0], f[:, :, 1], f[:, :, 2]
    luma = 0.114 * b + 0.587 * g + 0.299 * r
    shadow_w = np.clip(1.0 - luma * 1.45, 0.0, 1.0)
    b = np.clip(b + shadow_w * (0.045 + 0.035 * energy), 0.0, 1.0)
    g = np.clip(g + shadow_w * (0.012 + 0.015 * energy), 0.0, 1.0)
    r = np.clip(r - shadow_w * 0.040, 0.0, 1.0)
    # Gentle S-curve contrast
    out = np.stack([b, g, r], axis=-1)
    out = np.clip((out - 0.5) * 1.06 + 0.505, 0.0, 1.0)
    return out


def make_particles(count: int, seed: int = 42) -> dict[str, np.ndarray]:
    rng = np.random.default_rng(seed)
    return {
        "x": rng.uniform(0.0, 1.0, count).astype(np.float32),
        "y": rng.uniform(0.0, 1.0, count).astype(np.float32),
        "vy": rng.uniform(0.025, 0.095, count).astype(np.float32),
        "size": rng.uniform(1.5, 4.2, count).astype(np.float32),
        "phase": rng.uniform(0.0, 2.0 * math.pi, count).astype(np.float32),
        "is_cyan": (rng.random(count) > 0.38),
    }


def make_bg_grid(w: int, h: int) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    xn = xx / max(w - 1, 1)
    yn = yy / max(h - 1, 1)
    # Base obsidian-indigo gradient
    top = np.array([0.085, 0.032, 0.020], dtype=np.float32)     # BGR #050816
    mid = np.array([0.145, 0.035, 0.070], dtype=np.float32)     # BGR #120926
    bg = top[None, None, :] * (1.0 - yn[:, :, None]) + mid[None, None, :] * yn[:, :, None]
    return bg, xn, yn


def draw_particles(canvas: np.ndarray, parts: dict[str, np.ndarray], t: float, energy: float, safe_center: tuple[float, float, float]) -> None:
    """Draw subtle floating cyan/violet particles keeping face & chest logo clear."""
    h, w, _ = canvas.shape
    cx, rx, ry = safe_center  # normalized horizontal safe exclusion ellipse
    cy = 0.48
    overlay = canvas.copy()
    alpha_base = 0.24 + 0.42 * energy
    for i in range(len(parts["x"])):
        px = (float(parts["x"][i]) + 0.012 * math.sin(t * 1.4 + float(parts["phase"][i]))) % 1.0
        py = (float(parts["y"][i]) - float(parts["vy"][i]) * t) % 1.0
        # Keep particles out of the hero's face & chest logo zone
        if ((px - cx) / max(rx, 0.05)) ** 2 + ((py - cy) / max(ry, 0.05)) ** 2 < 1.0:
            continue
        x_i = int(px * (w - 1))
        y_i = int(py * (h - 1))
        rad = max(1, int(round(float(parts["size"][i]) * (1.0 + 0.45 * energy))))
        color = (1.0, 0.85, 0.08) if bool(parts["is_cyan"][i]) else (0.93, 0.28, 0.49)  # BGR cyan/violet
        cv2.circle(overlay, (x_i, y_i), rad, color, -1, lineType=cv2.LINE_AA)
    cv2.addWeighted(overlay, alpha_base, canvas, 1.0 - alpha_base, 0.0, dst=canvas)


def build_ellipse_mask(h: int, w: int, mode: str) -> np.ndarray:
    if mode == "none":
        return np.ones((h, w, 1), dtype=np.float32)
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    xn = (xx / max(w - 1, 1) - 0.5) / 0.47
    yn = (yy / max(h - 1, 1) - 0.49) / 0.50
    dist = np.sqrt(xn * xn + (yn * 0.88) ** 2)
    mask = np.clip((1.06 - dist) / 0.34, 0.0, 1.0)
    mask = mask * mask * (3.0 - 2.0 * mask)
    return mask[:, :, None].astype(np.float32)


def compose_desktop_frame(
    src_bgr: np.ndarray,
    bg_base: np.ndarray,
    xn: np.ndarray,
    yn: np.ndarray,
    subj_mask: np.ndarray,
    parts: dict[str, np.ndarray],
    progress: float,
    energy: float,
    pulse: float,
    t_sec: float,
) -> np.ndarray:
    h, w, _ = bg_base.shape
    canvas = bg_base.copy()

    # Subtle reactive radial aura behind hero (cyan left -> violet right)
    d_c = np.sqrt(((xn - 0.50) / 0.34) ** 2 + ((yn - 0.48) / 0.58) ** 2)
    aura_c = np.exp(-d_c * d_c * 1.9) * (0.14 + 0.28 * energy + 0.32 * pulse)
    d_v = np.sqrt(((xn - 0.58) / 0.40) ** 2 + ((yn - 0.56) / 0.62) ** 2)
    aura_v = np.exp(-d_v * d_v * 1.7) * (0.12 + 0.22 * energy)
    canvas[:, :, 0] += aura_c * 1.00 + aura_v * 0.90
    canvas[:, :, 1] += aura_c * 0.78 + aura_v * 0.22
    canvas[:, :, 2] += aura_c * 0.05 + aura_v * 0.54

    # Subtle parallax vertical tech lines on outer wings
    shift = progress * 0.14
    for lx in (0.10, 0.18, 0.82, 0.90):
        px = int(((lx + (shift if lx > 0.5 else -shift)) % 1.0) * (w - 1))
        cv2.line(canvas, (px, int(h * 0.08)), (px, int(h * 0.92)), (0.28, 0.14, 0.08), 1, cv2.LINE_AA)

    # Fit vertical source cleanly inside 16:9 canvas with subtle push-in (1.00 -> 1.05 -> 1.02)
    zoom = 1.0 + 0.05 * math.sin(progress * math.pi)
    sh, sw, _ = src_bgr.shape
    target_h = int(h * zoom)
    target_w = int(round(sw * (target_h / max(sh, 1))))
    graded = color_grade_fmx(src_bgr, energy)
    resized = cv2.resize(graded, (target_w, target_h), interpolation=cv2.INTER_CUBIC)
    m_res = cv2.resize(subj_mask[:, :, 0], (target_w, target_h), interpolation=cv2.INTER_LINEAR)[:, :, None]

    # Crop vertically if zoomed slightly taller than frame, center horizontally
    y0 = max(0, (target_h - h) // 2)
    crop = resized[y0 : y0 + h, :]
    mc = m_res[y0 : y0 + h, :]
    x0 = (w - crop.shape[1]) // 2
    x1 = x0 + crop.shape[1]
    sx0 = max(0, -x0)
    dx0 = max(0, x0)
    cw = min(w - dx0, crop.shape[1] - sx0)

    roi = canvas[:, dx0 : dx0 + cw]
    canvas[:, dx0 : dx0 + cw] = roi * (1.0 - mc[:, sx0 : sx0 + cw]) + crop[:, sx0 : sx0 + cw] * mc[:, sx0 : sx0 + cw]

    # Controlled energy sweep flash ONLY on short cut transitions (0.25 s)
    if pulse > 0.01:
        ring_y = int(h * (0.78 - 0.56 * min(1.0, energy)))
        beam = np.exp(-((yn - (ring_y / h)) / 0.065) ** 2) * pulse * 0.42
        canvas[:, :, 0] += beam * 1.00
        canvas[:, :, 1] += beam * 0.86
        canvas[:, :, 2] += beam * 0.12

    draw_particles(canvas, parts, t_sec, energy, safe_center=(0.50, 0.18, 0.36))
    return np.clip(canvas * 255.0, 0, 255).astype(np.uint8)


def compose_mobile_frame(
    src_bgr: np.ndarray,
    parts: dict[str, np.ndarray],
    progress: float,
    energy: float,
    pulse: float,
    t_sec: float,
    mw: int,
    mh: int,
) -> np.ndarray:
    sh, sw, _ = src_bgr.shape
    zoom = 1.0 + 0.04 * math.sin(progress * math.pi)
    scale = max(mw / max(sw, 1), mh / max(sh, 1)) * zoom
    nw, nh = int(round(sw * scale)), int(round(sh * scale))
    graded = color_grade_fmx(src_bgr, energy)
    resized = cv2.resize(graded, (nw, nh), interpolation=cv2.INTER_CUBIC)
    x0 = max(0, (nw - mw) // 2)
    y0 = max(0, (nh - mh) // 2)
    canvas = resized[y0 : y0 + mh, x0 : x0 + mw].copy()

    # Subtle top/bottom vignette for mobile legibility of copy & CTA
    yn = np.linspace(0.0, 1.0, mh, dtype=np.float32)[:, None, None]
    vig = np.clip(1.0 - 0.38 * np.maximum(0.0, (0.14 - yn) / 0.14) - 0.42 * np.maximum(0.0, (yn - 0.82) / 0.18), 0.50, 1.0)
    canvas *= vig

    if pulse > 0.01:
        beam = np.exp(-((yn[:, :, 0] - 0.50) / 0.08) ** 2) * pulse * 0.36
        canvas[:, :, 0] += beam[:, None] * 1.00
        canvas[:, :, 1] += beam[:, None] * 0.86
        canvas[:, :, 2] += beam[:, None] * 0.12

    draw_particles(canvas, parts, t_sec, energy, safe_center=(0.50, 0.30, 0.34))
    return np.clip(canvas * 255.0, 0, 255).astype(np.uint8)


def encode_raw_pipe(frames_bgr: list[np.ndarray], w: int, h: int, fps: int, out_path: Path, codec_args: list[str]) -> None:
    cmd = [
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
        "-f", "rawvideo", "-pix_fmt", "bgr24",
        "-s", f"{w}x{h}", "-r", str(fps), "-i", "-",
        "-an",
        *codec_args,
        str(out_path),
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


def build_review_sheet(d_frames: list[np.ndarray], m_frames: list[np.ndarray], out_path: Path) -> None:
    W, H = 2400, 1280
    board = Image.new("RGB", (W, H), (7, 10, 24))
    draw = ImageDraw.Draw(board)
    try:
        tf = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 28)
        lf = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 17)
    except Exception:
        tf = ImageFont.load_default()
        lf = ImageFont.load_default()

    draw.text((28, 22), "WEB-005 — TEASER CINEMATOGRÁFICO AL SCROLL (DESKTOP 16:9 & MÓVIL 9:16)", fill=(248, 250, 252), font=tf)
    marks = [
        (0.00, "0% · MAXI JUGUETE"),
        (0.28, "28% · ENERGÍA / ENTRADA"),
        (0.55, "55% · TRANSFORMACIÓN"),
        (0.78, "78% · ENSAMBLAJE"),
        (0.99, "100% · MAX MAZINGER"),
    ]
    pad = 24
    cw = (W - pad * 6) // 5
    for idx, (frac, label) in enumerate(marks):
        fi = min(len(d_frames) - 1, int(round(frac * (len(d_frames) - 1))))
        x0 = pad + idx * (cw + pad)
        # Desktop 16:9 row
        di = Image.fromarray(cv2.cvtColor(d_frames[fi], cv2.COLOR_BGR2RGB))
        di.thumbnail((cw, 360), Image.LANCZOS)
        board.paste(di, (x0 + (cw - di.width) // 2, 92))
        draw.text((x0 + 4, 464), f"D · {label}", fill=(0, 217, 255), font=lf)
        # Mobile 9:16 row
        mi = Image.fromarray(cv2.cvtColor(m_frames[fi], cv2.COLOR_BGR2RGB))
        mi.thumbnail((cw, 700), Image.LANCZOS)
        board.paste(mi, (x0 + (cw - mi.width) // 2, 514))
        draw.text((x0 + 4, 1226), f"M · {label}", fill=(167, 139, 250), font=lf)
    board.save(out_path, quality=92)
    log(f"OK review sheet -> {out_path}")


def main() -> None:
    configure_stdio()
    p = argparse.ArgumentParser(description="FMX WEB-005 Scroll Cinema Video Pipeline (no Hunyuan)")
    p.add_argument("--inputs", default="/content/web005_inputs")
    p.add_argument("--out", default="/content/web005_out")
    p.add_argument("--fps", type=int, default=24)
    p.add_argument("--duration", type=float, default=10.0)
    p.add_argument("--desktop-size", default="1280x720")
    p.add_argument("--mobile-size", default="720x1280")
    p.add_argument("--gop", type=int, default=6)
    p.add_argument("--toy-trim", default="0.0:2.8")
    p.add_argument("--transform-trim", default="0.0:4.6")
    p.add_argument("--adult-trim", default="0.0:2.6")
    p.add_argument("--subject-mask", choices=["ellipse", "none"], default="ellipse")
    p.add_argument("--preflight-only", action="store_true")
    args = p.parse_args()

    inputs_dir = Path(args.inputs)
    out_dir = Path(args.out)
    found, pf_report = preflight(inputs_dir, out_dir)
    if args.preflight_only:
        return

    fps = int(args.fps)
    total_frames = int(round(float(args.duration) * fps))
    t_toy = parse_trim(args.toy_trim)
    t_trn = parse_trim(args.transform_trim)
    t_adt = parse_trim(args.adult_trim)
    raw_sum = (t_toy[1] - t_toy[0]) + (t_trn[1] - t_trn[0]) + (t_adt[1] - t_adt[0])
    n_toy = int(round(total_frames * (t_toy[1] - t_toy[0]) / raw_sum))
    n_trn = int(round(total_frames * (t_trn[1] - t_trn[0]) / raw_sum))
    n_adt = max(1, total_frames - n_toy - n_trn)

    log(f"Timeline: {total_frames} frames ({args.duration:.2f}s @ {fps}fps) -> toy={n_toy}, transform={n_trn}, adult={n_adt}")
    f_toy = read_resampled_segment(found["toy"], t_toy[0], t_toy[1], n_toy)
    f_trn = read_resampled_segment(found["transform"], t_trn[0], t_trn[1], n_trn)
    f_adt = read_resampled_segment(found["adult"], t_adt[0], t_adt[1], n_adt)
    seq = f_toy + f_trn + f_adt

    dw, dh = parse_size(args.desktop_size)
    mw, mh = parse_size(args.mobile_size)
    bg_base, xn, yn = make_bg_grid(dw, dh)
    src_h, src_w, _ = seq[0].shape
    subj_mask = build_ellipse_mask(src_h, src_w, args.subject_mask)
    parts_d = make_particles(42, seed=2025)
    parts_m = make_particles(26, seed=2026)

    cut1, cut2 = n_toy, n_toy + n_trn
    d_frames: list[np.ndarray] = []
    m_frames: list[np.ndarray] = []
    for i, src in enumerate(seq):
        prog = i / max(total_frames - 1, 1)
        t_sec = i / float(fps)
        # Smooth energy rise during Act 2 transformation
        if i < cut1:
            energy = 0.25 * (i / max(cut1, 1))
        elif i < cut2:
            energy = 0.25 + 0.75 * math.sin(((i - cut1) / max(n_trn, 1)) * math.pi)
        else:
            energy = 0.20 * (1.0 - (i - cut2) / max(n_adt, 1))
        # Short energy pulse ONLY across the 6-frame seam at cut1 and cut2
        pulse = max(
            math.exp(-((i - cut1) / 3.2) ** 2),
            math.exp(-((i - cut2) / 3.2) ** 2),
        )
        pulse = float(pulse) if pulse > 0.08 else 0.0
        d_frames.append(compose_desktop_frame(src, bg_base, xn, yn, subj_mask, parts_d, prog, energy, pulse, t_sec))
        m_frames.append(compose_mobile_frame(src, parts_m, prog, energy, pulse, t_sec, mw, mh))

    gop = str(int(args.gop))
    d_mp4 = out_dir / "fmx-evolution-desktop-16x9.mp4"
    d_webm = out_dir / "fmx-evolution-desktop-16x9.webm"
    m_mp4 = out_dir / "fmx-evolution-mobile-9x16.mp4"
    m_webm = out_dir / "fmx-evolution-mobile-9x16.webm"

    encode_raw_pipe(d_frames, dw, dh, fps, d_mp4, [
        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-profile:v", "high",
        "-crf", "21", "-preset", "slow", "-g", gop, "-keyint_min", gop,
        "-sc_threshold", "0", "-bf", "0", "-movflags", "+faststart",
    ])
    encode_raw_pipe(d_frames, dw, dh, fps, d_webm, [
        "-c:v", "libvpx-vp9", "-pix_fmt", "yuv420p", "-crf", "31", "-b:v", "0",
        "-g", gop, "-deadline", "good", "-cpu-used", "2", "-row-mt", "1",
    ])
    encode_raw_pipe(m_frames, mw, mh, fps, m_mp4, [
        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-profile:v", "main",
        "-crf", "22", "-preset", "slow", "-g", gop, "-keyint_min", gop,
        "-sc_threshold", "0", "-bf", "0", "-movflags", "+faststart",
    ])
    encode_raw_pipe(m_frames, mw, mh, fps, m_webm, [
        "-c:v", "libvpx-vp9", "-pix_fmt", "yuv420p", "-crf", "32", "-b:v", "0",
        "-g", gop, "-deadline", "good", "-cpu-used", "2", "-row-mt", "1",
    ])

    # Posters (initial Maxi Toy + final Max Mazinger for reduced-motion)
    for name, frame in [
        ("poster-desktop-16x9", d_frames[0]),
        ("final-desktop-16x9", d_frames[-1]),
        ("poster-mobile-9x16", m_frames[0]),
        ("final-mobile-9x16", m_frames[-1]),
    ]:
        im = Image.fromarray(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
        im.save(out_dir / f"{name}.webp", quality=86)
        if name.startswith("poster-"):
            im.save(out_dir / f"{name}.jpg", quality=88)

    review_path = out_dir / "web005-keyframes-review.png"
    build_review_sheet(d_frames, m_frames, review_path)

    outputs = [
        d_mp4, d_webm, m_mp4, m_webm,
        out_dir / "poster-desktop-16x9.webp", out_dir / "poster-desktop-16x9.jpg",
        out_dir / "final-desktop-16x9.webp",
        out_dir / "poster-mobile-9x16.webp", out_dir / "poster-mobile-9x16.jpg",
        out_dir / "final-mobile-9x16.webp",
        review_path,
    ]
    manifest = {
        "version": "web-005-cinema-scroll",
        "noHunyuan": True,
        "noIncompatibleModels": True,
        "fps": fps,
        "durationSeconds": args.duration,
        "gop": int(args.gop),
        "bFrames": 0,
        "hasAudio": False,
        "segments": {"toyFrames": n_toy, "transformFrames": n_trn, "adultFrames": n_adt},
        "sources": pf_report["clips"],
        "outputs": {},
    }
    for op in outputs:
        info: dict[str, Any] = {"bytes": op.stat().st_size, "sha256": sha256_file(op)}
        if op.suffix.lower() in (".mp4", ".webm"):
            info["probe"] = probe_video(op)
        manifest["outputs"][op.name] = info
    (out_dir / "manifest-web005.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    log("=== WEB-005 COMPLETE ===")


if __name__ == "__main__":
    main()
