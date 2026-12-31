---
name: music-produce
description: Phase 0 open-model shootout benchmarking, remote GPU job orchestration, anti-artifact instrumentation checks, and declarative JSON multi-track stem packaging.
---

# music-produce

Use this skill to execute controlled open-source audio generation workflows without overloading lightweight local laptops or locking into paid commercial software.

## Reference

- [`references/open-model-shootout.md`](references/open-model-shootout.md) — Phase 0 blind shootout protocol, remote GPU blueprint, artifact failure modes, and declarative multi-track JSON schema.
- Producer agent: [`../../agents/music-producer.md`](../../agents/music-producer.md)
- Next stage: [`../music-master/SKILL.md`](../music-master/SKILL.md)

## Workflow

1. **Enforce remote-first open-model execution**  
   Keep heavy inference on remote/cloud GPUs (e.g., scripted containers with pinned open-source model checkpoints, seeds, and VRAM ceilings). Never push paid SaaS tools by default or force multi-GB neural weights onto thin laptops.
2. **Run Phase 0 Open-Model Shootout before bulk production**  
   Whenever starting a new album batch—or when emotion, vocal naturalness, or rhythmic flow falls short—run 2–3+ current SOTA open-source candidates on the **exact same reference lyrics, section tags, BPM, key, and style prompt**. Keep outputs anonymized (`candidate_a`, `candidate_b`, `candidate_c`) for blind listening.
3. **Screen for neural artifacts before locking a model/take**  
   Check every shootout render for:
   - Vocal gender or F0 register drift across sections
   - Robotic autotune warble or metallic formant buzz
   - Stem bleed (drums/reverb leaking into dry vocal stems)
   - 2.8–4.5 kHz harshness, piercing sibilance, or thin bowed-string artifacts in dense high-BPM mixes
4. **Export declarative multi-track studio bundles**  
   Package each approved track as a declarative JSON studio config referencing:
   - Separated stems (e.g., `vocals`, `drums`, `bass`, `keys`, `guitar`, `strings`, `fx`)
   - Synchronized `.lrc` (line-level or word-level)
   - Optional MIDI / tempo map
   - Track gain, pan, bus sends, and target lossless FLAC master settings
5. **Keep personal assets out of git**  
   Verify `.gitignore` excludes raw prompts, rendered audio stems, model checkpoints, and personal listening profiles before writing any repository artifacts.
6. **Hand off to mastering**  
   Pass the locked stems, `.lrc`, and declarative JSON config into [`../music-master/SKILL.md`](../music-master/SKILL.md) for 24-bit 96 kHz / 192 kHz FLAC mastering and `audio_qc.py` validation.

## Exit Criteria

- Phase 0 shootout completed and winning model/seed justified with blind-listening notes (for new batches or vocal/flow regressions).
- Zero unmitigated harsh/codec-prone instrument prompts remaining.
- Declarative multi-track JSON bundle references valid relative paths for stems, `.lrc`, and optional MIDI.
