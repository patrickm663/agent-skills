---
name: lyric-phonetics-sleuth
description: >-
  Transcribe audio files (MP3/WAV) into structured Markdown lyric markup with
  uncertainty flags, broad IPA contours, mondegreen/alternate-title variants,
  phonological dialect and vocal profiling, and diachronic phrase era-dating.
  Use when analyzing unidentified songs, lostwave recordings, or vocal accents.
---

# Lyric Phonetics Sleuth

Turn any degraded or unidentified song recording (`.mp3`, `.wav`, `.flac`, `.ogg`) into an evidence-disciplined Markdown dossier combining **annotated lyrics**, **mondegreen-resistant phonetic variants**, **phonological dialect profiling**, and **diachronic phrase era-dating**.

## Core Rules

1. **Mark ambiguity explicitly**: Never silently guess masked words. Wrap uncertain syllables/words in `[word?]` and add `*(alt: "...")*` for plausible mondegreens.
2. **Respect singing-voice neutralization**: Pop, rock, and folk singing neutralizes many local dialect traits toward General American or standard broadcast norms. State what is *positively audible* and what is *ruled out*, without over-claiming a narrow city from neutral speech.
3. **Separate phonology from cultural geography**: Accent clues belong in the Phonological section; proper nouns, slang, or local landmarks belong in Lexical & Cultural-Geography Clues.
4. **Distinguish hard floors from soft spikes**: When dating lyrics, never treat a cultural peak or print surge as a hard *terminus post quem* unless a specific dated event, person, or technology could not exist earlier.

## 5-Step Workflow

### Step 1: Listen & Transcribe with Structure
Read the target audio file directly with `read_file`. Produce section-by-section Markdown markup (`[mm:ss–mm:ss]`) noting instrumentation cues, vocal harmony layers, and `[word?]` uncertainty flags.

### Step 2: Broad IPA & Mondegreen Title Expansion
For ambiguous lines and chorus hooks:
- Sketch broad IPA + primary stress contour for masked phrases so phonetic equivalents aren't missed.
- Generate **4–8 alternate title / search-phrase variants** (non-hook standout lines, homophones, reduced consonant clusters) for Copyright Office, ASCAP/BMI, Discogs, or archive searches.

### Step 3: Phonological & Vocal Profiling
Consult [references/dialect-markers.md](./references/dialect-markers.md) and score only features clearly audible in the recording:
- Vocal range, timbre, vibrato, and stylistic era/genre register.
- Core phonological diagnostics: **rhoticity**, **alveolar flapping / `/nt/` reduction**, **TRAP–BATH**, **LOT–THOUGHT**, **PIN–PEN**, **PRICE / MOUTH** diphthongs, and **GOOSE / GOAT** fronting.

### Step 4: Diachronic Phrase & Era-Dating
Extract 4–8 distinctive multi-word collocations, idioms, slang terms, or cultural references from the lyrics. Run [scripts/ngram_date.py](./scripts/ngram_date.py) to check historical English print trajectories:

```bash
~/.agents/skills/lyric-phonetics-sleuth/scripts/ngram_date.py \
  --start 1940 --end 2019 \
  "phrase one" "phrase two" "phrase three"
```

Use `--json` for machine-readable decade breakdowns. Cross-check Ngram trajectories with real-world cultural/historical floors (and web search if a proper noun or book/film title appears), then combine lexical dating with audible production cues (synth timbres, reverb, drum gating, mastering style) into a bounded era window.

### Step 5: Save or Present Reusable Dossier
Format output using the template below. When asked to save, write `<song_slug>_lyrics_and_voice_analysis.md` alongside the audio or in the active project directory.

## Reusable Markdown Output Template

```markdown
# Lyric Transcription & Linguistic Voice Analysis: `<filename>`

- **Source file:** `<path>`
- **Date:** `<YYYY-MM-DD>`
- **Audio quality:** `<brief mix/noise assessment>`
- **Confidence notation:** `[word?]` = plausible mondegreen / partially masked syllable

## 1. Annotated Lyrics (Markdown Markup)
### [0:00–...] <Section>
...

## 2. Linguistic & Vocal Analysis
### A. Vocal Profile & Delivery
### B. Phonological & Dialect Markers
*(Caveat: singing voice neutralizes many local features...)*
| Feature | Audible Realization | Diagnostic Takeaway |
| :--- | :--- | :--- |
- **Phonological Verdict:** ...
### C. Lexical & Cultural-Geography Clues

## 3. Alternate Title & Registry Search Variants
- ...

## 4. Diachronic Phrase & Era-Dating Analysis
| Lyrical Phrase / Motif | Earliest Attestation (Hard Floor) | Mainstream Print / Cultural Peak | Dating Strength & Caveat |
| :--- | :--- | :--- | :--- |
- **Combined Lexical + Acoustic Era Estimate:** ...
```
