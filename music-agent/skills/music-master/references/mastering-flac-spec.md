# 24-Bit Lossless FLAC Mastering Chain Specification

## 1. Default Master Format Policy

- **Default deliverable**: **96 kHz or 192 kHz / 24-bit lossless FLAC** (`.flac`, compression level `8` for smallest lossless archive without altering decoded PCM samples).
- **Avoid uncompressed WAV as default master**: Giant 96k/192k WAV files waste storage and transfer bandwidth with zero fidelity advantage over bit-exact 24-bit FLAC. Use WAV only as a transient intermediate when an external tool lacks FLAC I/O.

## 2. Canonical Mastering Signal Chain

Apply stages in this order inside floating-point precision (`64-bit` or `32-bit float` internal processing) before final 24-bit FLAC encoding:

| Stage | Target | Setting Guidance | Purpose |
| --- | --- | --- | --- |
| 1. Subsonic Cleanup | `22 Hz` | High-pass filter, gentle slope (`12 dB/oct` / Butterworth) | Removes DC drift and inaudible rumble eating headroom |
| 2. Mid/Side Width | Gentle hall width | Keep `< 120 Hz` mono/centered; slight side gain (`+0.5` to `+1.5 dB`) | Opens natural hall depth without hollowing the center vocal |
| 3. Low-End Punch | `55 Hz` | Tight bell boost (`+0.8` to `+1.8 dB`, `Q ≈ 1.4–2.0`) | Controlled weight for kick/bass/cello foundation |
| 4. Mud Cleanup | `240 Hz` | Gentle bell cut (`-1.0` to `-2.5 dB`, `Q ≈ 1.6–2.2`) | Clears boxy build-up common in dense neural mixes |
| 5. De-Harsh | `3.4 kHz` | Smooth bell/dynamic cut (`-1.0` to `-3.0 dB`, `Q ≈ 1.5–2.2`) | Tames 2.8–4.5 kHz neural sibilance, codec edge, and bowed-string bite |
| 6. Air Shelf | `12.5 kHz` | Gentle high shelf (`+0.5` to `+1.8 dB`, smooth slope) | Adds silky top-end openness without boosting hiss |
| 7. Glue Compression | Full bus | Low ratio (`1.5:1`–`2:1`), slow attack (`20–35 ms`), auto/medium release, `1–2 dB` GR max | Transparent cohesion preserving natural verse-to-chorus dynamics |
| 8. True-Peak Limiter | `-1.0 dBTP` | True-peak oversampled ceiling (`limit=-1.0 dB` / linear `0.891`) | Prevents inter-sample clipping across DACs and streaming codecs |
| 9. Resampling | `96 kHz` or `192 kHz` | `libsoxr` linear-phase (`precision=28`, `phase_mod=50` / linear) | Clean anti-aliased high-resolution output with zero ringing surprises |
| 10. Lossless Encode | `24-bit FLAC` | `sample_fmt=s32` (24-bit container/bits_per_raw_sample=24), compression level `8` | Bit-exact audiophile master with compact footprint |

> Tune EQ gains and glue threshold per track after listening—never blindly apply aggressive boosts or cuts to an already balanced acoustic mix.

## 3. Reference `ffmpeg` + `libsoxr` Pipeline

Requires `ffmpeg` built with `libsoxr` (`ffmpeg -filters | grep aresample`). Verify `dither` / 24-bit packing with `ffprobe` and `audio_qc.py`:

```bash
ffmpeg -i input_mix.flac \
  -af "\
highpass=f=22:p=2,\
stereotools=mlev=1.0:slev=1.10:softclip=0,\
equalizer=f=55:width_type=q:width=1.6:g=1.2,\
equalizer=f=240:width_type=q:width=1.8:g=-1.5,\
equalizer=f=3400:width_type=q:width=1.8:g=-1.8,\
highshelf=f=12500:g=1.0,\
acompressor=threshold=-16dB:ratio=1.8:attack=25:release=180:makeup=1.0,\
alimiter=level_in=1:level_out=1:limit=0.89125:attack=5:release=50:level=0,\
aresample=96000:resampler=soxr:precision=28:cheby=0:dither_method=triangular" \
  -c:a flac -sample_fmt s32 -bits_per_raw_sample 24 -compression_level 8 \
  output_master_96k24b.flac
```

To output **192 kHz / 24-bit FLAC**, change `aresample=96000` to `aresample=192000`. Note: if using `stereotools` on bass-heavy tracks, insert a crossover split (or ensure side high-pass >= 120 Hz) so sub-bass stays strictly mono.

## 4. Artifact Check vs. Mastering Limits

EQ and limiting polish a strong render—they **cannot** repair:
- Severe **vocal gender/F0 drift** across verse/chorus
- Heavy **robotic autotune warble** or phase-smearing formants
- Baked-in **stem bleed** between lead vocal and dense drums
- Harsh metallic solo bowed strings clipping inside the raw stem

When any of these appear, send the track back to `music-producer` to reroll the seed, adjust instrumentation, or re-run the Phase 0 open-model shootout.
