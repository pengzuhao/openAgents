# Taste Clustering & Grounded Songwriting Reference

## 1. Playlist Taste Clustering & Album Diversity Matrix

When planning an EP or album (3+ tracks), decompose user taste references into orthogonal clusters instead of repeating one favorite mood:

| Dimension | Minimum Spread Across Album | Anti-Collapse Rule |
| --- | --- | --- |
| **Mood / Scene** | Contrast intimate stillness, kinetic motion, bittersweet reflection, warmth | No two adjacent tracks share the same emotional temperature |
| **BPM Band** | At least 3 distinct bands (e.g., 68–82 ballad, 92–108 mid-tempo groove, 114–128 drive) | Avoid clustering >40% of tracks inside ±8 BPM |
| **Key / Mode** | Mix major, minor, Dorian/Mixolydian or modal lifts | Do not repeat the same tonic + mode back-to-back |
| **Vocal Persona & F0** | Define comfortable register, breathiness, chest/head mix | Lock gender/F0 range per track to guard against model drift |
| **Instrumentation** | Rotate lead harmonic voice (felt piano, acoustic guitar, Rhodes, analog poly, cello/legato) | Vary drum texture (brush, live dry kit, rimshot, minimal pulse, no drums) |

Store personal taste exports, playlist dumps, prompts, and generated lyric drafts inside a gitignored workspace folder (for example, `workspace/` or `assets-local/`). Keep plugin files and public repos strictly free of private playlist URLs, IDs, or personal usernames.

## 2. AI Cliché Blacklist (Banned Hollow Filler)

Avoid these overused generative lyric tropes unless the user explicitly demands a satirical/retro reference:

- **English**: *neon rain / neon lights*, *stardust*, *eclipse*, *chasing shadows*, *shattered mirrors*, *echoing void*, *symphony of silence*, *drowning in the dark*, *cyber dreams*, *infinite cosmos*, *rising from the ashes*, *broken wings*, *whispers in the wind*, *electric veins*, *time stands still*.
- **Mandarin (equivalent hollow tropes)**: *霓虹雨/霓虹灯*, *星尘*, *月食/日食*, *追逐影子*, *破碎的镜子*, *虚空回响*, *寂静的交响*, *堕入黑暗*, *赛博梦境*, *灰烬重生*, *折翼*, *风中低语*, *时间静止*.

### Replacement Principle: Sensory Grounding

Replace vague abstractions with:
1. **Specific object**: chipped ceramic mug, folded ferry ticket, brass coat hook, fogged windshield.
2. **Real time & weather**: 6:40 AM radiator hiss, humid dusk after bus brakes, salt crust on a windowsill.
3. **Human micro-action**: leaving the kettle half-full, turning a key twice, rolling down one inch of window.
4. **Unspoken contrast**: show distance through what stays unsaid instead of declaring "my heart is broken."

## 3. Bilingual Lyrics & Word-Level `.lrc` Discipline

- Match syllable density and musical stress across languages rather than doing stiff literal translations.
- Favor open vowels on sustained chorus notes (`a`, `o`, `ai`, `ou`) to reduce neural vocoder strain and harsh sibilance (`s`, `sh`, `x`, `c`, `z`).
- Use standard enhanced LRC formatting:
  - Line tags: `[mm:ss.xx]lyric line` (or `[mm:ss.xxx]`)
  - Optional word-level tags: `[00:12.40]<00:12.40>Cold <00:12.95>steam <00:13.45>on <00:13.80>glass`
  - Header metadata tags: `[ti:...]`, `[ar:...]`, `[al:...]`, `[by:...]`
  - Strict rules: timestamps must never jump backward, and lyric lines must be non-empty.

## 4. Natural Arrangement Architecture

Short, abrupt prompts produce rushed intros, flat verses, and sudden cutoffs. Use structured section tags with deliberate dynamic pacing:

1. **`[intro-medium]`**: Establish tempo, room tone, and primary chord voicing (8–16 bars or ~15–28 s). Leave space for the vocal entrance.
2. **6-Line Two-Stage Progressing `[verse]`**:
   - Lines 1–4: **Intimate stage** — close mic, sparse harmony, grounded detail.
   - Lines 5–6: **Lift / breathing stage** — add rhythmic motion (subtle pulse, bass entry, counter-melody, or rising chord tension) leading cleanly into the pre-chorus or chorus.
3. **`[chorus]`**: Clear dynamic bloom, wider voicing, memorable hook with breathing gaps between phrases.
4. **`[inst-medium]` or `[bridge]` breakdown**: Strip drums or change harmonic color/register so the final chorus feels earned rather than copy-pasted.
5. **`[outro-medium]`**: Natural resolution — pull back to the opening motif, let piano/guitar/reverb tails decay cleanly instead of truncating at a bar edge.

## 5. Warm, Codec-Safe Instrumentation Guide

| Preferred (Well-Modeled & Warm) | Avoid (Harsh / Neural-Artifact-Prone) |
| --- | --- |
| Felt piano / warm grand piano | Piercing solo violin/viola in high-BPM dense mixes |
| Steel/nylon acoustic guitar, clean neck-pickup guitar | Brittle razor-bright FM/supersaw leads competing with vocals |
| Warm solo cello (mid/low register), legato string ensemble | Harsh staccato digital strings prone to metallic fizz |
| Rhodes electric piano, Wurlitzer, muted analog polysynth | Excessive airy high-frequency hi-hat/crash wash (>6 kHz splash) |
| Gentle woodwinds (flute, clarinet low register), plucked harp/kalimba | Over-compressed wall-of-sound sub + mid mud (<300 Hz clash) |
