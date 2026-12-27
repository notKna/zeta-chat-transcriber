#!/usr/bin/env python3
"""Extract unique chat frames from a Zeta screen recording video.

Features:
- Diff-based deduplication restricted to the central chat area, masking out
  the top status bar/header, bottom input bar, and right scrollbar.
- Optional high-fps range re-extraction (--start / --end / --fps) for fast
  scrolling segments.
- Optional overlapping vertical split (--split-vertical) for tall mobile
  recordings where full-height frames are too small to read reliably.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path


def _require_deps():
    missing = []
    try:
        import cv2  # noqa: F401
    except ImportError:
        missing.append("opencv-python")
    try:
        import numpy  # noqa: F401
    except ImportError:
        missing.append("numpy")
    if missing:
        pkgs = " ".join(missing)
        sys.stderr.write(
            f"Error: missing required packages ({pkgs}). "
            f"Install with: pip install {pkgs}\n"
        )
        sys.exit(1)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Extract diff-filtered chat frames from a screen recording."
    )
    parser.add_argument("video", type=Path, help="Input video file path.")
    parser.add_argument(
        "-o",
        "--out-dir",
        type=Path,
        default=Path("./work/frames"),
        help="Output directory for extracted PNG frames (default: ./work/frames).",
    )
    parser.add_argument(
        "--top-mask",
        type=float,
        default=0.12,
        help="Top fraction of frame height to exclude from diffing (default: 0.12).",
    )
    parser.add_argument(
        "--bottom-mask",
        type=float,
        default=0.12,
        help="Bottom fraction of frame height to exclude from diffing (default: 0.12).",
    )
    parser.add_argument(
        "--right-mask",
        type=float,
        default=0.05,
        help="Right fraction of frame width to exclude (scrollbar, default: 0.05).",
    )
    parser.add_argument(
        "--left-mask",
        type=float,
        default=0.0,
        help="Left fraction of frame width to exclude (default: 0.0).",
    )
    parser.add_argument(
        "--threshold",
        type=float,
        default=4.5,
        help=(
            "Mean absolute grayscale pixel diff threshold (0-255) to keep a frame "
            "(default: 4.5). Lower values keep more frames."
        ),
    )
    parser.add_argument(
        "--min-gap",
        type=float,
        default=0.2,
        help="Minimum seconds between kept frames in diff mode (default: 0.2).",
    )
    parser.add_argument(
        "--sample-fps",
        type=float,
        default=5.0,
        help="Sampling rate (fps) for diff scanning (default: 5.0).",
    )
    parser.add_argument(
        "--start",
        type=float,
        default=0.0,
        help="Start time in seconds (default: 0.0).",
    )
    parser.add_argument(
        "--end",
        type=float,
        default=None,
        help="End time in seconds (default: end of video).",
    )
    parser.add_argument(
        "--fps",
        type=float,
        default=None,
        help=(
            "Fixed extraction rate (fps) without diff filtering. "
            "Use with --start/--end for fast-scrolling segments."
        ),
    )
    parser.add_argument(
        "--all-frames",
        action="store_true",
        help="Keep every frame in the [--start, --end] range without diff filtering.",
    )
    parser.add_argument(
        "--split-vertical",
        action="store_true",
        help="Also save overlapping top/bottom crops (*_top.png, *_bot.png).",
    )
    parser.add_argument(
        "--overlap",
        type=float,
        default=0.12,
        help="Vertical overlap ratio when using --split-vertical (default: 0.12).",
    )
    parser.add_argument(
        "--prefix",
        type=str,
        default="frame",
        help="Output filename prefix (default: frame).",
    )
    return parser.parse_args()


def validate_ratios(args: argparse.Namespace) -> None:
    for name in ("top_mask", "bottom_mask", "left_mask", "right_mask", "overlap"):
        val = getattr(args, name)
        if not (0.0 <= val < 0.5):
            sys.stderr.write(f"Error: --{name.replace('_', '-')} must be in [0.0, 0.5).\n")
            sys.exit(2)
    if args.top_mask + args.bottom_mask >= 0.95:
        sys.stderr.write("Error: top_mask + bottom_mask leaves no central region.\n")
        sys.exit(2)
    if args.left_mask + args.right_mask >= 0.95:
        sys.stderr.write("Error: left_mask + right_mask leaves no central region.\n")
        sys.exit(2)
    if args.start < 0:
        sys.stderr.write("Error: --start must be >= 0.\n")
        sys.exit(2)
    if args.end is not None and args.end <= args.start:
        sys.stderr.write("Error: --end must be greater than --start.\n")
        sys.exit(2)


def crop_roi(frame, top_mask: float, bottom_mask: float, left_mask: float, right_mask: float):
    h, w = frame.shape[:2]
    y1 = int(h * top_mask)
    y2 = int(h * (1.0 - bottom_mask))
    x1 = int(w * left_mask)
    x2 = int(w * (1.0 - right_mask))
    return frame[y1:y2, x1:x2]


def save_png(cv2, out_path: Path, image) -> None:
    """Write a PNG image safely even when out_path contains non-ASCII characters (Windows)."""
    ok, encoded = cv2.imencode(".png", image)
    if not ok:
        raise RuntimeError(f"Failed to encode PNG image: {out_path}")
    out_path.write_bytes(encoded.tobytes())


def save_vertical_splits(cv2, frame, base_path: Path, overlap: float) -> list[str]:
    h = frame.shape[0]
    mid = h // 2
    ov = int(h * overlap / 2)
    top_crop = frame[0 : min(h, mid + ov), :]
    bot_crop = frame[max(0, mid - ov) : h, :]
    top_path = base_path.with_name(f"{base_path.stem}_top{base_path.suffix}")
    bot_path = base_path.with_name(f"{base_path.stem}_bot{base_path.suffix}")
    save_png(cv2, top_path, top_crop)
    save_png(cv2, bot_path, bot_crop)
    return [top_path.name, bot_path.name]


def format_ts(seconds: float) -> str:
    mins, secs = divmod(max(0.0, seconds), 60.0)
    return f"{int(mins):02d}m{secs:05.2f}s"


def main() -> int:
    args = parse_args()
    validate_ratios(args)
    _require_deps()

    import cv2
    import numpy as np

    if not args.video.is_file():
        sys.stderr.write(f"Error: video file not found: {args.video}\n")
        return 1

    cap = cv2.VideoCapture(str(args.video))
    if not cap.isOpened():
        sys.stderr.write(f"Error: failed to open video: {args.video}\n")
        return 1

    native_fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
    total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    duration = total_frames / native_fps if total_frames > 0 else 0.0

    start_sec = args.start
    end_sec = min(args.end, duration) if (args.end is not None and duration > 0) else (args.end or duration)
    if duration > 0 and start_sec >= duration:
        sys.stderr.write(f"Error: --start ({start_sec}s) exceeds video duration ({duration:.2f}s).\n")
        cap.release()
        return 1

    args.out_dir.mkdir(parents=True, exist_ok=True)

    fixed_mode = args.all_frames or (args.fps is not None)
    if args.all_frames:
        step = 1
    elif args.fps is not None:
        step = max(1, int(round(native_fps / max(args.fps, 0.1))))
    else:
        step = max(1, int(round(native_fps / max(args.sample_fps, 0.1))))

    # Seek slightly before start_sec to tolerate keyframe/VFR seek inaccuracies on mobile recordings.
    frame_idx = 0
    if start_sec > 0:
        seek_sec = max(0.0, start_sec - 2.0)
        if seek_sec > 0:
            cap.set(cv2.CAP_PROP_POS_MSEC, seek_sec * 1000.0)
            pos_frame = int(round(cap.get(cv2.CAP_PROP_POS_FRAMES)))
            frame_idx = max(0, pos_frame)

    prev_gray = None
    last_kept_ts = -1e9
    last_ts = -1.0
    in_range_idx = 0
    kept_records = []

    while True:
        ok, frame = cap.read()
        if not ok:
            break

        pos_msec = cap.get(cv2.CAP_PROP_POS_MSEC)
        if pos_msec > 0 and (last_ts < 0 or pos_msec / 1000.0 >= last_ts):
            ts = pos_msec / 1000.0
        else:
            ts = frame_idx / native_fps
        last_ts = ts

        if ts < start_sec:
            frame_idx += 1
            continue
        if end_sec > 0 and ts > end_sec:
            break

        should_inspect = (in_range_idx % step) == 0
        in_range_idx += 1
        if not should_inspect:
            frame_idx += 1
            continue

        keep = False
        diff_score = 0.0

        if fixed_mode:
            keep = True
        else:
            roi = crop_roi(frame, args.top_mask, args.bottom_mask, args.left_mask, args.right_mask)
            gray = cv2.cvtColor(roi, cv2.COLOR_BGR2GRAY)
            # Light blur suppresses video compression noise without hiding text motion.
            gray = cv2.GaussianBlur(gray, (5, 5), 0)
            if prev_gray is None:
                keep = True
            else:
                diff_score = float(np.mean(cv2.absdiff(gray, prev_gray)))
                if diff_score >= args.threshold and (ts - last_kept_ts) >= args.min_gap:
                    keep = True
            if keep:
                prev_gray = gray

        if keep:
            idx_num = len(kept_records) + 1
            filename = f"{args.prefix}_{idx_num:04d}_{format_ts(ts)}.png"
            out_path = args.out_dir / filename
            save_png(cv2, out_path, frame)
            record = {
                "index": idx_num,
                "file": filename,
                "timestamp_sec": round(ts, 3),
                "frame_index": frame_idx,
                "diff_score": round(diff_score, 3),
            }
            if args.split_vertical:
                record["splits"] = save_vertical_splits(cv2, frame, out_path, args.overlap)
            kept_records.append(record)
            last_kept_ts = ts

        frame_idx += 1

    cap.release()

    manifest = {
        "video": str(args.video),
        "width": width,
        "height": height,
        "native_fps": round(native_fps, 3),
        "duration_sec": round(duration, 3),
        "mode": "all_frames" if args.all_frames else ("fixed_fps" if args.fps else "diff"),
        "range_sec": [round(start_sec, 3), round(end_sec, 3)],
        "masks": {
            "top": args.top_mask,
            "bottom": args.bottom_mask,
            "left": args.left_mask,
            "right": args.right_mask,
        },
        "threshold": args.threshold if not fixed_mode else None,
        "extracted_count": len(kept_records),
        "frames": kept_records,
    }
    manifest_path = args.out_dir / f"{args.prefix}_manifest.json"
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")

    print(
        f"Video: {width}x{height}, {native_fps:.2f} fps, {duration:.2f}s | "
        f"Extracted: {len(kept_records)} frames -> {args.out_dir}"
    )
    print(f"Manifest: {manifest_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
