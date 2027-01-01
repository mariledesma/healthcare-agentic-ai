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

## Matched wording extension · January 1, 2027

Design 3e581f5 preceded collection. [Inputs and outcome definitions](../evaluation/solo/wording.json), [individual results](../results/radiology/wording/analysis.json), [draft](../manuscript/ichi.tex). Eight new synthetic assertions each have two phrasings within a ten-line distractor chart. Position varies by pair and stays fixed within a pair. All methods know the target line. Lexical extraction gets the line alone. Both model conditions receive the whole indexed chart. One template and intended synthetic labels limit interpretation. Do not pool with the six earlier records or infer selective retrieval.

| Method | Original | Reworded | Correct on both | Strict reconstruction |
|---|---:|---:|---:|---:|
| Lexical | 8/8 | 3/8 | 3/8 | — |
| MedGemma direct | 8/8 | 7/8 | 7/8 | — |
| MedGemma structured | 7/8 | 5/8 | 4/8 | 0/16 |
| Sonnet direct | 8/8 | 8/8 | 8/8 | — |
| Sonnet structured | 8/8 | 7/8 | 7/8 | 15/16 |

Each method's invariant count equaled its both-correct count. Descriptive percentage-point differences and percentile 95% intervals resample eight wording pairs, 10,000 draws with seed 42. Sonnet direct minus lexical +31.25 [12.5,43.75], local direct minus lexical +25 [6.25,43.75]. Structured minus direct was −6.25 [−18.75,0] for Sonnet and −18.75 [−43.75,6.25] locally. These intervals do not account for template reuse. No superiority claim.

Both direct models exceeded the supplied-line lexical heuristic on rewordings. Lexical missed all three rephrased affirmatives and both rephrased denials, mapping them to unknown. Its uncertain matches may reflect default behavior. On W11, direct Sonnet affirmed acquisition, structured Sonnet was uncertain and direct MedGemma denied it. Availability of a requested series on a workstation is an indirect cue with debatable equivalence. Retain the planned affirmative label. Strict reconstruction requires correct polarity, event, ID, finding and exact quote. MedGemma missed 14 source IDs, 14 finding codes, one quote and one event type (overlapping). Some replies put a finding in the source field. Semantic understanding and schema binding are separable. No malformed or truncated responses in 64.

Sonnet 5.5 Batch 32/32 complete in about 61 s elapsed, 20,310 input, 1,094 output, zero cache and thinking tokens reported. US$0.025780 at [Batch prices](https://platform.claude.com/docs/en/about-claude/pricing). Prior standard ledgers $1.913346 plus prior batches $0.089305 and this batch give $2.028431 estimated total. No unsettled generation found. Remaining $2.971569 assumes $5 and no outside activity. MedGemma 1.5 4B via Ollama, 32/32 completed, 7,470 input, 950 output, 232.08 summed seconds. Batch wall time and serial inference time are not comparable.

Offline reproduction from the project root with the research environment active

```sh
python -m research.wording_score | diff - results/radiology/wording/analysis.json
python -m research.solo_run | diff - evaluation/solo/primary_candidate.json
tectonic manuscript/ichi.tex
```
