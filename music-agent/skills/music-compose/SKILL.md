---
name: music-compose
description: Taste-profile clustering, album-level diversity planning, anti-cliche bilingual songwriting, natural arrangement transitions, and word-level .lrc drafting.
---

# music-compose

Use this skill to turn raw taste notes or album concepts into diverse, emotionally grounded song specs ready for Phase 0 open-model testing and multi-track production.

## Reference

- [`references/taste-and-songwriting.md`](references/taste-and-songwriting.md) — Taste clustering framework, cliché blacklist, bilingual cadence rules, two-stage 6-line verse structure, and warm instrumentation palette.
- Lead agent: [`../../agents/music-composer.md`](../../agents/music-composer.md)
- Next stage: [`../music-produce/SKILL.md`](../music-produce/SKILL.md)

## Workflow

1. **Cluster taste profile first**  
   Extract distinct sonic pillars from user listening notes (do **not** hardcode private playlist URLs or account IDs into repo files). Group multi-track albums into 3+ contrasting clusters across mood, genre, BPM band, key/mode, vocal register/F0, and instrumentation palette.
2. **Build the Album Diversity Matrix**  
   Confirm no two consecutive tracks share the same BPM band (±8 BPM), key center, dominant drum groove, and lead instrument. Assign each track a distinct physical scene and emotional verb.
3. **Write grounded, cliché-free lyrics**  
   Audit drafts against the cliché blacklist in `references/taste-and-songwriting.md`. Replace abstract cosmic/cyber filler with sensory objects, light, weather, rooms, and unspoken tension. Keep bilingual lines balanced in syllable count and breath phrasing.
4. **Apply natural arrangement architecture**  
   Structure every song with:
   - `[intro-medium]`
   - 6-line two-stage progressing `[verse]` (4 lines intimate + 2 lines lift/breath)
   - `[chorus]` with memorable melodic hook and open vowel phrasing
   - Varied `[inst-medium]` or `[bridge]` breakdown
   - `[outro-medium]` natural decay/callback
5. **Select warm, codec-safe instrumentation**  
   Default to felt/grand piano, acoustic/clean guitar, warm cello, legato strings, Rhodes, analog polysynth, and gentle acoustic winds/plucks. Flag harsh high-BPM solo bowed strings or brittle bright synths to be excluded in production.
6. **Draft monotonic `.lrc` timing**  
   Create an `.lrc` file with metadata headers (`[ti:...]`, `[ar:...]`, `[al:...]`), strictly non-empty lyric lines, and monotonically ordered `[mm:ss.xx]` timestamps (plus optional word-level `<mm:ss.xx>` cues). Validate immediately via `../music-master/scripts/audio_qc.py --lrc <path>`.

## Exit Criteria

- Album Diversity Matrix has zero near-duplicate clusters.
- Zero banned AI cliché filler words unless explicitly quoted or subverted by user request.
- All arrangement tags follow natural progression (`[intro-medium]`, 6-line `[verse]`, `[inst-medium]`/`[bridge]`, `[outro-medium]`).
- `.lrc` draft passes `audio_qc.py --lrc` with exit code `0`.
