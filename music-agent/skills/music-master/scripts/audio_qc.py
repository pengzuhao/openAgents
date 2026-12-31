#!/usr/bin/env python3
"""Zero-dependency QC CLI for .lrc lyric sync and WAV/FLAC audio headers.

Uses Python 3 standard library only, with optional ffprobe/ffmpeg enrichment when
installed on PATH. Outputs a JSON report to stdout and exits:
  - 0: pass (no blocking errors; warnings may still be present)
  - 2: issues found (blocking errors or invalid CLI invocation)
"""

from __future__ import annotations

import argparse
import json
import math
import os
import re
import shutil
import struct
import subprocess
import sys
from pathlib import Path
from typing import Any

META_TAG_RE = re.compile(r"^\[([a-zA-Z][a-zA-Z0-9_-]*):(.*)\]$")
LINE_TS_PREFIX_RE = re.compile(r"^(?:\[(\d+):(\d{2}(?:\.\d{1,3})?)\])+")
SINGLE_TS_RE = re.compile(r"\[(\d+):(\d{2}(?:\.\d{1,3})?)\]")
WORD_TS_RE = re.compile(r"<(\d+):(\d{2}(?:\.\d{1,3})?)>")
VOLUMEDETECT_RE = re.compile(
    r"\b(max_volume|mean_volume):\s*(-inf|inf|[+-]?\d+(?:\.\d+)?)\s*dB",
    re.IGNORECASE,
)


def parse_timestamp(minutes_str: str, seconds_str: str) -> tuple[float | None, str | None]:
    minutes = int(minutes_str)
    seconds = float(seconds_str)
    if minutes < 0:
        return None, f"negative minutes: {minutes_str}:{seconds_str}"
    if seconds >= 60.0 or seconds < 0.0:
        return None, f"seconds out of range [0, 60): {minutes_str}:{seconds_str}"
    return minutes * 60.0 + seconds, None


