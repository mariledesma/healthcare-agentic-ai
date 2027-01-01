# Solo development results · January 1

**Context calibration.** Prespecification 9457ef5. Six invented 12-line records share one template. A supplied index points to the target. Affirmative, paraphrased, negative, hedged, indirect and ambiguous assertions vary along with position. This is a source-use check, not agent retrieval or a representative clinical sample. The conflict test remains in [the earlier ten-state comparison](typed.md).

| Method | Correct polarity | Correct with exact source ID, finding and quotation |
|---|---:|---:|
| Lexical with supplied line | 3/6 | No generated citation |
| Sonnet 5.5 | 6/6 | 6/6 |
| MedGemma 1.5 4B | 4/6 | 0/6 |

Lexical nonmatches default to unknown, yielding two correct uncertain outcomes without proving semantic interpretation. MedGemma omitted the finding prefix in two quotes with correct IDs and returned three incorrect IDs. On the final item it returned an exact citation but interpreted uncertain performance as explicit denial. No truncations. The agent's potential benefit lies in interpreting and grounding language. Selection and end-to-end clinical benefit remain untested by this calibration.

Sonnet used six batch results, 4,213 input and 296 output tokens, zero cache or reasoning usage reported, $0.005693 using [Anthropic pricing](https://platform.claude.com/docs/en/about-claude/pricing). Local 1,613 input and 220 generated tokens in 65.86 seconds. Add the context charge and $0.083612 prior batches to serial ledgers. Estimated cumulative $2.002651, remaining $2.997349 from $5. No outstanding jobs.

**Offline paired replay.** Earlier SEEK histories, six per generator, shared template, 10,000 history draws seed 42. On compact MedGemma proposals event verification released 0/3 unsupported versus 2/3 citation-only, difference −66.7 percentage points (descriptive percentile interval −100 to 0). Retention was 2/3 versus 3/3 for citation, plain and rubric, −33.3 points (−100 to 0). Both LLM reviewers blocked both unsupported approvals. On Sonnet raw proposals all four retained 2/3 and released 0/3. There were no unsupported Sonnet approvals to veto. Zero-difference intervals are degenerate. These data cannot establish superiority. The tracker previously achieved 6/6, and generic and typed recovery tied in the four-state diagnostic. Neither primary effects nor explanation validity are estimated here.

Run offline from the project root.

```sh
python -m research.context_score | diff - results/radiology/context_trial/score.json
python -m research.solo_replay | diff - evaluation/solo/development_replay.json
python -m research.primary_ready
```
