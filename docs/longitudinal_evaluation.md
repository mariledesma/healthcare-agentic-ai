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

Use the [local model setup](local_semantic_workflow.md) and run from the repository root with a fresh output directory. The original baseline used the verifier at commit 507ce4a. Running these commands on the current branch evaluates the revised verifier.

```sh
python3 -m research.test_local_workflow --data data/radiology/longitudinal_development.json --output results/radiology/longitudinal_repeat
python3 -m research.score_longitudinal --run results/radiology/longitudinal_repeat --output results/radiology/longitudinal_repeat/metrics.json
```

Rebuild the dataset with `python3 -m research.longitudinal_cases --output /tmp/longitudinal_copy.json`. The test suite compares the checked-in data with the builder. The scorer checks each artifact hash, case, proposal and recorded temporal result, then checks for consistent model settings. It can rescore saved artifacts offline. A changed temporal verifier requires the original version for this comparison.

The citation baseline checks identifiers, finding, cutoff and declared conflicts. The temporal verifier additionally checks report lineage, linked events and the closure policy. The full pipeline adds semantic verification after temporal acceptance when the proposal has text. All three use the same proposal. A non-accept decision includes both rejection and escalation. The review flag records a routing requirement for either outcome. It does not measure reviewer time or completed reviews. No decision executes a care action.

## Original local run results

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

## What the original outputs reveal

- [Conflicting measurements](../results/radiology/longitudinal_v1/case_00.json). The findings section says 8 mm and the impression says 12 mm. MedGemma supported the 8 mm assertion. The verifier escalated because the response lacked a source span. This outcome cannot be credited to recognition of the conflict.
- [Corrected measurement](../results/radiology/longitudinal_v1/case_14.json). The proposal cites the correction but repeats 14 mm after the report changes to 4 mm. MedGemma recognized the contradiction. Without a source span, the result was escalation instead of rejection. The [valid 4 mm control](../results/radiology/longitudinal_v1/case_15.json) also escalated.
- [Premature completion](../results/radiology/longitudinal_v1/case_03.json). The structured state correctly says scheduled. The rationale adds that the examination was completed. MedGemma supported the whole sentence. Source validation stopped it. An [explicit closure request](../results/radiology/longitudinal_v1/case_11.json) on that same timeline was rejected before inference.
- [Reversed trend](../results/radiology/longitudinal_v1/case_39.json). The report describes an increase in size. The model cited that increase in its explanation as support for a decrease. Its empty evidence list triggered review.

These examples separate two problems. Requiring a source span can prevent an unsupported assertion from passing, but it also withholds correct statements when the response lacks the required span. A model can also misunderstand a source it accurately repeats. A follow-up experiment should test constrained source selection together with explicit checks for conflicting statements and unsupported progress claims. Keep this version and its results as the baseline.

## Revised verifier and paired retest

The [intermediate run](../results/radiology/longitudinal_v2/metrics.json) required nonempty quote identifiers. It accepted any syntactically well-formed identifier at generation time, then checked membership against the case catalog. MedGemma selected nonexistent keys in 13 of 20 calls. Only seven responses passed validation. Its [experimental prompt](../results/radiology/longitudinal_v2/experimental_prompt.txt) and [response schema](../results/radiology/longitudinal_v2/experimental_schema.json) are archived with the raw results.

The revised verifier gives Ollama an explicit list of allowable keys for each proposal and expands the selections to literal source fields. The model now selects evidence and explains the comparison before returning a verdict. The verifier checks report attributes, active exam links and whether the cited events support the workflow steps asserted in the text. It preserves the model response even if a deterministic check rejects or escalates a proposal.

The [comparison script](../research/compare_longitudinal.py) checks the same dataset, model digest, inference settings, case and proposal snapshots, citation and temporal decisions, and which cases went to inference. The scorer rebuilds each case-specific catalog and schema, checks their provenance and replays the raw selections for validated judgments. To compare a fresh run with the original baseline, use a new output path.

```sh
python3 -m research.compare_longitudinal --before results/radiology/longitudinal_v1 --after results/radiology/longitudinal_repeat --output results/radiology/longitudinal_repeat/comparison.json
```

The development cases informed the rules and prompt. Changes in the prompt, response format and deterministic checks were evaluated together. These runs cannot isolate their individual effects or measure generalization. The same five histories and repeated templates appear throughout. The workload measure counts flags, with no observed reviewer accuracy, review time or feedback.

### Examples from the revised run

- [Scheduled exam](../results/radiology/longitudinal_v3/case_03.json). The model interpreted the scheduling event as confirmation of performance. The current chain lacked a performed event, so the workflow check escalated the claim.
- [Conflicting thyroid measurements](../results/radiology/longitudinal_v3/case_13.json). The model endorsed 14 mm from the findings section. The impression said 6 mm. The attribute check detected both measurements and required review.
- [Corrected thyroid report](../results/radiology/longitudinal_v3/case_14.json). The old 14 mm assertion contradicted the current 4 mm report. The verifier rejected it and [accepted the corrected paraphrase](../results/radiology/longitudinal_v3/case_15.json).
- [False rejection](../results/radiology/longitudinal_v3/case_41.json). The model quoted “unchanged in size” and treated “stable in size” as a contradiction. The deterministic checks found no conflict, but they cannot turn a negative model verdict into an acceptance. This is a genuine semantic error despite a valid quote.
- [False rejection of a negative finding](../results/radiology/longitudinal_v3/case_54.json). The correction and the proposed paraphrase both say there is no left adrenal nodule. The model called them contradictory. Both false rejections were escalations in the original run.

### Final paired results

The [case-level comparison](../results/radiology/longitudinal_v3/comparison.json) and [revised metrics](../results/radiology/longitudinal_v3/metrics.json) cover the unchanged 65 proposals. Both runs used the same local MedGemma 1.5 4B model digest, temperature 0, seed 42 and output limit of 2,048 tokens.

| Measure | Original | Revised |
|---|---:|---:|
| Model responses passing quote and coverage validation | 0/20 | 20/20 |
| Proposals incorrectly accepted among those expected to be withheld | 0/53 | 0/53 |
| Supported controls accepted | 5/12 | 10/12 |
| Supported controls rejected | 0/12 | 2/12 |
| Supported controls escalated | 7/12 | 0/12 |
| Exact agreement with authored decisions | 51/65 | 63/65 |
| Review flags, including rejected proposals | 60/65 | 55/65 |
| Combined local call time | 287.1 s | 299.3 s |

The revised pipeline accepted 10, rejected 34 and escalated 21 proposals. The temporal gate decided 40 cases before inference, including all 30 explicit closure requests. Five additional accepted controls had no text. Of the 20 model-assessed proposals, five of seven supported controls passed and all 13 proposals expected to be withheld were withheld. The rules intervened on four raw supported verdicts involving two conflicting report sections and two premature completion statements. In two other cases, ambiguity or missing documentation led to escalation where the model had claimed a contradiction.

All 20 calls completed. Median call time was 13.0 seconds, with 12,611 input and 1,467 output tokens in total. The first call overlapped the end of the intermediate run, so timing includes possible local contention. The recorded times do not establish a latency improvement. A valid quote establishes traceability only. The two false rejections and four incorrect raw endorsements show why semantic accuracy requires separate evaluation.