def validate_lrc(lrc_path: Path) -> tuple[dict[str, Any], list[str], list[str]]:
    errors: list[str] = []
    warnings: list[str] = []
    result: dict[str, Any] = {
        "path": str(lrc_path),
        "exists": False,
        "metadata": {},
        "lyric_line_count": 0,
        "word_tag_count": 0,
        "first_timestamp_sec": None,
        "last_timestamp_sec": None,
        "duplicate_timestamps": 0,
        "non_monotonic_jumps": 0,
        "empty_lyric_lines": 0,
    }

    if not lrc_path.is_file():
        errors.append(f"LRC file not found: {lrc_path}")
        return result, errors, warnings

    result["exists"] = True
    try:
        raw_text = lrc_path.read_text(encoding="utf-8-sig")
    except UnicodeDecodeError as exc:
        errors.append(f"LRC file is not valid UTF-8: {exc}")
        return result, errors, warnings
    except OSError as exc:
        errors.append(f"Failed to read LRC file: {exc}")
        return result, errors, warnings

    prev_ts: float | None = None
    first_ts: float | None = None
    last_ts: float | None = None
    lyric_line_count = 0
    word_tag_count = 0
    multi_tag_detected = False

    for line_no, raw_line in enumerate(raw_text.splitlines(), start=1):
        line = raw_line.strip()
        if not line:
            continue

        meta_match = META_TAG_RE.match(line)
        if meta_match:
            key = meta_match.group(1).lower()
            value = meta_match.group(2).strip()
            result["metadata"][key] = value
            continue

        prefix_match = LINE_TS_PREFIX_RE.match(line)
        if not prefix_match:
            errors.append(f"LRC line {line_no}: malformed or missing timestamp: {line!r}")
            continue

        prefix = prefix_match.group(0)
        body = line[len(prefix) :]
        line_ts_matches = SINGLE_TS_RE.findall(prefix)
        parsed_line_ts: list[float] = []
        invalid_ts = False
        for m_str, s_str in line_ts_matches:
            ts, ts_err = parse_timestamp(m_str, s_str)
            if ts_err is not None or ts is None:
                errors.append(f"LRC line {line_no}: invalid timestamp ({ts_err})")
                invalid_ts = True
            else:
                parsed_line_ts.append(ts)

        if invalid_ts or not parsed_line_ts:
            continue

        if len(parsed_line_ts) > 1:
            multi_tag_detected = True
        else:
            current_ts = parsed_line_ts[0]
            if prev_ts is not None:
                if current_ts < prev_ts - 1e-6:
                    result["non_monotonic_jumps"] += 1
                    errors.append(
                        f"LRC line {line_no}: timestamp {current_ts:.3f}s moves backward "
                        f"after {prev_ts:.3f}s"
                    )
                elif abs(current_ts - prev_ts) <= 1e-6:
                    result["duplicate_timestamps"] += 1
                    warnings.append(
                        f"LRC line {line_no}: duplicate timestamp {current_ts:.3f}s "
                        "(acceptable only for simultaneous bilingual lines)"
                    )
            prev_ts = current_ts

        for ts in parsed_line_ts:
            if first_ts is None or ts < first_ts:
                first_ts = ts
            if last_ts is None or ts > last_ts:
                last_ts = ts

        # Validate optional word-level enhanced LRC timestamps <mm:ss.xx>
        word_matches = WORD_TS_RE.findall(body)
        prev_word_ts: float | None = None
        for wm_str, ws_str in word_matches:
            wts, werr = parse_timestamp(wm_str, ws_str)
            if werr is not None or wts is None:
                errors.append(f"LRC line {line_no}: invalid word timestamp ({werr})")
                continue
            word_tag_count += 1
            if prev_word_ts is not None and wts < prev_word_ts - 1e-6:
                result["non_monotonic_jumps"] += 1
                errors.append(
                    f"LRC line {line_no}: word timestamp {wts:.3f}s moves backward "
                    f"after {prev_word_ts:.3f}s"
                )
            if len(parsed_line_ts) == 1 and prev_word_ts is None and wts < parsed_line_ts[0] - 1e-3:
                errors.append(
                    f"LRC line {line_no}: first word timestamp {wts:.3f}s precedes "
                    f"line timestamp {parsed_line_ts[0]:.3f}s"
                )
            prev_word_ts = wts

        clean_text = WORD_TS_RE.sub("", body).strip()
        if not clean_text:
            result["empty_lyric_lines"] += 1
            errors.append(f"LRC line {line_no}: empty lyric text for timestamp {prefix}")
            continue

        lyric_line_count += 1

    if multi_tag_detected:
        warnings.append(
            "LRC uses multi-timestamp repeated lines; global monotonic order skipped for those tags"
        )

    result["lyric_line_count"] = lyric_line_count
    result["word_tag_count"] = word_tag_count
    result["first_timestamp_sec"] = round(first_ts, 3) if first_ts is not None else None
    result["last_timestamp_sec"] = round(last_ts, 3) if last_ts is not None else None

    if lyric_line_count == 0:
        errors.append("LRC contains zero valid non-empty lyric lines")

    return result, errors, warnings


