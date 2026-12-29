"""
FMX AI Flows — WEB-005-CPU (Cinemática Premium al Scroll — Colab CPU, Sin Hunyuan)

Modo principal (`--source-reel`):
  Edita el Reel original FMX-Navidad-2026-Evolucion.mp4 (1080x1920 @ 29.756 fps)
  en un teaser silencioso de ~9.63 s (231 frames @ 24 fps, GOP=6, -bf 0, +faststart):
    - Etapa 1 (0.00 -> 2.42 s): Maxi Juguete vivo (3.50-4.20 s saludo + 9.52-10.42 s enfoque, 0 subtítulos)
    - Etapa 2 (2.42 -> 6.33 s): Núcleo de energía y transformación real (10.42-13.52 s, 0 subtítulos)
    - Etapa 3 (6.33 -> 9.63 s): Cierre épico Max Mazinger (18.60-21.35 s, crop_bottom=0.708 -> 0 subtítulos)

Modo alternativo (`--inputs`):
  Conserva soporte para los 3 clips limpios separados (`toy_clip.mp4`, `transform_clip.mp4`, `adult_clip.mp4`).

PROHIBIDO degradar a disolvencia de PNG si falta la fuente o la transformación.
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
            "avg_frame_rate": vstream.get("avg_frame_rate", ""),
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
        "r_frame_rate": f"{fps:.3f}/1",
        "nb_frames": nf,
        "has_audio": False,
    }


def resolve_input_clip(inputs_dir: Path, role: str) -> Path | None:
    for c in (inputs_dir / f"{role}_clip.mp4", inputs_dir / f"{role}.mp4", inputs_dir / role / "clip.mp4"):
        if c.exists() and c.stat().st_size > 10_000:
            return c
    for p in sorted(inputs_dir.rglob("*.mp4")):
        low = str(p.relative_to(inputs_dir)).lower().replace("\\", "/")
        if f"{role}/clip.mp4" in low or p.stem.lower() in (f"{role}_clip", role):
            if p.stat().st_size > 10_000:
                return p
    return None


def read_frame_at(cap: cv2.VideoCapture, t_sec: float, fps: float, total: int) -> np.ndarray:
    fi = min(max(total - 1, 0), max(0, int(round(t_sec * fps))))
    cap.set(cv2.CAP_PROP_POS_FRAMES, fi)
    ok, fr = cap.read()
    if not ok:
        raise RuntimeError(f"Failed decoding frame {fi} (t={t_sec:.3f}s)")
    return fr


def read_resampled_segment(path: Path, t_start: float, t_end: float, n_frames: int) -> list[np.ndarray]:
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
    f = bgr.astype(np.float32) / 255.0
    b, g, r = f[:, :, 0], f[:, :, 1], f[:, :, 2]
    luma = 0.114 * b + 0.587 * g + 0.299 * r
    shadow_w = np.clip(1.0 - luma * 1.45, 0.0, 1.0)
    b = np.clip(b + shadow_w * (0.042 + 0.030 * energy), 0.0, 1.0)
    g = np.clip(g + shadow_w * (0.010 + 0.014 * energy), 0.0, 1.0)
    r = np.clip(r - shadow_w * 0.038, 0.0, 1.0)
    out = np.stack([b, g, r], axis=-1)
    return np.clip((out - 0.5) * 1.06 + 0.505, 0.0, 1.0)


def make_particles(count: int, seed: int = 42) -> dict[str, np.ndarray]:
    rng = np.random.default_rng(seed)
    return {
        "x": rng.uniform(0.0, 1.0, count).astype(np.float32),
        "y": rng.uniform(0.0, 1.0, count).astype(np.float32),
        "vy": rng.uniform(0.025, 0.095, count).astype(np.float32),
        "size": rng.uniform(1.6, 4.0, count).astype(np.float32),
        "phase": rng.uniform(0.0, 2.0 * math.pi, count).astype(np.float32),
        "is_cyan": (rng.random(count) > 0.38),
    }


def make_bg_grid(w: int, h: int) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    xn = xx / max(w - 1, 1)
    yn = yy / max(h - 1, 1)
    top = np.array([0.085, 0.032, 0.020], dtype=np.float32)  # BGR #050816
    mid = np.array([0.145, 0.035, 0.070], dtype=np.float32)  # BGR #120926
    bg = top[None, None, :] * (1.0 - yn[:, :, None]) + mid[None, None, :] * yn[:, :, None]
    return bg, xn, yn


def draw_particles(canvas: np.ndarray, parts: dict[str, np.ndarray], t: float, energy: float, safe: tuple[float, float, float]) -> None:
    h, w, _ = canvas.shape
    cx, rx, ry = safe
    cy = 0.48
    overlay = canvas.copy()
    alpha = 0.24 + 0.38 * energy
    for i in range(len(parts["x"])):
        px = (float(parts["x"][i]) + 0.012 * math.sin(t * 1.4 + float(parts["phase"][i]))) % 1.0
        py = (float(parts["y"][i]) - float(parts["vy"][i]) * t) % 1.0
        if ((px - cx) / max(rx, 0.05)) ** 2 + ((py - cy) / max(ry, 0.05)) ** 2 < 1.0:
            continue
        x_i = int(px * (w - 1))
        y_i = int(py * (h - 1))
        rad = max(1, int(round(float(parts["size"][i]) * (1.0 + 0.35 * energy))))
        col = (1.0, 0.85, 0.08) if bool(parts["is_cyan"][i]) else (0.93, 0.28, 0.49)
        cv2.circle(overlay, (x_i, y_i), rad, col, -1, lineType=cv2.LINE_AA)
    cv2.addWeighted(overlay, alpha, canvas, 1.0 - alpha, 0.0, dst=canvas)


def build_ellipse_mask(h: int, w: int, mode: str) -> np.ndarray:
    if mode == "none":
        return np.ones((h, w, 1), dtype=np.float32)
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    xn = (xx / max(w - 1, 1) - 0.5) / 0.49
    yn = (yy / max(h - 1, 1) - 0.50) / 0.52
    dist = np.sqrt(xn * xn + (yn * 0.86) ** 2)
    mask = np.clip((1.08 - dist) / 0.30, 0.0, 1.0)
    mask = mask * mask * (3.0 - 2.0 * mask)
    return mask[:, :, None].astype(np.float32)


def compose_desktop_frame(
    src_bgr: np.ndarray,
    bg_base: np.ndarray,
    xn: np.ndarray,
    yn: np.ndarray,
    mask_mode: str,
    parts: dict[str, np.ndarray],
    progress: float,
    energy: float,
    pulse: float,
    t_sec: float,
    crop_bottom: float = 1.0,
) -> np.ndarray:
    h, w, _ = bg_base.shape
    canvas = bg_base.copy()

    if crop_bottom < 0.999:
        sh0 = src_bgr.shape[0]
        src_bgr = src_bgr[: max(2, int(round(sh0 * crop_bottom))), :]

    # Reactive cyan/violet studio aura
    d_c = np.sqrt(((xn - 0.50) / 0.36) ** 2 + ((yn - 0.48) / 0.58) ** 2)
    aura_c = np.exp(-d_c * d_c * 1.8) * (0.14 + 0.28 * energy + 0.30 * pulse)
    d_v = np.sqrt(((xn - 0.58) / 0.42) ** 2 + ((yn - 0.55) / 0.62) ** 2)
    aura_v = np.exp(-d_v * d_v * 1.7) * (0.12 + 0.20 * energy)
    canvas[:, :, 0] += aura_c * 1.00 + aura_v * 0.90
    canvas[:, :, 1] += aura_c * 0.78 + aura_v * 0.22
    canvas[:, :, 2] += aura_c * 0.05 + aura_v * 0.54

    # Parallax tech wing lines
    shift = progress * 0.14
    for lx in (0.10, 0.18, 0.82, 0.90):
        px = int(((lx + (shift if lx > 0.5 else -shift)) % 1.0) * (w - 1))
        cv2.line(canvas, (px, int(h * 0.08)), (px, int(h * 0.92)), (0.28, 0.14, 0.08), 1, cv2.LINE_AA)

    zoom = 1.0 + 0.04 * math.sin(progress * math.pi)
    sh, sw, _ = src_bgr.shape
    target_h = int(h * zoom)
    target_w = int(round(sw * (target_h / max(sh, 1))))
    graded = color_grade_fmx(src_bgr, energy)
    resized = cv2.resize(graded, (target_w, target_h), interpolation=cv2.INTER_CUBIC)
    subj_mask = build_ellipse_mask(target_h, target_w, mask_mode)

    y0 = max(0, (target_h - h) // 2)
    crop = resized[y0 : y0 + h, :]
    mc = subj_mask[y0 : y0 + h, :]
    x0 = (w - crop.shape[1]) // 2
    sx0 = max(0, -x0)
    dx0 = max(0, x0)
    cw = min(w - dx0, crop.shape[1] - sx0)

    roi = canvas[:, dx0 : dx0 + cw]
    canvas[:, dx0 : dx0 + cw] = roi * (1.0 - mc[:, sx0 : sx0 + cw]) + crop[:, sx0 : sx0 + cw] * mc[:, sx0 : sx0 + cw]

    if pulse > 0.01:
        ring_y = int(h * (0.72 - 0.44 * min(1.0, energy)))
        beam = np.exp(-((yn - (ring_y / h)) / 0.065) ** 2) * pulse * 0.38
        canvas[:, :, 0] += beam * 1.00
        canvas[:, :, 1] += beam * 0.86
        canvas[:, :, 2] += beam * 0.12

    draw_particles(canvas, parts, t_sec, energy, safe=(0.50, 0.21, 0.38))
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
    crop_bottom: float = 1.0,
) -> np.ndarray:
    if crop_bottom < 0.999:
        sh0 = src_bgr.shape[0]
        src_bgr = src_bgr[: max(2, int(round(sh0 * crop_bottom))), :]

    sh, sw, _ = src_bgr.shape
    zoom = 1.0 + 0.03 * math.sin(progress * math.pi)
    scale = max(mw / max(sw, 1), mh / max(sh, 1)) * zoom
    nw, nh = int(round(sw * scale)), int(round(sh * scale))
    graded = color_grade_fmx(src_bgr, energy)
    resized = cv2.resize(graded, (nw, nh), interpolation=cv2.INTER_CUBIC)
    x0 = max(0, (nw - mw) // 2)
    y0 = max(0, (nh - mh) // 2)
    canvas = resized[y0 : y0 + mh, x0 : x0 + mw].copy()

    # Subtle top/bottom vignette for mobile legibility of copy & CTA
    yn = np.linspace(0.0, 1.0, mh, dtype=np.float32)[:, None, None]
    vig = np.clip(
        1.0 - 0.34 * np.maximum(0.0, (0.12 - yn) / 0.12) - 0.36 * np.maximum(0.0, (yn - 0.84) / 0.16),
        0.52, 1.0,
    )
    canvas *= vig

    if pulse > 0.01:
        beam = np.exp(-((yn[:, :, 0] - 0.50) / 0.08) ** 2) * pulse * 0.34
        canvas[:, :, 0] += beam * 1.00
        canvas[:, :, 1] += beam * 0.86
        canvas[:, :, 2] += beam * 0.12

    draw_particles(canvas, parts, t_sec, energy, safe=(0.50, 0.34, 0.36))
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


def build_review_sheet_6(d_tiles: list[np.ndarray], m_tiles: list[np.ndarray], labels: list[str], out_path: Path) -> None:
    W, H = 2400, 1240
    board = Image.new("RGB", (W, H), (7, 10, 24))
    draw = ImageDraw.Draw(board)
    try:
        tf = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 28)
        sf = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 16)
        lf = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 15)
    except Exception:
        tf = ImageFont.load_default()
        sf = ImageFont.load_default()
        lf = ImageFont.load_default()

    draw.text((24, 18), "WEB-005 — TEASER CINEMATOGRÁFICO AL SCROLL (REEL ORIGINAL SIN SUBTÍTULOS)", fill=(248, 250, 252), font=tf)
    draw.text((24, 54), "Desktop 16:9 (arriba) & Móvil 9:16 (abajo) · 9.63 s @ 24 fps · 0 audio · 0 textos navideños · 0 Hunyuan", fill=(148, 163, 184), font=sf)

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

    board.save(out_path, quality=92)
    log(f"OK review sheet -> {out_path}")


def main() -> None:
    configure_stdio()
    p = argparse.ArgumentParser(description="FMX WEB-005-CPU Scroll Cinema Pipeline (no Hunyuan, no GPU required)")
    p.add_argument("--source-reel", default="")
    p.add_argument("--inputs", default="/content/web005_inputs")
    p.add_argument("--out", default="/content/web005_out")
    p.add_argument("--fps", type=int, default=24)
    p.add_argument("--desktop-size", default="1280x720")
    p.add_argument("--mobile-size", default="720x1280")
    p.add_argument("--gop", type=int, default=6)
    p.add_argument("--act1a-trim", default="3.50:4.20")
    p.add_argument("--act1b-trim", default="9.52:10.42")
    p.add_argument("--act2-trim", default="10.42:13.52")
    p.add_argument("--act3-trim", default="18.60:21.35")
    p.add_argument("--act3-crop-bottom", type=float, default=0.708)
    p.add_argument("--subject-mask", choices=["ellipse", "none"], default="ellipse")
    p.add_argument("--preflight-only", action="store_true")
    p.add_argument("--preview-keyframes-only", action="store_true")
    p.add_argument("--skip-webm", action="store_true")
    args = p.parse_args()

    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    dw, dh = parse_size(args.desktop_size)
    mw, mh = parse_size(args.mobile_size)

    # Resolve source mode: single Reel MP4 (primary) vs 3 separated clips (fallback)
    reel_path = Path(args.source_reel) if args.source_reel else None
    use_reel = reel_path is not None and reel_path.exists()

    if not use_reel:
        inputs_dir = Path(args.inputs)
        cand_reel = inputs_dir / "FMX-Navidad-2026-Evolucion.mp4"
        if cand_reel.exists() and cand_reel.stat().st_size > 1_000_000:
            reel_path = cand_reel
            use_reel = True

    t1a = parse_trim(args.act1a_trim)
    t1b = parse_trim(args.act1b_trim)
    t2 = parse_trim(args.act2_trim)
    t3 = parse_trim(args.act3_trim)
    crop3 = float(args.act3_crop_bottom)

    if use_reel:
        assert reel_path is not None
        meta = probe_video(reel_path)
        meta["sha256"] = sha256_file(reel_path)
        log(f"OK source reel: {reel_path.name} ({meta['width']}x{meta['height']}, {meta['duration']}s, {meta['bytes']:,d} B)")
        sources_report = {"mode": "source-reel", "reel": meta}
    else:
        inputs_dir = Path(args.inputs)
        found: dict[str, Path] = {}
        missing = []
        for role in ("toy", "transform", "adult"):
            c = resolve_input_clip(inputs_dir, role)
            if c is None:
                missing.append(f"{role}_clip.mp4")
            else:
                found[role] = c
        if missing:
            rep = {"mode": "missing", "missing": missing, "checked_reel": str(args.source_reel)}
            (out_dir / "preflight-web005.json").write_text(json.dumps(rep, indent=2), encoding="utf-8")
            raise FileNotFoundError(f"Missing FMX-Navidad-2026-Evolucion.mp4 or separate clips {missing}. Never degrading to PNG crossfade.")
        sources_report = {"mode": "three-clips", "clips": {k: {**probe_video(v), "sha256": sha256_file(v)} for k, v in found.items()}}

    if args.preflight_only:
        rep = {
            **sources_report,
            "ffmpeg": shutil.which("ffmpeg"),
            "ffprobe": shutil.which("ffprobe"),
            "cv2": cv2.__version__,
            "act3_crop_bottom": crop3,
        }
        (out_dir / "preflight-web005.json").write_text(json.dumps(rep, indent=2), encoding="utf-8")
        log("PREFLIGHT PASSED.")
        return

    bg_base, xn, yn = make_bg_grid(dw, dh)
    parts_d = make_particles(40, seed=2025)
    parts_m = make_particles(24, seed=2026)

    if args.preview_keyframes_only:
        if not use_reel or reel_path is None:
            raise RuntimeError("--preview-keyframes-only requires --source-reel.")
        cap = cv2.VideoCapture(str(reel_path))
        rfps = float(cap.get(cv2.CAP_PROP_FPS) or 29.756)
        rtot = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
        marks = [
            (t1a[0] + 0.05, 0.00, 0.08, 0.0, 1.0, "0% · MAXI SALUDO"),
            (t1b[0] + 0.45, 0.18, 0.22, 0.0, 1.0, "20% · ACTIVACIÓN"),
            (t2[0] + 0.70, 0.36, 0.92, 0.15, 1.0, "40% · NÚCLEO ENERGÍA"),
            (t2[0] + 1.90, 0.54, 0.96, 0.0, 1.0, "58% · TRANSFORMACIÓN"),
            (t3[0] + 0.10, 0.72, 0.22, 0.10, crop3, "72% · REVEAL MAZINGER"),
            (t3[1] - 0.12, 1.00, 0.05, 0.0, crop3, "100% · CIERRE HEROICO"),
        ]
        d_tiles, m_tiles, labels = [], [], []
        for t_s, prog, eng, pls, cb, lbl in marks:
            fr = read_frame_at(cap, t_s, rfps, rtot)
            d_tiles.append(compose_desktop_frame(fr, bg_base, xn, yn, args.subject_mask, parts_d, prog, eng, pls, t_s, crop_bottom=cb))
            m_tiles.append(compose_mobile_frame(fr, parts_m, prog, eng, pls, t_s, mw, mh, crop_bottom=cb))
            labels.append(lbl)
        cap.release()
        out_sheet = out_dir / "web005-keyframes-review.png"
        build_review_sheet_6(d_tiles, m_tiles, labels, out_sheet)
        log("PREVIEW KEYFRAMES COMPLETE (no video encoded).")
        return

    if not shutil.which("ffmpeg") or not shutil.which("ffprobe"):
        raise RuntimeError("ffmpeg and ffprobe are required for video export.")

    fps = int(args.fps)
    if use_reel and reel_path is not None:
        n1a = max(1, int(round((t1a[1] - t1a[0]) * fps))) + 7   # slight breath on wave
        n1b = max(1, int(round((t1b[1] - t1b[0]) * fps))) + 12  # build-up before core glow
        n2 = max(1, int(round((t2[1] - t2[0]) * fps))) + 20     # hero transformation (~3.92s)
        n3 = max(1, int(round((t3[1] - t3[0]) * fps))) + 13     # heroic Mazinger hold (~3.29s)
        log(f"Segments @ {fps}fps -> act1a={n1a}, act1b={n1b}, act2={n2}, act3={n3} (total={n1a+n1b+n2+n3}, {(n1a+n1b+n2+n3)/fps:.2f}s)")
        s1a = read_resampled_segment(reel_path, t1a[0], t1a[1], n1a)
        s1b = read_resampled_segment(reel_path, t1b[0], t1b[1], n1b)
        s2 = read_resampled_segment(reel_path, t2[0], t2[1], n2)
        s3 = read_resampled_segment(reel_path, t3[0], t3[1], n3)

        # Smooth 5-frame crossfade only between 1A and 1B (same toy mascot)
        xf = min(5, len(s1a) // 3, len(s1b) // 3)
        for k in range(xf):
            a = (k + 1) / float(xf + 1)
            s1b[k] = cv2.addWeighted(s1a[len(s1a) - xf + k], 1.0 - a, s1b[k], a, 0.0)
        s1a = s1a[:-xf]

        seq_items: list[tuple[np.ndarray, float]] = (
            [(fr, 1.0) for fr in s1a]
            + [(fr, 1.0) for fr in s1b]
            + [(fr, 1.0) for fr in s2]
            + [(fr, crop3) for fr in s3]
        )
        cut1 = len(s1a) + len(s1b)
        cut2 = cut1 + len(s2)
        seg_counts = {"act1aFrames": len(s1a), "act1bFrames": len(s1b), "act2Frames": len(s2), "act3Frames": len(s3)}
    else:
        n1 = int(round(2.8 * fps))
        n2 = int(round(4.6 * fps))
        n3 = int(round(2.6 * fps))
        s1 = read_resampled_segment(found["toy"], 0.0, 2.8, n1)
        s2 = read_resampled_segment(found["transform"], 0.0, 4.6, n2)
        s3 = read_resampled_segment(found["adult"], 0.0, 2.6, n3)
        seq_items = [(fr, 1.0) for fr in (s1 + s2 + s3)]
        cut1, cut2 = len(s1), len(s1) + len(s2)
        seg_counts = {"toyFrames": len(s1), "transformFrames": len(s2), "adultFrames": len(s3)}

    total_frames = len(seq_items)
    d_frames: list[np.ndarray] = []
    m_frames: list[np.ndarray] = []
    for i, (src, cb) in enumerate(seq_items):
        prog = i / max(total_frames - 1, 1)
        t_sec = i / float(fps)
        if i < cut1:
            energy = 0.22 * (i / max(cut1, 1))
        elif i < cut2:
            energy = 0.25 + 0.75 * math.sin(((i - cut1) / max(cut2 - cut1, 1)) * math.pi)
        else:
            energy = 0.18 * (1.0 - (i - cut2) / max(total_frames - cut2, 1))
        pulse = float(math.exp(-((i - cut2) / 3.0) ** 2)) if abs(i - cut2) < 9 else 0.0
        d_frames.append(compose_desktop_frame(src, bg_base, xn, yn, args.subject_mask, parts_d, prog, energy, pulse, t_sec, crop_bottom=cb))
        m_frames.append(compose_mobile_frame(src, parts_m, prog, energy, pulse, t_sec, mw, mh, crop_bottom=cb))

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
        (min(total_frames - 1, cut2 + 4), "72% · REVEAL MAZINGER"),
        (total_frames - 1, "100% · CIERRE HEROICO"),
    ]
    review_path = out_dir / "web005-keyframes-review.png"
    build_review_sheet_6([d_frames[i] for i, _ in pick], [m_frames[i] for i, _ in pick], [l for _, l in pick], review_path)
    outputs.append(review_path)

    manifest = {
        "version": "web-005-cpu-reel-edit",
        "noHunyuan": True,
        "noGpuRequired": True,
        "fps": fps,
        "totalFrames": total_frames,
        "durationSeconds": round(total_frames / float(fps), 3),
        "gop": int(args.gop),
        "bFrames": 0,
        "hasAudio": False,
        "act3CropBottom": crop3,
        "segments": seg_counts,
        "sources": sources_report,
        "outputs": {},
    }
    for op in outputs:
        info: dict[str, Any] = {"bytes": op.stat().st_size, "sha256": sha256_file(op)}
        if op.suffix.lower() in (".mp4", ".webm"):
            info["probe"] = probe_video(op)
        manifest["outputs"][op.name] = info
    (out_dir / "manifest-web005.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    log("=== WEB-005-CPU COMPLETE ===")


if __name__ == "__main__":
    main()
