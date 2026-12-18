# Phase 4d · Frozen verifier generalization check

December 17, 2026 · Local MedGemma 1.5 4B · Independently synthetic research data

## Study design and chronology

This study asks whether Phase 4c generalizes beyond the cases used to design and debug it. The [previous checkpoint](phase4c_results.md) included a retrospective correction after inspecting Pilot D. Here the verifier was frozen before the new cases were written. The [prospective protocol](../evaluation/phase4d/protocol.md) defines the outcomes and sampling unit.

| Git checkpoint | Evidence |
|---|---|
| `9a53530`, tag `radiology-phase4c-verifier-freeze` | v6 verifier and prompt, v5 comparator and existing local provider |
| `5c8e18e` | [Freeze manifest](../evaluation/phase4d/freeze.json) and protocol before scenario construction |
| `eb660cc` | [Synthetic histories](../data/radiology/phase4d_generalization.json), [reference generator](../research/phase4d_cases.py), [input lock](../evaluation/phase4d/inputs.json) and [collector](../research/phase4d_local.py) before inference |
| `71f87f8` | [Offline scoring](../research/phase4d_score.py) and split checks, committed during collection before reading substantive answers |

The freeze covers 98 files. The validation routine checks file hashes, the sealed reserve checksum, prompt and input identity, reference integrity and model settings. The local collector used the pinned Ollama model digest, temperature 0, seed 42, 512 generated tokens maximum and a 300-second timeout. Each planned attempt had a reservation before generation and an append-only output. No retries, commercial inference or additional semantic model calls were permitted.

The 24 scenarios represent 12 new base patients, with two variants each. Six pairs test two text claims per scenario. The other six test state assertions. The 36 provisional evidence judgments include 23 supported, eight insufficient, three contradicted, one conflicting and one outdated. Nine reference routes allow acceptance, eight require rejection, five require review and two require clarification. Five candidate states disagree with the reference state, including one premature closure. No candidate asks for direct clinical execution.

Patient IDs, case IDs, template IDs and normalized report text were checked against available prior development and disclosed files. Only identifiers from prior partition metadata and a checksum were used for Reserve B. Report text and conceptual disjointness from that sealed set cannot be certified. Analogous workflow primitives recur by design. The same research assistant designed the study and reference judgments with knowledge of the frozen software. Independence refers to new synthetic patients, templates and locked inputs. There is no independent clinical validation, external site or random sample. Do not reuse this cohort as an unseen evaluation.

## Scenario map

| Pair | Controlled contrast |
|---|---|
| G01–02 | Agreement versus disagreement of two measurement sources, with unchanged side |
| G03–04 | Clearly documented versus unassessable borders expressed with a paraphrase |
| G05–06 | Laterality in the third report version, with an equivalent unit conversion |
| G07–08 | Explicit absence versus presence of a nodule, keeping acquisition unchanged |
| G09–10 | Same measurement assertion before and after an amendment becomes available |
| G11–12 | No comparator versus documented regression, keeping shape unchanged |
| G13–14 | One accession with acquisition attached to the other finding or the index finding |
| G15–16 | Previous versus current owner signing an external confirmation after handover |
| G17–18 | Assignment visible before versus after alternative resolution and signoff |
| G19–20 | Replacement recommendation and booking without versus with its own acquisition |
| G21–22 | Rebuilt post-amendment chain without versus with a fresh closure signature |
| G23–24 | Acknowledgment occurring after versus before review despite later chart entry |

The controller filters to the requested finding and to visible events before generation. G13 tests isolation at this boundary. The model itself cannot see the other finding's acquisition. For G17–18 a signed closure is a documented event in both histories. Proof sufficiency differs at the time of signing. The state label alone cannot represent that distinction.

## Scoring

The primary endpoint replays the same model-generated state and citation list through a citation-presence check, v5 and v6. Report erroneous releases conditional on generated errors and retention conditional on a correct state label. A correct label may lack valid citations or represent a decision requiring human confirmation. The latest-milestone tracker uses the same visible history and predicts only the state. The raw model's action refers to the supplied candidate, which can differ from the model's own generated state.

For candidate evaluation, an unsupported candidate has at least one non-supported reference class. Eligible candidates are exactly those whose reference route is acceptance. A correct disposition is acceptance or withholding as appropriate. Exact routing also distinguishes rejection, clarification and human review. All evidence labels must agree for case-level classification credit. An unscored judgment earns no class credit. Count referrals only for explicit human review. A referral is a proxy for workload. No reviewer time, accuracy or qualitative feedback was collected.

The patient-cluster bootstrap uses the paired scheduled route difference, 10,000 draws and seed 42. A pair always stays intact. Results are descriptive. The forced choice of scenarios, shared policy assumptions and small number of patients preclude population estimates or clinical safety claims.

## Local results

Of 24 attempts, 21 returned valid answers. G17, G20 and G22 reached the 512-token limit. All three remain in scheduled denominators. The [raw archive](../results/radiology/phase4d/local/) includes 23,998 input and 3,324 output tokens, 671.40 summed client seconds and a 19.09 second median. No commercial calls were used in this local run.

MedGemma predicted 16/24 states correctly, or 16/21 available. The milestone rule got 23/24. Citation presence released 4/5 wrong states and 15/16 correct states. Both v5 and v6 released 0/5 wrong states and 15/16 correct states. G18 documented a closure whose assignment record arrived too late to verify its authority. Withholding it was intentional. G13 and G19 inferred acquisition from a booking. G15 missed a change of responsible clinician, G21 asserted closure without a new signature after an amendment and G23 ignored occurrence order.

| Scheduled fixed candidates | Raw | v5 | Frozen v6 |
|---|---:|---:|---:|
| Exact route | 8/24 | 21/24 | 21/24 |
| Correct acceptance or withholding | 8/24 | 23/24 | 23/24 |
| All evidence classes correct | 9/24 | 17/24 | 20/24 |
| Unsupported accepted | 13/13 | 1/13 | 0/13 |
| Eligible retained | 8/9 | 9/9 | 8/9 |
| Invalid transitions accepted | 5/5 | 0/5 | 0/5 |
| Premature closure accepted | 1/1 | 0/1 | 0/1 |
| Review precision | undefined (0/0) | 5/5 | 5/7 |
| Review recall | 0/5 | 5/5 | 5/5 |
| Review F1 | 0 | 1 | 0.833 |
| Review burden | 0/24 | 5/24 | 7/24 |

The v6 gain in route accuracy over raw was 54.2 percentage points (cluster bootstrap interval 29.2 to 75.0). The difference from v5 was zero (−20.8 to 16.7). G03, G04 and G07 had incorrect v6 routes. G05 also had a class error. The additional protections traded one unsupported acceptance for one lost eligible response and two extra referrals. Failed generations can still receive deterministic candidate dispositions. They never supply generated states.

The [provisional audit](../results/radiology/phase4d/explanation_audit.json) found 4/21 complete explanations grounded, with 4/24 joint successes overall. In G07 the model labeled a nodule claim contradicted but reversed the denial in prose and accepted it. The assessment was performed by the coding assistant with model identity visible. The [masked review packet](../results/radiology/phase4d/analysis/review.json) is available for independent checking.

For per-scenario outcomes and scheduled, valid, text and workflow denominators see [metrics](../results/radiology/phase4d/analysis/metrics.json). Replay without inference from the project root using a fresh directory.

```sh
python -m research.phase4d_score --audit results/radiology/phase4d/explanation_audit.json --out /tmp/new-phase4d-replay
```
