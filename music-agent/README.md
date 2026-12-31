# Open Music (`open-music`) v0.1.0

An Antigravity plugin suite for end-to-end, open-source-first AI music production: taste-clustered album planning, grounded bilingual songwriting, Phase 0 open-model shootouts on remote GPUs, declarative multi-track stem workflows, and audiophile 24-bit lossless FLAC mastering with read-only QC.

## Core Design Principles

- **Remote-first open models, zero forced paid lock-in**: Heavy neural audio inference stays off lightweight laptops and runs on remote/cloud GPUs when needed. Commercial SaaS tools are never pushed by default, and personal creative assets, raw prompts, and stems belong in `.gitignore` rather than public code repositories.
- **Phase 0 open-model shootout gate**: Never bulk-produce on an unverified model. When vocal naturalness, emotion, or groove misses the bar, benchmark candidate open-source models on the exact same reference lyrics and prompt for blind listening first.
- **Taste clustering and human lyrics**: Split multi-track batches across distinct style, mood, BPM, key, and instrumentation clusters. Ban hollow AI cliché filler (e.g., neon/stardust/eclipse padding) in favor of sensory scenes with bilingual support and word-level `.lrc` timing.
- **Natural arrangement and anti-artifact acoustics**: Use `[intro-medium]`, 6-line two-stage progressing `[verse]` sections, varied `[inst-medium]`/`[bridge]` breakdowns, and `[outro-medium]` endings. Favor warm, well-modeled studio instruments over harsh codec-prone timbres.
- **Declarative multi-track + lossless FLAC mastering**: Organize stems, synced `.lrc`, and MIDI/configuration via declarative JSON studio schemas, targeting **96 kHz / 192 kHz 24-bit lossless FLAC** as the default master format instead of oversized uncompressed WAV archives.

## Agents & Permissions Matrix

| Agent | Main / Subagent | Model | Execution Policy | Tools | Role |
| --- | --- | --- | --- | --- | --- |
| [`music-composer`](agents/music-composer.md) | Main + Subagent | `pro` | `sandbox` | `read_file`, `write_file`, `edit_file`, `search_web`, `ask_question`, `invoke_subagent`, `send_message` | Taste clustering, album diversity matrix, grounded bilingual lyrics, arrangement tags, and word-level `.lrc` drafting. |
| [`music-producer`](agents/music-producer.md) | Subagent | `inherit` | `sandbox` | `read_file`, `write_file`, `edit_file`, `run_command`, `search_web`, `invoke_subagent`, `send_message` | Phase 0 open-model shootout execution, remote GPU orchestration specs, declarative multi-track JSON assembly, stem export, and FLAC mastering script execution. |
| [`music-master-qc`](agents/music-master-qc.md) | Subagent | `pro` | `sandbox` | `read_file`, `run_command`, `invoke_subagent`, `send_message` (read-only: no write/edit) | Independent QA judge checking `.lrc` monotonic sync, WAV/FLAC headers, silence/clipping, F0/gender drift, autotune warble, stem bleed, harshness, and mastering spec compliance. |

## Skills Pipeline

1. **[`music-compose`](skills/music-compose/SKILL.md)** ([`taste-and-songwriting.md`](skills/music-compose/references/taste-and-songwriting.md))  
   Taste profile clustering, album-level BPM/key/instrumentation diversity matrix, cliché blacklist, bilingual sensory songwriting, and two-stage verse / natural transition structure.
2. **[`music-produce`](skills/music-produce/SKILL.md)** ([`open-model-shootout.md`](skills/music-produce/references/open-model-shootout.md))  
   Phase 0 open-model shootout protocol, remote GPU job design, blind listening rubric, acoustic anti-artifact instrumentation choices, and declarative JSON multi-track configuration.
3. **[`music-master`](skills/music-master/SKILL.md)** ([`mastering-flac-spec.md`](skills/music-master/references/mastering-flac-spec.md), [`audio_qc.py`](skills/music-master/scripts/audio_qc.py))  
   24-bit 96 kHz / 192 kHz FLAC mastering chain specification, zero-dependency Python 3 QC CLI (`audio_qc.py`), and independent pass/fail gating by `music-master-qc`.

## 24-Bit Lossless FLAC Mastering Chain Highlights

- **22 Hz** high-pass subsonic cleanup
- Gentle **Mid/Side** hall width (keeping sub-bass centered)
- **55 Hz** controlled low-end punch
- **240 Hz** mud cleanup
- **3.4 kHz** smooth de-harsh cut (taming 2.8–4.5 kHz neural sibilance)
- **12.5 kHz** silky air shelf
- Transparent low-ratio glue compression
- **-1.0 dBTP** true-peak limiter
- **`libsoxr`** linear-phase resampling to **96 kHz or 192 kHz / 24-bit FLAC**

## Helper CLI: `audio_qc.py`

Pure Python 3 standard library (optional `ffprobe` enrichment when installed):

```bash
python3 skills/music-master/scripts/audio_qc.py \
  --lrc path/to/track.lrc \
  --audio path/to/master.flac
```

Outputs a structured JSON report covering `.lrc` monotonic/word-level timestamps, non-empty lyric lines, WAV/FLAC header magic, sample rate, bit depth, channels, duration, and PCM silence/clipping checks. Exits `0` on pass, `2` when issues are found.

## Scope & Boundaries

`open-music` is strictly scoped to AI music composition, open-model production orchestration, declarative multi-track stems, and lossless mastering/QC. It does **not** perform generic product kickoff, SaaS PRD writing, UX/UI review, or meta-project orchestration.

## License

MIT — Copyright (c) openAgents.
