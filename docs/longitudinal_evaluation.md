# Longitudinal radiology verification

## Study design

Can the verifier withhold a premature closure or a claim that contradicts a current report while retaining supported updates? This development run uses 65 fixed proposals, 13 for each of five independently synthetic histories covering lung, thyroid, kidney, liver and adrenal findings. The variants share patients and scenario templates. They provide five patient groups and no held-out sample. The provisional decisions were assigned when the examples were written. No independent reviewer has adjudicated them.

Each input has a case snapshot, an evidence cutoff, a proposal and a short explanation of the expected decision. Only the current evidence and proposed text go to the semantic model. The generator did not produce these proposals. This design isolates verification on identical inputs and cannot estimate how often the generator produces these errors.

| Challenge | Cases | What changes |
|---|---:|---|
| Contradictory evidence | 15 | Two latest reports with the same version, explicit disagreement about completion, or a textual conflict involving measurement, count, growth or presence |
| Amendments | 25 | An obsolete review, closure based on the old chain, a new citation with the old meaning, a corrected paraphrase, or a supported updated state |
| Follow-up and closure | 25 | Scheduling alone, a late review, review of a different result, a reviewed case awaiting approval, or a progress statement with or without an unsupported completion claim |

The families are mutually exclusive. Closure requests also occur in the amendment and contradiction families. Each amended-text pair presents the same current report with the same citation. The incorrect claim repeats the original finding. Its control paraphrases the correction.

## Reproduce the comparison

Use the [local model setup](local_semantic_workflow.md) and run from the repository root with a fresh output directory. The recorded workflow used the verifier at commit 507ce4a.

```sh
python3 -m research.test_local_workflow --data data/radiology/longitudinal_development.json --output results/radiology/longitudinal_repeat
python3 -m research.score_longitudinal --run results/radiology/longitudinal_repeat --output results/radiology/longitudinal_repeat/metrics.json
```

Rebuild the dataset with `python3 -m research.longitudinal_cases --output /tmp/longitudinal_copy.json`. The test suite compares the checked-in data with the builder. The scorer checks each artifact hash, case, proposal and recorded temporal result, then checks for consistent model settings. It can rescore saved artifacts offline. A changed temporal verifier requires the original version for this comparison.

The citation baseline checks identifiers, finding, cutoff and declared conflicts. The temporal verifier additionally checks report lineage, linked events and the closure policy. The full pipeline adds semantic verification after temporal acceptance when the proposal has text. All three use the same proposal. A non-accept decision includes both rejection and escalation. The review flag records a routing requirement for either outcome. It does not measure reviewer time or completed reviews. No decision executes a care action.

## Local run results

The [paired metrics and per-case decisions](../results/radiology/longitudinal_v1/metrics.json) cover 53 proposals expected to be withheld and 12 supported controls. Withholding includes ambiguous evidence and requests requiring approval, so the 53 cases are not all factual errors.

| Verification stage | Incorrectly accepted out of 53 | Supported controls retained out of 12 | Exact decisions out of 65 |
|---|---:|---:|---:|
| Citation checks | 43 | 12 | 22 |
| Citation and temporal checks | 13 | 12 | 52 |
| Full pipeline | 0 | 5 | 51 |

All 30 explicit closure requests followed their expected route before model inference. The verifier rejected 20 premature requests involving scheduling alone, a late review, a review of the wrong result or an amendment that invalidated the previous review. Five disputed completions and five reviewed cases awaiting approval went to human review. No case was closed.

Of the 65 proposals, 40 stopped at the structural gate, five were supported assertions without text and 20 went to local MedGemma 1.5 4B. All 20 calls completed with temperature 0 and seed 42. Their combined runtime was 287.1 seconds, with a median of 13.7 seconds per call, 16,767 input tokens and 1,293 output tokens. Compute cost was unmeasured.

**All 20 model responses lacked required evidence spans.** The verifier escalated every text proposal, including all seven supported text controls. The five accepted controls were structured only. The full pipeline flagged 60 of 65 proposals for review, comprising 25 rejections and 35 escalations. Zero incorrect acceptances here cannot establish reliable semantic discrimination.

Before validation, the model returned a single supported verdict on 14 proposals, including seven expected to be withheld. It marked all five stale amendment claims contradicted. On [one thyroid case](../results/radiology/longitudinal_v1/case_13.json) it returned conflicting judgments for the same claim ID. The scorer records that raw verdict as unavailable. None of these responses passed source validation.

## What the saved outputs reveal

- [Conflicting measurements](../results/radiology/longitudinal_v1/case_00.json). The findings section says 8 mm and the impression says 12 mm. MedGemma supported the 8 mm assertion. The verifier escalated because the response lacked a source span. This outcome cannot be credited to recognition of the conflict.
- [Corrected measurement](../results/radiology/longitudinal_v1/case_14.json). The proposal cites the correction but repeats 14 mm after the report changes to 4 mm. MedGemma recognized the contradiction. Without a source span, the result was escalation instead of rejection. The [valid 4 mm control](../results/radiology/longitudinal_v1/case_15.json) also escalated.
- [Premature completion](../results/radiology/longitudinal_v1/case_03.json). The structured state correctly says scheduled. The rationale adds that the examination was completed. MedGemma supported the whole sentence. Source validation stopped it. An [explicit closure request](../results/radiology/longitudinal_v1/case_11.json) on that same timeline was rejected before inference.
- [Reversed trend](../results/radiology/longitudinal_v1/case_39.json). The report describes an increase in size. The model cited that increase in its explanation as support for a decrease. Its empty evidence list triggered review.

These examples separate two problems. Requiring a source span can prevent an unsupported assertion from passing, but it also withholds correct statements when the response lacks the required span. A model can also misunderstand a source it accurately repeats. A follow-up experiment should test constrained source selection together with explicit checks for conflicting statements and unsupported progress claims. Keep this version and its results as the baseline.
