---
name: music-master
description: Audiophile 24-bit 96k/192k lossless FLAC mastering chain spec, stdlib Python .lrc/WAV/FLAC QC CLI, and read-only final gate via music-master-qc.
---

# music-master

Use this skill to master approved stems/mixes into **96 kHz or 192 kHz / 24-bit lossless FLAC**, run automated zero-dependency QC checks, and route final verification through the read-only `music-master-qc` judge.

## Reference & Tooling

- [`references/mastering-flac-spec.md`](references/mastering-flac-spec.md) — Exact mastering chain parameters, `libsoxr` linear-phase resampling guidance, and `ffmpeg` reference command.
- [`scripts/audio_qc.py`](scripts/audio_qc.py) — Python 3 stdlib CLI (with optional `ffprobe` enrichment) validating `.lrc` monotonicity/non-empty lines and WAV/FLAC headers, sample rate, bit depth, channels, duration, silence, and clipping.
- QC judge: [`../../agents/music-master-qc.md`](../../agents/music-master-qc.md)

## Workflow

1. **Pre-master stem & lyric audit**  
   Run `audio_qc.py` on the `.lrc` file and source mix/stems before mastering:
   ```bash
   python3 scripts/audio_qc.py --lrc path/to/track.lrc --audio path/to/premaster.flac
   ```
   Fix out-of-order/empty lyrics, corrupt headers, or silent stems before running DSP.
2. **Apply the 24-bit lossless FLAC mastering chain**  
   Follow the exact stage order in `references/mastering-flac-spec.md`:
   - `22 Hz` subsonic high-pass cleanup
   - Gentle Mid/Side hall width (keeping low end mono)
   - `55 Hz` controlled low-end punch
   - `240 Hz` mud cleanup
   - `3.4 kHz` smooth de-harsh cut (taming 2.8–4.5 kHz neural sibilance)
   - `12.5 kHz` silky air shelf
   - Transparent low-ratio glue compression
   - `-1.0 dBTP` true-peak limiter
   - `libsoxr` linear-phase resampling to **96 kHz or 192 kHz / 24-bit lossless FLAC**
3. **Avoid oversized uncompressed WAV defaults**  
   Deliver final masters as lossless **FLAC** (`sample_fmt s32` / `bits_per_raw_sample 24` or native 24-bit FLAC stream). Retain intermediate WAV only inside scratch/temp directories when strictly required by a tool.
4. **Post-master automated QC**  
   Re-run `audio_qc.py` on the exported FLAC master and final `.lrc`. Confirm exit code `0` and inspect any warnings (e.g., clipping ceiling, sample rate < 96 kHz, bit depth < 24-bit, `ffprobe` availability).
5. **Independent read-only sign-off**  
   Invoke `music-master-qc` with the JSON QC output, mastering command, and artifact paths. Note clearly that automated CLI checks cannot replace final human ear review for emotional feel, F0 drift, or subtle autotune warble.

## Exit Criteria

- `audio_qc.py` exits `0` on final `.lrc` and master audio.
- Master output is **96 kHz or 192 kHz / 24-bit lossless FLAC** with `-1.0 dBTP` ceiling respected.
- `music-master-qc` returns `PASS` (or clearly enumerates any human-listening items remaining `unverified`).