def _decode_wav_chunk_stats(
    fh: Any,
    data_offset: int,
    data_size: int,
    audio_format: int,
    channels: int,
    bits_per_sample: int,
) -> tuple[dict[str, Any] | None, list[str]]:
    notes: list[str] = []
    if audio_format not in (1, 3):
        notes.append(f"Skipping PCM silence scan for WAV format tag {audio_format}")
        return None, notes
    if bits_per_sample not in (8, 16, 24, 32, 64):
        notes.append(f"Skipping PCM silence scan for unsupported bit depth {bits_per_sample}")
        return None, notes
    if audio_format == 3 and bits_per_sample not in (32, 64):
        notes.append(f"Skipping IEEE float silence scan for bit depth {bits_per_sample}")
        return None, notes

    bytes_per_sample = bits_per_sample // 8
    frame_size = bytes_per_sample * channels
    if frame_size <= 0:
        notes.append("Invalid WAV frame size")
        return None, notes

    usable_bytes = (data_size // frame_size) * frame_size
    if usable_bytes == 0:
        return {
            "frames_scanned": 0,
            "peak_linear": 0.0,
            "peak_dbfs": None,
            "rms_dbfs": None,
            "clipped_samples": 0,
        }, notes

    fh.seek(data_offset)
    bytes_left = usable_bytes
    chunk_frames = 32768
    chunk_bytes_max = chunk_frames * frame_size

    peak = 0.0
    sum_sq = 0.0
    total_samples = 0
    clipped_samples = 0

    while bytes_left > 0:
        read_len = min(bytes_left, chunk_bytes_max)
        raw = fh.read(read_len)
        if not raw:
            break
        raw_usable = (len(raw) // frame_size) * frame_size
        if raw_usable == 0:
            break
        bytes_left -= raw_usable
        mv = memoryview(raw)[:raw_usable]

        if audio_format == 1 and bits_per_sample == 8:
            scale = 128.0
            for b in mv:
                norm = (b - 128) / scale
                abs_n = abs(norm)
                if abs_n > peak:
                    peak = abs_n
                if abs_n >= 0.9999:
                    clipped_samples += 1
                sum_sq += norm * norm
            total_samples += raw_usable
        elif audio_format == 1 and bits_per_sample == 16:
            scale = 32768.0
            count = raw_usable // 2
            for (val,) in struct.iter_unpack("<h", mv):
                norm = val / scale
                abs_n = abs(norm)
                if abs_n > peak:
                    peak = abs_n
                if val <= -32767 or val >= 32767:
                    clipped_samples += 1
                sum_sq += norm * norm
            total_samples += count
        elif audio_format == 1 and bits_per_sample == 24:
            scale = 8388608.0
            count = raw_usable // 3
            for i in range(0, raw_usable, 3):
                val = raw[i] | (raw[i + 1] << 8) | (raw[i + 2] << 16)
                if val & 0x800000:
                    val -= 0x1000000
                norm = val / scale
                abs_n = abs(norm)
                if abs_n > peak:
                    peak = abs_n
                if val <= -8388607 or val >= 8388607:
                    clipped_samples += 1
                sum_sq += norm * norm
            total_samples += count
        elif audio_format == 1 and bits_per_sample == 32:
            scale = 2147483648.0
            count = raw_usable // 4
            for (val,) in struct.iter_unpack("<i", mv):
                norm = val / scale
                abs_n = abs(norm)
                if abs_n > peak:
                    peak = abs_n
                if val <= -2147483647 or val >= 2147483647:
                    clipped_samples += 1
                sum_sq += norm * norm
            total_samples += count
        elif audio_format == 3 and bits_per_sample == 32:
            count = raw_usable // 4
            for (val,) in struct.iter_unpack("<f", mv):
                if not math.isfinite(val):
                    continue
                abs_n = abs(val)
                if abs_n > peak:
                    peak = abs_n
                if abs_n >= 1.0:
                    clipped_samples += 1
                sum_sq += val * val
            total_samples += count
        elif audio_format == 3 and bits_per_sample == 64:
            count = raw_usable // 8
            for (val,) in struct.iter_unpack("<d", mv):
                if not math.isfinite(val):
                    continue
                abs_n = abs(val)
                if abs_n > peak:
                    peak = abs_n
                if abs_n >= 1.0:
                    clipped_samples += 1
                sum_sq += val * val
            total_samples += count

    peak_dbfs = round(20.0 * math.log10(peak), 2) if peak > 0.0 else None
    rms = math.sqrt(sum_sq / total_samples) if total_samples > 0 else 0.0
    rms_dbfs = round(20.0 * math.log10(rms), 2) if rms > 0.0 else None

    return {
        "frames_scanned": total_samples // channels if channels else 0,
        "peak_linear": round(peak, 6),
        "peak_dbfs": peak_dbfs,
        "rms_dbfs": rms_dbfs,
        "clipped_samples": clipped_samples,
    }, notes


def parse_wav(
    audio_path: Path,
    file_size: int,
    silence_db: float,
    clip_db: float,
) -> tuple[dict[str, Any], list[str], list[str]]:
    errors: list[str] = []
    warnings: list[str] = []
    info: dict[str, Any] = {
        "container": "wav",
        "codec": None,
        "sample_rate": None,
        "bit_depth": None,
        "channels": None,
        "duration_sec": None,
        "silence_check": None,
    }

    if file_size < 44:
        errors.append(f"WAV file is truncated ({file_size} bytes < 44-byte minimum header)")
        return info, errors, warnings

    with audio_path.open("rb") as fh:
        riff_header = fh.read(12)
        if len(riff_header) < 12 or riff_header[:4] != b"RIFF" or riff_header[8:12] != b"WAVE":
            errors.append("Invalid WAV RIFF/WAVE header magic")
            return info, errors, warnings

        riff_size = struct.unpack("<I", riff_header[4:8])[0]
        if riff_size + 8 > file_size:
            warnings.append(
                f"WAV RIFF header declares {riff_size + 8} bytes but file is {file_size} bytes"
            )

        fmt_found = False
        data_found = False
        audio_format = 0
        raw_format_tag = 0
        channels = 0
        sample_rate = 0
        byte_rate = 0
        block_align = 0
        bits_per_sample = 0
        data_offset = 0
        data_size = 0

        pos = 12
        while pos + 8 <= file_size:
            fh.seek(pos)
            chunk_hdr = fh.read(8)
            if len(chunk_hdr) < 8:
                break
            chunk_id = chunk_hdr[:4]
            chunk_size = struct.unpack("<I", chunk_hdr[4:8])[0]
            payload_pos = pos + 8

            if payload_pos + chunk_size > file_size:
                errors.append(
                    f"Corrupt WAV chunk {chunk_id!r}: declared size {chunk_size} exceeds file EOF"
                )
                break

            if chunk_id == b"fmt ":
                if chunk_size < 16:
                    errors.append(f"Corrupt WAV 'fmt ' chunk size: {chunk_size} (< 16)")
                    return info, errors, warnings
                fmt_bytes = fh.read(chunk_size)
                raw_format_tag, channels, sample_rate, byte_rate, block_align, bits_per_sample = (
                    struct.unpack("<HHIIHH", fmt_bytes[:16])
                )
                audio_format = raw_format_tag
                if raw_format_tag == 0xFFFE and chunk_size >= 40:
                    subformat_tag = struct.unpack("<H", fmt_bytes[24:26])[0]
                    audio_format = subformat_tag
                fmt_found = True
            elif chunk_id == b"data":
                data_offset = payload_pos
                data_size = chunk_size
                data_found = True

            pos = payload_pos + chunk_size + (chunk_size & 1)

        if not fmt_found:
            errors.append("WAV file is missing required 'fmt ' chunk")
            return info, errors, warnings
        if not data_found:
            errors.append("WAV file is missing required 'data' chunk")
            return info, errors, warnings

        if channels <= 0:
            errors.append(f"Invalid WAV channel count: {channels}")
        if sample_rate <= 0:
            errors.append(f"Invalid WAV sample rate: {sample_rate}")
        if bits_per_sample <= 0:
            errors.append(f"Invalid WAV bit depth: {bits_per_sample}")
        if data_size <= 0:
            errors.append("WAV 'data' chunk is empty (0 bytes)")

        codec_map = {1: "pcm", 3: "ieee_float"}
        info["codec"] = codec_map.get(audio_format, f"format_tag_{raw_format_tag}")
        info["channels"] = channels
        info["sample_rate"] = sample_rate
        info["bit_depth"] = bits_per_sample
        if byte_rate > 0 and data_size > 0:
            info["duration_sec"] = round(data_size / byte_rate, 3)
        elif channels > 0 and sample_rate > 0 and bits_per_sample > 0 and data_size > 0:
            info["duration_sec"] = round(
                data_size / (sample_rate * channels * (bits_per_sample / 8)), 3
            )

        if block_align == 0 and channels > 0 and bits_per_sample > 0:
            warnings.append("WAV block_align header field is 0")

        if not errors:
            stats, notes = _decode_wav_chunk_stats(
                fh, data_offset, data_size, audio_format, channels, bits_per_sample
            )
            info["silence_check"] = stats
            warnings.extend(notes)
            if stats is not None:
                peak_db = stats["peak_dbfs"]
                if stats["frames_scanned"] == 0 or peak_db is None or peak_db <= silence_db:
                    errors.append(
                        f"WAV audio is silent or near-silent (peak_dbfs={peak_db}, "
                        f"threshold={silence_db} dBFS)"
                    )
                elif peak_db >= clip_db:
                    warnings.append(
                        f"WAV peak {peak_db} dBFS approaches/exceeds ceiling {clip_db} dBFS "
                        f"(clipped_samples={stats['clipped_samples']})"
                    )

    return info, errors, warnings


def parse_flac(audio_path: Path, file_size: int) -> tuple[dict[str, Any], list[str], list[str]]:
    errors: list[str] = []
    warnings: list[str] = []
    info: dict[str, Any] = {
        "container": "flac",
        "codec": "flac",
        "sample_rate": None,
        "bit_depth": None,
        "channels": None,
        "duration_sec": None,
        "total_samples": None,
        "silence_check": "requires_decoder",
    }

    if file_size < 42:
        errors.append(f"FLAC file is truncated ({file_size} bytes < 42-byte minimum header)")
        return info, errors, warnings

    with audio_path.open("rb") as fh:
        header = fh.read(42)
        if header[:4] != b"fLaC":
            errors.append("Invalid FLAC header magic (expected 'fLaC')")
            return info, errors, warnings

        block_header = header[4]
        block_type = block_header & 0x7F
        block_length = (header[5] << 16) | (header[6] << 8) | header[7]
        if block_type != 0 or block_length != 34:
            errors.append(
                f"Corrupt FLAC STREAMINFO block (type={block_type}, length={block_length}; "
                "expected type=0, length=34)"
            )
            return info, errors, warnings

        streaminfo = header[8:42]
        packed = struct.unpack(">Q", streaminfo[10:18])[0]
        sample_rate = (packed >> 44) & 0xFFFFF
        channels = ((packed >> 41) & 0x7) + 1
        bit_depth = ((packed >> 36) & 0x1F) + 1
        total_samples = packed & 0xFFFFFFFFF

        info["sample_rate"] = sample_rate
        info["channels"] = channels
        info["bit_depth"] = bit_depth
        info["total_samples"] = total_samples

        if sample_rate <= 0:
            errors.append(f"Invalid FLAC sample rate: {sample_rate}")
        if channels <= 0:
            errors.append(f"Invalid FLAC channel count: {channels}")
        if bit_depth < 4 or bit_depth > 32:
            errors.append(f"Invalid FLAC bit depth: {bit_depth}")
        if total_samples <= 0:
            errors.append("FLAC STREAMINFO reports 0 total samples")
        elif sample_rate > 0:
            info["duration_sec"] = round(total_samples / sample_rate, 3)

        if file_size == 42:
            errors.append("FLAC file contains header metadata only (no audio frames)")

    return info, errors, warnings


def run_ffmpeg_volumedetect(audio_path: Path) -> dict[str, Any] | None:
    ffmpeg_bin = shutil.which("ffmpeg")
    if not ffmpeg_bin:
        return None
    cmd = [
        ffmpeg_bin,
        "-hide_banner",
        "-nostats",
        "-i",
        str(audio_path),
        "-af",
        "volumedetect",
        "-f",
        "null",
        "-",
    ]
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=30, check=False)
    except (OSError, subprocess.SubprocessError) as exc:
        return {"error": str(exc)}
    if proc.returncode != 0:
        return {"error": proc.stderr.strip() or f"ffmpeg exited {proc.returncode}"}

    parsed: dict[str, float | None] = {}
    output = f"{proc.stderr}\n{proc.stdout}"
    for key, raw_val in VOLUMEDETECT_RE.findall(output):
        key_lower = key.lower()
        val_lower = raw_val.lower()
        if val_lower == "-inf":
            parsed[key_lower] = None
        elif val_lower == "inf":
            parsed[key_lower] = float("inf")
        else:
            parsed[key_lower] = round(float(raw_val), 2)

    if "max_volume" not in parsed and "mean_volume" not in parsed:
        return {"error": "ffmpeg volumedetect output did not include max_volume/mean_volume"}

    return {
        "decoder": "ffmpeg_volumedetect",
        "max_volume_dbfs": parsed.get("max_volume"),
        "mean_volume_dbfs": parsed.get("mean_volume"),
    }


def run_ffprobe(audio_path: Path) -> dict[str, Any] | None:
    ffprobe_bin = shutil.which("ffprobe")
    if not ffprobe_bin:
        return None
    cmd = [
        ffprobe_bin,
        "-v",
        "error",
        "-select_streams",
        "a:0",
        "-show_entries",
        "stream=codec_name,sample_rate,channels,bits_per_raw_sample,bits_per_sample,duration",
        "-show_entries",
        "format=format_name,duration,size,bit_rate",
        "-of",
        "json",
        str(audio_path),
    ]
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=10, check=False)
    except (OSError, subprocess.SubprocessError) as exc:
        return {"error": str(exc)}
    if proc.returncode != 0:
        return {"error": proc.stderr.strip() or f"ffprobe exited {proc.returncode}"}
    try:
        return json.loads(proc.stdout)
    except json.JSONDecodeError as exc:
        return {"error": f"invalid ffprobe JSON: {exc}"}


