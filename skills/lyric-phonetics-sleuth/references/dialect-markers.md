# Dialect Markers & Diachronic Dating Reference

## 1. Singing-Voice Neutralization Caveats

- **Neutralization bias:** Anglophone rock, pop, and folk vocalists routinely adopt "Mid-Atlantic" or General American singing targets (e.g., British singers dropping non-rhoticity or tapping `/t/`, Canadian singers suppressing mild raising).
- **Asymmetry of evidence:**
  - *Positive regional markers* (e.g., unreduced Southern `/aɪ/` monophthong `[aː]`, distinct Scottish uvular/trilled `/r/`, broad-A BATH `[ɑː]`, clear Canadian raising `[ʌɪ]` before voiceless consonants) are **strong evidence**.
  - *Neutral General American realizations* **exclude** heavy broad regional accents in that performance, but **do not rule out** an educated speaker from New England, the Pacific Northwest, the Midwest, California, or Canada singing in a neutral style.
- **Distinguish phonetic vs. stylistic:** Long held notes lengthen diphthongs; melisma or heavy reverb blurs final stops (`/t/`, `/d/`) and nasalized `/nt/` clusters.

---

## 2. Core Phonological Diagnostic Table

| Feature | Diagnostic Words | Key Variants & Interpretation |
| :--- | :--- | :--- |
| **Rhoticity (coda `/r/`)** | *born, star, year, where, sailors* | `[ɹ]` / `[ɚ]` present → North American, Irish, Scottish, or Southwest England (or intentional US singing style). Dropped `[bɔːn, jɪə]` → Non-rhotic UK (RP/Estuary), Aus/NZ, or traditional Eastern New England / NYC. |
| **Alveolar flapping & `/nt/` nasalization** | *water, wanted, better, lanterns, winter* | Flapped `[ɾ]` or nasalized `[ɾ̃]` (`wanted` → `[ˈwɑɾ̃ɪd]`, `lanterns` → `[ˈlænɚnz]`) → Strong **North American** marker (US/Canada), rare in traditional UK singing unless mimicked. |
| **TRAP–BATH split** | *pass, dance, can't, half, laugh* | Fronted `[æ]` → General American / Canadian / Northern England. Backed long `[ɑː]` → Southern British English, Aus/NZ, or conservative Eastern New England. |
| **LOT–THOUGHT (cot–caught)** | *got, not, lot* vs. *caught, walk, dawn* | Merged `[ɑ]`/`[ɒ]` → Western US, Canada, Northern New England, Scotland. Distinct `[ɑ]` vs. `[ɔ]` → Mid-Atlantic, NYC, South, Inland North, Southern England. *(Careful: weak contrast in fast singing.)* |
| **PIN–PEN merger** | *pin/pen, him/hem, sense/since* | Both realized as `[ɪ]` before nasals (`[sɪns]` for *sense*) → **US South / South Midland** or AAVE. |
| **PRICE monophthongization** | *my, time, night, island, collide* | Monophthong `[aː]` before voiced consonants or word-finally → **Southern US / Appalachian / AAVE**. Full glide `[aɪ]` → General American, UK, Canada. |
| **PRICE / MOUTH Canadian raising** | *night, like, light* / *out, house, about* | Raised onset `[ʌɪ]` or `[ʌʊ]` before voiceless stops (`/t, k, p, s/`) → **Canada**, Upper Midwest, or Tidewater/Philadelphia (for MOUTH/PRICE respectively). |
| **GOOSE / GOAT fronting** | *you, too, school* / *go, home, know* | Heavily fronted `[yː]` / `[əʉ]` → California, Southern US, or modern Southern England / Aus/NZ. |
| **HAPPY-tensing & `ing` fronting** | *city, crazy* / *running, coming* | `[ɪn]` (`-in'`) is stylistically broad across folk/country/rock; check whether it aligns with other casual dialect cues. |

---

## 3. Four-Layer Diachronic Dating Rubric

When estimating a song's composition/recording window from its lyrics:

1. **Hard Floor (*Terminus Post Quem*):**
   - Named products, technologies, slang coined in a known year, historical events, or published books/films referenced unambiguously.
   - *Rule:* Only claim a hard floor if the phrase/referent genuinely did not exist earlier.
2. **Soft Cultural / Print Spike:**
   - Collocations whose usage jumped sharply in a specific decade (check via `ngram_date.py`) due to a bestseller, news cycle, or social movement.
   - *Rule:* Frame as a **probabilistic boost**, never an impossibility proof before that year.
3. **Idiomatic Register Window:**
   - Metaphorical habits characteristic of a musical era (e.g., 1960s cosmic/pastoral imagery vs. 1980s psychological/existential tropes vs. 1990s slacker irony vs. 2000s+ digital/brand-name realism).
4. **Soft Ceiling (Absence of Anachronisms):**
   - Absence of post-1990s/2000s conversational markers, internet/mobile vocabulary, or contemporary pop-culture references constrains the upper bound, especially when corroborated by analog tape/arrangement artifacts.
