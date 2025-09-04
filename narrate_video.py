#!/usr/bin/env python3
"""
narrate_video.py — Generate AI voiceover from a time-coded script with OpenAI TTS
and overlay it onto a video using ffmpeg.

Requirements:
  - ffmpeg on PATH
  - pip install openai python-dotenv
  - OPENAI_API_KEY in your environment or .env

Usage:
  python narrate_video.py --video input.mp4 --script cues.txt --out output_with_vo.mp4

Cues format (UTF-8), one segment per line:
  [HH:MM:SS.mmm–HH:MM:SS.mmm] Your narration text...
  [HH:MM:SS.mmm–HH:MM:SS.mmm,1.2] Your narration text with custom speed...
  (You can use an en dash – or a hyphen - between timestamps.)
  (Optional speed parameter: 1.0=normal, 0.9=90%, 1.2=120%, etc.)
"""

import argparse
import os
import re
import shlex
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import List, Tuple

# ---------- Cue parsing ----------
CUE_PATTERN = re.compile(
    r"^\s*\[(?P<start>[\d:\.]+)\s*[–\-]\s*(?P<end>[\d:\.]+)(?:,\s*(?P<speed>[\d\.]+))?\]\s*(?P<text>.+?)\s*$"
)

@dataclass
class Segment:
    start_ms: int
    end_ms: int
    text: str
    outfile: Path
    speed: float = 1.0

def parse_time_to_ms(t: str) -> int:
    t = t.strip()
    parts = t.split(":")
    if len(parts) == 1:
        return int(round(float(parts[0]) * 1000))
    if len(parts) == 2:
        m = int(parts[0]); s = float(parts[1])
        return m * 60_000 + int(round(s * 1000))
    if len(parts) == 3:
        h = int(parts[0]); m = int(parts[1]); s = float(parts[2])
        return h * 3_600_000 + m * 60_000 + int(round(s * 1000))
    raise ValueError(f"Unrecognized time: {t}")

def parse_script(path: Path) -> List[Tuple[int, int, str, float]]:
    out: List[Tuple[int, int, str, float]] = []
    with path.open("r", encoding="utf-8") as f:
        for i, line in enumerate(f, 1):
            line = line.rstrip("\n")
            if not line.strip() or line.lstrip().startswith("#"):
                continue
            m = CUE_PATTERN.match(line)
            if not m:
                raise ValueError(f"Line {i} invalid cue: {line}")
            start = parse_time_to_ms(m.group("start"))
            end = parse_time_to_ms(m.group("end"))
            if end <= start:
                raise ValueError(f"Line {i} end <= start: {line}")
            text = m.group("text").strip()
            speed_str = m.group("speed")
            speed = float(speed_str) if speed_str else 1.0
            if speed <= 0:
                raise ValueError(f"Line {i} speed must be positive: {line}")
            out.append((start, end, text, speed))
    return out

def check_ffmpeg():
    try:
        subprocess.run(["ffmpeg", "-version"], stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=True)
    except Exception:
        print("ERROR: ffmpeg not found on PATH.", file=sys.stderr)
        sys.exit(1)

# ---------- OpenAI TTS ----------
def synth_openai(text: str, out_path: Path, model: str, voice: str, fmt: str, speed: float = 1.0):
    try:
        from dotenv import load_dotenv
        load_dotenv()
    except Exception:
        pass

    try:
        from openai import OpenAI
    except Exception:
        print("ERROR: Missing openai package. pip install openai python-dotenv", file=sys.stderr)
        sys.exit(1)

    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        print("ERROR: OPENAI_API_KEY not set.", file=sys.stderr)
        sys.exit(1)

    client = OpenAI(api_key=api_key)
    chosen_format = "wav" if fmt.lower() == "wav" else "mp3"

    try:
        resp = client.audio.speech.create(
            model=model, voice=voice, input=text, response_format=chosen_format, speed=speed
        )
        content = getattr(resp, "content", None) or getattr(resp, "data", None) or resp
        if not isinstance(content, (bytes, bytearray)):
            raise RuntimeError("Unexpected OpenAI TTS response format.")
        out_path.write_bytes(content)
    except Exception:
        with client.audio.speech.with_streaming_response.create(
            model=model, voice=voice, input=text, response_format=chosen_format, speed=speed
        ) as r:
            r.stream_to_file(out_path)

