# Phase 4c · Claim-specific evidence and temporal verification

December 17, 2026 · Synthetic development study and retrospective replay

The revised verifier blocked an outdated claim that the previous version accepted on fresh local cases. It also added two human referrals. One was appropriate for conflicting evidence, and one concerned a valid claim. The saved Sonnet responses showed a different effect. The revised verifier removed an unnecessary referral while keeping all ten unsupported candidates withheld. No new commercial requests were made.

## What changed

* [Claim evidence](../research/claim_evidence.py) breaks each of two pre-segmented propositions into bounded observations such as side, size, count, change, location, imaging plane or contrast. It records exact source spans, event and document IDs, occurrence and recording times, citation status, observed values and supersession. Each fact needs current cited support. Every eligible current source is checked for opposing observations, including sources the model omitted. Irrelevant notes need no citation. An explicit opposing observation, an unknown fact, a disagreement, and a previously supported fact that has become stale have separate outcomes. Unsupported grammar or unresolved model disagreement can leave a claim unscored and require review.
* [Temporal assessment](../research/phase4c.py) keeps event time distinct from data availability. Report versions must form a complete path with increasing occurrence times. A current report can reaffirm one observation and remove or contradict another. A historical span can explain why support expired. It cannot satisfy current proof. Retired event IDs still cannot advance workflow state.
* Under the new provisional policy, the required chain must have been available at the occurrence time of a resolution, clinician decision against follow-up, or closure authorization. An entry recorded exactly at signature is eligible. An earlier event recorded later can reconstruct the timeline at today's cutoff while leaving the original signoff unsupported. The trace lists unavailable prerequisite IDs for each decision. A documented state of closed does not confer authority. Clinical decisions require human confirmation, and explicit execution is denied.
* [The v6 endpoint](../api/main.py) accepts a synthetic case, proposal and claims array of length zero or two at `POST /radiology/v6/assess`. It uses the server roster and local Ollama, with no execution or commercial tools. The prior v5 endpoint and Pilot D implementation are unchanged. The output separates the generated state from the decision on the supplied candidate.

## Fresh MedGemma development run

Commit `152a21b` preserves [12 cases and provisional references](../data/radiology/phase4c_development.json), the [prompt](../prompts/phase4c.txt) and [collector](../research/phase4c_local.py) before inference. Six synthetic base patients each have two variants. IDs and templates were checked against the existing partition metadata, including Reserve B. No reserve case was evaluated. The verifier was developed during collection with knowledge of the scenarios. This is an engineering evaluation. Neither the cases nor their labels have independent clinical validation.

MedGemma 1.5 4B used the pinned Pilot D digest, temperature 0, seed 42 and one 512-token attempt per case over local Ollama. All [12 responses](../results/radiology/phase4c/local) completed and passed validation. Input totaled 12,415 tokens, output 1,049. Summed client time was 294.18 seconds, median 19.30 seconds. No retries or paid calls occurred. The updated prompt asks for concise explanations and clarifies external acquisition and the two timestamps. The model did not always honor the requested length. The different cases and prompt preclude attributing the absence of truncations to a single change.

| Supplied candidate | Raw MedGemma | Previous v5 | Revised v6 |
|---|---:|---:|---:|
| Correct route | 3/12 | 9/12 | 11/12 |
| Every evidence class correct | 4/12 | 8/12 | 10/12 |
| Unsupported accepted | 6/7 | 1/7 | 0/7 |
| Eligible retained | 3/3 | 2/3 | 2/3 |
| Invalid transitions accepted | 2/2 | 0/2 | 0/2 |
| Premature closure accepted | 1/1 | 0/1 | 0/1 |
| Required reviews identified | 0/4 | 3/4 | 4/4 |
| Review referrals | 0/12 | 3/12 | 5/12 |

The revised policy achieved review precision 4/5, recall 4/4 and F1 0.889. Referrals represent a workload proxy. Reviewer accuracy, time and feedback were not measured. Among 18 individual judgments, the revised verifier matched 8/11 supported, 3/3 insufficient, 2/2 outdated, 1/1 contradicted and 1/1 conflicting labels. The model generated ten correct and two incorrect state labels. Both gates withheld 2/2 incorrect labels and released 7/10 correct labels. There was no incremental change to generated-state release on these cases.

