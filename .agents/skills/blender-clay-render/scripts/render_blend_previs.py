#!/usr/bin/env python3
"""
Headless Blender 5.x Whitebox Previsualization Runner (render_blend_previs.py).

Modes:
  1. Build & render from a Python bpy scene script:
     render_blend_previs.py --script build_scene.py --out-dir ./clay-previs/my-shot --name my_shot
  2. Re-render an existing user-edited .blend file:
     render_blend_previs.py --blend ./clay-previs/my-shot/my_shot.blend --out-mp4 ./clay-previs/my-shot/my_shot_v2.mp4

Outputs:
  - Editable .blend file (when --script is used)
  - H.264 yuv420p MP4 (+faststart) encoded via ffmpeg
  - Timestamped multi-frame QA Contact Sheet PNG for visual review
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from PIL import Image, ImageDraw

BLENDER_BIN = os.environ.get("BLENDER_BIN", "/Applications/Blender.app/Contents/MacOS/Blender")
FFMPEG_BIN = shutil.which("ffmpeg") or "/opt/homebrew/bin/ffmpeg"
FFPROBE_BIN = shutil.which("ffprobe") or "/opt/homebrew/bin/ffprobe"
SKILL_SCRIPTS_DIR = Path(__file__).resolve().parent


def build_contact_sheet(frame_paths: list[Path], fps: float, out_path: Path, max_cells: int = 12) -> None:
    if not frame_paths:
        return
    total = len(frame_paths)
    count = min(max_cells, total)
    indices = [int(round(i * (total - 1) / max(1, count - 1))) for i in range(count)]
    picked = [(idx, frame_paths[idx]) for idx in indices]

    sample_im = Image.open(picked[0][1])
    sw, sh = sample_im.size
    portrait = sh > sw
    cols = 4 if count >= 8 else max(1, count)
    rows = (count + cols - 1) // cols
    tw, th = (270, 480) if portrait else (480, 270)
    if abs((sw / max(1, sh)) - (tw / th)) > 0.2:
        th = int(round(tw * (sh / max(1, sw))))

    sheet = Image.new("RGB", (cols * tw, rows * th), (18, 22, 30))
    draw = ImageDraw.Draw(sheet)
    for cell_i, (frame_idx, fpath) in enumerate(picked):
        im = Image.open(fpath).convert("RGB").resize((tw, th), Image.Resampling.LANCZOS)
        r, c = divmod(cell_i, cols)
        x0, y0 = c * tw, r * th
        sheet.paste(im, (x0, y0))
        t_sec = frame_idx / max(1.0, fps)
        label = f"f{frame_idx + 1:03d} | {t_sec:5.2f}s"
        draw.rectangle([x0 + 6, y0 + 6, x0 + 126, y0 + 26], fill=(12, 16, 24))
        draw.text((x0 + 12, y0 + 10), label, fill=(242, 247, 255))

    out_path.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out_path, "PNG")


def run_blender_build_and_render(
    script_path: Path | None,
    blend_path: Path,
    frames_dir: Path,
    engine_override: str | None,
) -> dict:
    frames_dir.mkdir(parents=True, exist_ok=True)
    meta_json = frames_dir / "_render_meta.json"

    driver_code = f"""
import json, os, sys, bpy
sys.path.insert(0, {str(SKILL_SCRIPTS_DIR)!r})

script_path = {str(script_path) if script_path else None!r}
blend_path = {str(blend_path)!r}
frames_dir = {str(frames_dir)!r}
engine_override = {engine_override!r}
meta_json = {str(meta_json)!r}

if script_path:
    import runpy
    sys.path.insert(0, os.path.dirname(os.path.abspath(script_path)))
    runpy.run_path(script_path, run_name="__main__")
    os.makedirs(os.path.dirname(os.path.abspath(blend_path)), exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=blend_path)
else:
    bpy.ops.wm.open_mainfile(filepath=blend_path)

s = bpy.context.scene
if engine_override:
    s.render.engine = engine_override
s.render.image_settings.file_format = "PNG"
s.render.image_settings.color_mode = "RGB"
s.render.filepath = os.path.join(frames_dir, "frame_")
bpy.ops.render.render(animation=True)

meta = {{
    "width": s.render.resolution_x,
    "height": s.render.resolution_y,
    "fps": s.render.fps,
    "frame_start": s.frame_start,
    "frame_end": s.frame_end,
    "engine": s.render.engine,
}}
with open(meta_json, "w", encoding="utf-8") as f:
    json.dump(meta, f)
