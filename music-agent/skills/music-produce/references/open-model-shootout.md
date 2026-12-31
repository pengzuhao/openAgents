# Phase 0 Open-Model Shootout & Multi-Track Production Reference

## 1. Why Phase 0 Shootout Is Mandatory

Never blindly commit an entire EP/album to one generative audio model. Even strong open-source releases vary dramatically across:
- Vocal breathiness, vibrato restraint, and micro-timing emotion
- Mandarin/English bilingual diction and tonal naturalness
- Section transition coherence (`[intro-medium]` → 6-line `[verse]` → `[chorus]` → `[outro-medium]`)
- Transient clarity and absence of metallic codec fizz

Run a Phase 0 shootout before bulk generation **and** whenever listening feedback reports flat emotion, unnatural vocals, or stiff rhythmic flow.

## 2. Controlled Shootout Protocol

1. **Freeze one canonical test slice**:
   - Exact same lyrics (one `[intro-medium]`, one 6-line two-stage `[verse]`, one `[chorus]`)
   - Exact same BPM, key, vocal persona/F0 target, and warm instrumentation prompt
   - Same target duration (e.g., 60–90 seconds)
2. **Select 2–4 current SOTA open-source candidates**:
   - Check latest open-weight checkpoints (e.g., current-gen open vocal-song, diffusion/flow-matching, or hybrid autoregressive audio models with permissible licenses).
   - Pin exact repo/commit/checkpoint tag and inference precision (`bf16`/`fp16`).
3. **Run remotely on cloud/remote GPU**:
   - Keep lightweight laptops strictly for prompt editing, JSON assembly, `ffmpeg`/`libsoxr` DSP, and QC.
   - Log VRAM usage, wall-clock render time, CFG/guidance settings, and fixed random seeds.
4. **Blind A/B/C listening matrix**:
   - Loudness-match candidates before listening so volume never biases judgment.
   - Strip model names (`take_a.flac`, `take_b.flac`, `take_c.flac`).
   - Score each 1–5 on:
     - **Emotional credibility** (phrasing, dynamics, human breath)
     - **Vocal naturalness & stability** (zero F0/gender drift, zero autotune warble)
     - **Diction & groove** (clear consonants, natural pocket, bilingual smoothness)
     - **Arrangement flow** (smooth lift from verse line 4 → lines 5–6 → chorus)
     - **Acoustic cleanliness** (low 2.8–4.5 kHz harshness, minimal stem bleed)
5. **Lock decision or iterate**:
   - Record winner, rejected candidates, failure modes, and exact locked seed/params.
   - If all candidates fail naturalness or diction, revise instrumentation/prompt or benchmark a newer open model before generating track 2.

## 3. Acoustic Anti-Artifact Guardrails

| Artifact | Likely Cause | Mitigation |
| --- | --- | --- |
| **Vocal gender / F0 drift** | Ambiguous register prompt or abrupt octave jump | State exact vocal range/register (e.g., warm baritone, mellow alto), match key to range, avoid wide leaps in `[verse]` |
| **Robotic autotune warble** | Over-dense melisma or aggressive CFG/guidance | Lower guidance slightly, shorten hyper-dense syllables, switch to open vowels on holds |
| **Stem bleed** | Over-wet stereo reverb or crowded 200–4000 Hz arrangement | Request dry/close lead vocal, separate harmonic voices by register, re-run stem separation cleanly if needed |
| **2.8–4.5 kHz harshness / sibilance** | Piercing bowed strings in fast mixes, bright cymbals, harsh codec highs | Swap solo high strings for warm cello/legato pads or felt piano; apply smooth dynamic/static 3.4 kHz de-harsh in mastering |

## 4. Declarative Multi-Track JSON Studio Schema (Example)

Store per-track project bundles declaratively (paths relative to the gitignored project directory):

```json
{
  "schemaVersion": "1.0",
  "trackId": "track-01-harbor-window",
  "title": "Harbor Window",
  "cluster": "intimate-acoustic-dusk",
  "bpm": 76,
  "key": "F major",
  "timeSignature": "4/4",
  "modelLock": {
    "checkpoint": "<pinned-open-model-id>",
    "shootoutRef": "shootout/round-01-verdict.json",
    "seed": 42019
  },
  "lyricsLrc": "lyrics/track-01.lrc",
  "midiMap": "midi/track-01-chords.mid",
  "stems": [
    { "role": "vocals", "path": "stems/vocals.flac", "gainDb": 0.0, "pan": 0.0 },
    { "role": "piano", "path": "stems/felt_piano.flac", "gainDb": -2.5, "pan": -0.15 },
    { "role": "guitar", "path": "stems/acoustic_guitar.flac", "gainDb": -3.0, "pan": 0.2 },
    { "role": "cello", "path": "stems/warm_cello.flac", "gainDb": -4.0, "pan": 0.1 },
    { "role": "drums", "path": "stems/brush_kit.flac", "gainDb": -3.5, "pan": 0.0 }
  ],
  "masterOutput": {
    "path": "masters/track-01-96k24b.flac",
    "codec": "flac",
    "sampleRate": 96000,
    "bitDepth": 24,
    "resampler": "libsoxr",
    "truePeakCeilingDbtp": -1.0
  }
}
```

## 5. Git Hygiene Checklist

Add local creative folders to `.gitignore` in user production repos:
- `workspace/` / `assets-local/`
- `stems/` / `masters/` / `shootout/`
- `*.flac` / `*.wav` / `*.safetensors` / `*.ckpt`
- Personal playlist exports and raw prompt logs