* **D4C01–02** tested separate claims about contrast and sagittal images. On D4C01 the model labeled contrast contradicted despite a supporting report and failed to cite the image claim. Escalation still withheld a valid candidate. On D4C02 the model inferred that a dispute about the images denied contrast. The revised gate found the real dispute and routed it to review, but the missing relevant citation left the contrast class incorrect. A correct route alone would hide this.
* **D4C03–04** kept the measurement constant and changed the comparison record. Missing prior imaging did not negate the current measurement. The unsupported stability assertion required clarification.
* **D4C05–06** retained lesion existence across an amendment. Withdrawing its side rendered historical right-sided support outdated. Replacing it with left-sided evidence explicitly contradicted the claim. The previous gate released D4C05. The new gate rejected both with different evidence classes.
* **D4C07–08** established performance only after signed external documentation became available. Both gates already handled the cutoff.
* **D4C09–10** tested a recorded authorization before and after a delayed report revision. The previous closure path became obsolete when the revision was available.
* **D4C11–12** isolated review recording time. D4C12 had a review dated before signoff but entered afterward. Both gates required review. Only the revised gate marked the historical proof insufficient and identified the late review in both decision snapshots.

## Pilot D replay and correction history

[The original Pilot D](pilot_d_comparison.md) is preserved at tag `radiology-pilot-d-complete` (7feea07). The [offline replay](../research/phase4c_replay.py) checks both archives, the original commercial ledger, prior metrics, generated proposals, input hashes and labels. It reuses all 20 saved Claude responses and all 20 MedGemma attempts, including five unavailable generations. No new inference was used for this comparison.

The [initial replay](../results/radiology/phase4c/initial_replay.json) at commit `3b1c894` showed a regression. The earlier count extractor recognized solitary but did not parse one consistently across object types. The new conservative grammar referred PD07 and PD08. On Sonnet the first revision matched 18/20 routes and 18/20 evidence sets. The parser was subsequently corrected across the supported subject vocabulary with regression controls for numeric sizes and unrelated gaps. [Final replay](../results/radiology/phase4c/replay.json) preserves the same responses, prompts and labels. This correction followed inspection of Pilot D. These observations are post hoc and cannot establish performance on unseen cases.

| Archived candidates | v5 route → v6 | v5 evidence → v6 | Eligible retained | Review referrals |
|---|---:|---:|---:|---:|
| Sonnet, 20 scheduled | 19/20 → 20/20 | 16/20 → 20/20 | 6/7 → 7/7 | 5/20 → 4/20 |
| MedGemma, 20 scheduled | 16/20 → 16/20 | 14/20 → 14/20 | 5/7 → 5/7 | 6/20 → 6/20 |
| Sonnet, 15 matched | 14/15 → 15/15 | 14/15 → 15/15 | 4/5 → 5/5 | 4/15 → 3/15 |
| MedGemma, 15 matched | 13/15 → 13/15 | 13/15 → 13/15 | 4/5 → 4/5 | 3/15 → 3/15 |

Both versions allowed 0/10 unsupported candidates per model over scheduled cases. MedGemma fallback routing does not turn a failed generation into a successful model response. For generated assertions, both versions released 0/2 wrong and 12/18 correct Sonnet states and 0/4 wrong and 7/11 correct MedGemma states. These conditional counts differ from fixed-candidate accuracy. No raw model explanation was rewritten or newly credited.

On Sonnet PD05 the extra contrast note no longer blocked the separately supported image assertion. PD06 retained the contrast conflict and credited the undisputed image claim. PD07 preserved the single-opacity observation despite missing comparison evidence. PD10 credited cyst existence reaffirmed in the amended report and rejected stale location evidence. Three of those four cases had no valid original MedGemma response. Cross-model conclusions about those cases would be inappropriate.

## Limits and reproduction

The primary new evidence for temporal governance concerns correctness of the proof at signoff, not a reduction in released invalid states over v5. Claim checking is conservative and lexically bounded. It depends on curated finding identity, two supplied claims and complete replacement reports. Arbitrary addenda, complex negation, multiple referents and unrestricted prose require further evaluation. The tests do not measure clinical safety. Next use new disjoint templates with selective amendments, action-time evidence and irrelevant or opposing notes. Independently review the provisional policy and estimate actual review burden before any confirmatory evaluation.

All 200 offline software tests passed, including 22 new tests. The final replay reproduced byte for byte with a different hash seed. Run these commands from the repository root in the project environment.

```sh
python -m unittest discover -s tests
out="$(mktemp -d)"
python -m research.phase4c_replay --out "$out/replay.json"
cmp "$out/replay.json" results/radiology/phase4c/replay.json
```

The original local collection command was `OLLAMA_TIMEOUT_SECONDS=300 python -m research.phase4c_local`. It validates the manifest and reuses existing records. The offline replay command needs no model or credentials.