"""
    driver_file = frames_dir / "_driver.py"
    driver_file.write_text(driver_code, encoding="utf-8")

    cmd = [BLENDER_BIN, "-b", "--factory-startup", "-P", str(driver_file)]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0 or not meta_json.exists():
        print("Blender render failed!", file=sys.stderr)
        print(proc.stdout[-2000:], file=sys.stderr)
        print(proc.stderr[-2000:], file=sys.stderr)
        sys.exit(proc.returncode or 1)
    return json.loads(meta_json.read_text(encoding="utf-8"))


def encode_mp4(frames_dir: Path, fps: int, out_mp4: Path) -> None:
    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        FFMPEG_BIN, "-y",
        "-framerate", str(fps),
        "-start_number", "1",
        "-i", str(frames_dir / "frame_%04d.png"),
        "-c:v", "libx264",
        "-preset", "medium",
        "-crf", "18",
        "-pix_fmt", "yuv420p",
        "-movflags", "+faststart",
        str(out_mp4),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0:
        print("FFmpeg encode failed:\n" + proc.stderr[-1500:], file=sys.stderr)
        sys.exit(proc.returncode)


def main() -> None:
    parser = argparse.ArgumentParser(description="Build & render Blender 5.x whitebox previs (.blend + .mp4 + contact sheet)")
    parser.add_argument("--script", type=Path, default=None, help="Path to bpy scene builder script")
    parser.add_argument("--blend", type=Path, default=None, help="Existing .blend file to re-render")
    parser.add_argument("--out-dir", type=Path, default=None, help="Output directory (used with --script)")
    parser.add_argument("--name", type=str, default="clay_previs", help="Base output filename (used with --script)")
    parser.add_argument("--out-mp4", type=Path, default=None, help="Explicit output MP4 path")
    parser.add_argument("--contact-sheet", type=Path, default=None, help="Explicit output contact sheet PNG path")
    parser.add_argument("--engine", type=str, default=None, choices=["BLENDER_EEVEE", "BLENDER_WORKBENCH", "CYCLES"])
    parser.add_argument("--cells", type=int, default=12, help="Number of frames on review contact sheet (default 12)")
    parser.add_argument("--keep-frames", action="store_true", help="Keep intermediate PNG frame sequence")
    args = parser.parse_args()

    if not args.script and not args.blend:
        parser.error("Must specify either --script or --blend")
    if not Path(BLENDER_BIN).exists():
        print(f"Blender binary not found at {BLENDER_BIN}", file=sys.stderr)
        sys.exit(1)

    if args.script:
        out_dir = (args.out_dir or args.script.resolve().parent).resolve()
        out_dir.mkdir(parents=True, exist_ok=True)
        blend_path = args.blend.resolve() if args.blend else (out_dir / f"{args.name}.blend")
        out_mp4 = args.out_mp4.resolve() if args.out_mp4 else (out_dir / f"{args.name}.mp4")
        sheet_path = args.contact_sheet.resolve() if args.contact_sheet else (out_dir / f"{args.name}_contact_sheet.png")
    else:
        blend_path = args.blend.resolve()
        out_mp4 = args.out_mp4.resolve() if args.out_mp4 else blend_path.with_suffix(".mp4")
        sheet_path = args.contact_sheet.resolve() if args.contact_sheet else blend_path.with_name(f"{blend_path.stem}_contact_sheet.png")

    tmp_frames = Path(tempfile.mkdtemp(prefix="blender_clay_frames_"))
    try:
        meta = run_blender_build_and_render(
            args.script.resolve() if args.script else None,
            blend_path,
            tmp_frames,
            args.engine,
        )
        frame_files = sorted(tmp_frames.glob("frame_*.png"))
        if not frame_files:
            print("No rendered PNG frames found!", file=sys.stderr)
            sys.exit(1)
        encode_mp4(tmp_frames, int(meta["fps"]), out_mp4)
        build_contact_sheet(frame_files, float(meta["fps"]), sheet_path, max_cells=int(args.cells))

        result = {
            "ok": True,
            "blend_path": str(blend_path),
            "mp4_path": str(out_mp4),
            "contact_sheet_path": str(sheet_path),
            "width": meta["width"],
            "height": meta["height"],
            "fps": meta["fps"],
            "frames": len(frame_files),
            "duration_sec": round(len(frame_files) / max(1, int(meta["fps"])), 3),
            "engine": meta["engine"],
        }
        print(json.dumps(result, ensure_ascii=False, indent=2))
    finally:
        if not args.keep_frames:
            shutil.rmtree(tmp_frames, ignore_errors=True)
        else:
            print(f"Frames kept at: {tmp_frames}", file=sys.stderr)


if __name__ == "__main__":
    main()