# ---------- ffmpeg mixing ----------
def build_filter_complex(audio_paths: List[Path], starts_ms: List[int]) -> str:
    parts = []
    labels = []
    for idx, (ap, start) in enumerate(zip(audio_paths, starts_ms), start=1):
        in_label = f"[{idx}:a]"
        out_label = f"[a{idx}]"
        parts.append(f"{in_label}adelay={start}|{start}{out_label}")
        labels.append(out_label)
    parts.append(f"{''.join(labels)}amix=inputs={len(audio_paths)}:normalize=0[aout]")
    return "; ".join(parts)

def main():
    ap = argparse.ArgumentParser(description="AI voiceover from time-coded script using OpenAI TTS + ffmpeg overlay.")
    ap.add_argument("--video", required=True, help="Input video path")
    ap.add_argument("--script", required=True, help="Time-coded script path (UTF-8)")
    ap.add_argument("--out", default="output_with_vo.mp4", help="Output video with voiceover")
    ap.add_argument("--voice", default="alloy", help="OpenAI voice (e.g., alloy, echo, fable, onyx, nova, shimmer)")
    ap.add_argument("--model", default="gpt-4o-mini-tts", help="OpenAI TTS model")
    ap.add_argument("--format", default="wav", choices=["wav","mp3"], help="Segment format (WAV recommended)")
    ap.add_argument("--speed", default="1.0", type=float, help="Speech speed multiplier (0.5=slow, 1.0=normal, 2.0=fast)")
    ap.add_argument("--rate", default="44100", help="Final audio sample rate (Hz)")
    ap.add_argument("--keep-temp", action="store_true", help="Keep temp segment files for debugging")
    args = ap.parse_args()

    check_ffmpeg()

    vid = Path(args.video).expanduser().resolve()
    cue_file = Path(args.script).expanduser().resolve()
    if not vid.exists():
        print(f"ERROR: video not found: {vid}", file=sys.stderr); sys.exit(1)
    if not cue_file.exists():
        print(f"ERROR: script not found: {cue_file}", file=sys.stderr); sys.exit(1)

    cues = parse_script(cue_file)
    if not cues:
        print("ERROR: script has no cues.", file=sys.stderr); sys.exit(1)

    tmpdir_obj = tempfile.TemporaryDirectory(prefix="vo_build_")
    tmpdir = Path(tmpdir_obj.name)

    segments: List[Segment] = []
    for i, (start_ms, end_ms, text, segment_speed) in enumerate(cues, 1):
        out_path = tmpdir / f"seg_{i:03d}.{args.format}"
        # Use segment-specific speed if provided, otherwise use global speed
        effective_speed = segment_speed if segment_speed != 1.0 else args.speed
        print(f"[TTS] {i}/{len(cues)} {text[:70]}{'...' if len(text)>70 else ''} (speed: {effective_speed})")
        synth_openai(text, out_path, model=args.model, voice=args.voice, fmt=args.format, speed=effective_speed)
        segments.append(Segment(start_ms, end_ms, text, out_path, segment_speed))

    # Build ffmpeg command
    ff_args = ["ffmpeg", "-y", "-i", str(vid)]
    starts_ms = []
    audio_paths = []
    for seg in segments:
        ff_args += ["-i", str(seg.outfile)]
        audio_paths.append(seg.outfile)
        starts_ms.append(seg.start_ms)

    filter_complex = build_filter_complex(audio_paths, starts_ms)
    ff_args += [
        "-filter_complex", filter_complex,
        "-map", "0:v:0",
        "-map", "[aout]",
        "-c:v", "copy",
        "-ar:a", str(args.rate),
        "-shortest",
        str(Path(args.out).expanduser().resolve())
    ]

    print("\n[ffmpeg] Building final narrated video...")
    print(" ".join(shlex.quote(x) for x in ff_args), "\n")

    try:
        subprocess.run(ff_args, check=True)
    except subprocess.CalledProcessError as e:
        print("ERROR: ffmpeg failed.", file=sys.stderr)
        if not args.keep_temp:
            tmpdir_obj.cleanup()
        sys.exit(e.returncode)

    print(f"Done. Wrote: {args.out}")
    if args.keep_temp:
        print(f"Temp kept at {tmpdir}")
    else:
        tmpdir_obj.cleanup()

if __name__ == "__main__":
    main()