def validate_audio(
    audio_path: Path,
    min_sample_rate: int,
    target_bit_depth: int,
    silence_db: float,
    clip_db: float,
) -> tuple[dict[str, Any], list[str], list[str], bool]:
    errors: list[str] = []
    warnings: list[str] = []
    ffprobe_available = shutil.which("ffprobe") is not None
    result: dict[str, Any] = {
        "path": str(audio_path),
        "exists": False,
        "file_size_bytes": 0,
        "header": None,
        "ffprobe": None,
    }

    if not audio_path.is_file():
        errors.append(f"Audio file not found: {audio_path}")
        return result, errors, warnings, ffprobe_available

    result["exists"] = True
    try:
        file_size = os.path.getsize(audio_path)
        result["file_size_bytes"] = file_size
        with audio_path.open("rb") as fh:
            magic = fh.read(12)
    except OSError as exc:
        errors.append(f"Failed to read audio file: {exc}")
        return result, errors, warnings, ffprobe_available

    if len(magic) < 4:
        errors.append(f"Audio file too small to hold a valid header ({file_size} bytes)")
        return result, errors, warnings, ffprobe_available

    if magic[:4] == b"RIFF" and len(magic) >= 12 and magic[8:12] == b"WAVE":
        info, parse_errors, parse_warnings = parse_wav(audio_path, file_size, silence_db, clip_db)
        result["header"] = info
        errors.extend(parse_errors)
        warnings.extend(parse_warnings)
    elif magic[:4] == b"fLaC":
        info, parse_errors, parse_warnings = parse_flac(audio_path, file_size)
        result["header"] = info
        errors.extend(parse_errors)
        warnings.extend(parse_warnings)
        if not parse_errors:
            vd = run_ffmpeg_volumedetect(audio_path)
            if vd is None:
                warnings.append(
                    "ffmpeg not installed; FLAC silence/clipping check requires external decoder"
                )
            elif "error" in vd:
                info["silence_check"] = {
                    "decoder": "ffmpeg_volumedetect",
                    "error": vd["error"],
                }
                errors.append(f"ffmpeg volumedetect failed: {vd['error']}")
            else:
                info["silence_check"] = vd
                max_vol = vd.get("max_volume_dbfs")
                if max_vol is None or max_vol <= silence_db:
                    errors.append(
                        f"FLAC audio is silent or near-silent (max_volume_dbfs={max_vol}, "
                        f"threshold={silence_db} dBFS)"
                    )
                elif max_vol >= clip_db:
                    warnings.append(
                        f"FLAC peak {max_vol} dBFS approaches/exceeds ceiling {clip_db} dBFS"
                    )
    else:
        errors.append(
            f"Unsupported or corrupt audio header magic: {magic[:12].hex()} "
            "(expected RIFF/WAVE or fLaC)"
        )

    header = result.get("header")
    if isinstance(header, dict):
        sr = header.get("sample_rate")
        bd = header.get("bit_depth")
        if isinstance(sr, int) and sr > 0 and sr < min_sample_rate:
            warnings.append(
                f"Sample rate {sr} Hz is below minimum threshold {min_sample_rate} Hz "
                "(audiophile FLAC master target: 96000 or 192000 Hz)"
            )
        if isinstance(bd, int) and bd > 0 and bd < target_bit_depth:
            warnings.append(
                f"Bit depth {bd}-bit is below master target {target_bit_depth}-bit "
                "(audiophile FLAC master target: 24-bit)"
            )
        if header.get("container") == "wav":
            warnings.append(
                "WAV container detected; use 96 kHz / 192 kHz 24-bit lossless FLAC "
                "as the default final master format"
            )

    if ffprobe_available:
        probe = run_ffprobe(audio_path)
        result["ffprobe"] = probe
        if isinstance(probe, dict) and "error" in probe:
            errors.append(f"ffprobe validation failed: {probe['error']}")
    else:
        warnings.append("ffprobe not installed; skipped optional external decoder cross-check")

    return result, errors, warnings, ffprobe_available


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Validate .lrc lyric sync and WAV/FLAC audio headers using Python stdlib."
    )
    parser.add_argument("--lrc", type=Path, help="Path to .lrc lyrics file to validate.")
    parser.add_argument("--audio", type=Path, help="Path to WAV or FLAC audio file to validate.")
    parser.add_argument(
        "--min-sample-rate",
        type=int,
        default=44100,
        help="Minimum expected sample rate in Hz (default: 44100; warns if lower).",
    )
    parser.add_argument(
        "--target-bit-depth",
        type=int,
        default=24,
        help="Target master bit depth (default: 24; warns if lower).",
    )
    parser.add_argument(
        "--silence-db",
        type=float,
        default=-60.0,
        help="Peak dBFS threshold below which WAV/FLAC audio fails as silent (default: -60.0).",
    )
    parser.add_argument(
        "--clip-db",
        type=float,
        default=-0.05,
        help="Peak dBFS threshold above which WAV/FLAC audio warns of clipping (default: -0.05).",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.lrc is None and args.audio is None:
        report = {
            "ok": False,
            "exit_code": 2,
            "checks": {},
            "errors": ["At least one of --lrc or --audio must be provided."],
            "warnings": [],
            "ffprobe_available": shutil.which("ffprobe") is not None,
        }
        print(json.dumps(report, indent=2))
        return 2

    checks: dict[str, Any] = {}
    errors: list[str] = []
    warnings: list[str] = []
    ffprobe_available = shutil.which("ffprobe") is not None

    if args.lrc is not None:
        lrc_res, lrc_err, lrc_warn = validate_lrc(args.lrc)
        checks["lrc"] = lrc_res
        errors.extend(lrc_err)
        warnings.extend(lrc_warn)

    if args.audio is not None:
        aud_res, aud_err, aud_warn, ffprobe_available = validate_audio(
            args.audio,
            min_sample_rate=args.min_sample_rate,
            target_bit_depth=args.target_bit_depth,
            silence_db=args.silence_db,
            clip_db=args.clip_db,
        )
        checks["audio"] = aud_res
        errors.extend(aud_err)
        warnings.extend(aud_warn)

    if args.lrc is not None and args.audio is not None:
        lrc_last = checks.get("lrc", {}).get("last_timestamp_sec")
        aud_hdr = checks.get("audio", {}).get("header")
        aud_dur = aud_hdr.get("duration_sec") if isinstance(aud_hdr, dict) else None
        if (
            isinstance(lrc_last, (int, float))
            and not isinstance(lrc_last, bool)
            and isinstance(aud_dur, (int, float))
            and not isinstance(aud_dur, bool)
            and lrc_last > aud_dur + 1.0
        ):
            errors.append(
                f"LRC last timestamp exceeds audio duration "
                f"({lrc_last:.3f}s > {aud_dur:.3f}s + 1.0s)"
            )

    ok = len(errors) == 0
    exit_code = 0 if ok else 2
    report = {
        "ok": ok,
        "exit_code": exit_code,
        "checks": checks,
        "errors": errors,
        "warnings": warnings,
        "ffprobe_available": ffprobe_available,
    }
    print(json.dumps(report, indent=2))
    return exit_code


if __name__ == "__main__":
    sys.exit(main())
