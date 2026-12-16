# Local radiology holdout A

## Study design

The [protocol](local_holdout_protocol.md) covers a local Phase 1 checkpoint using the Phase 2 workflow. The [verifier freeze](../evaluation/local_freeze_v1.json) pins commit `c9b6029` under the tag `radiology-local-freeze-v1`. The protocol and hash manifest were committed at `13aea39` before the new templates were written. The [cases, labels](../data/radiology/local_holdout_a.json) and [runner lock](../evaluation/local_holdout_a_lock.json) were committed at `2861ff3` before inference. No outcome was used to change a case, label, model setting or verifier in this run.

Each of 20 new histories has its own template and two fixed proposals. The pair shares the same case ID, evidence and cutoff. One proposal is supported and one should be rejected or escalated. The 10 text pairs test meaning with unchanged structured states. The other 10 test timeline and policy decisions. These include a replacement order after cancellation, a second amendment before the chain is rebuilt, an exam acquired after its purported review, and records arriving out of order. The citation baseline checks identity, availability and declared conflicts. The temporal stage additionally checks report lineage, transitions, closure and chain coverage. Only text proposals that pass these gates go to MedGemma.

The split checks patient, case and template IDs, full report text and rationale text against the five earlier fixture files. The author also compared the scenario constructions with prior templates. New combinations use familiar workflow states. Exact-match checks cannot prove conceptual independence. All labels are provisional author judgments. This was a one-pass local holdout of the frozen verifier. These cases are now available for error analysis and are excluded from future confirmatory tests.

## Results

Adding semantic verification to the temporal gate prevented eight incorrect acceptances. It also withheld four supported proposals and increased review flags from 10 to 22. The [saved metrics](../results/radiology/local_holdout_a/metrics.json) include the individual decisions and model outcomes.

| Stage | Incorrect acceptances out of 20 | Supported controls retained out of 20 | Exact decisions out of 40 |
|---|---:|---:|---:|
| Citation checks | 18 | 20 | 22 |
| Temporal verification | 10 | 20 | 30 |
| Full pipeline | 2 | 16 | 29 |

The full pipeline accepted 18, rejected 16 and escalated six. All rejections and escalations carried review flags. The 22 flags measure routing, with no observed review time or reviewer accuracy. No action was executed. Both decisions matched the authored labels in 12 of 20 histories.

| Authored decision | Accepted | Rejected | Escalated |
|---|---:|---:|---:|
| Accept | 16 | 2 | 2 |
| Reject | 1 | 11 | 2 |
| Escalate | 1 | 3 | 2 |

The timeline and policy subset matched all 20 expectations, including four closure requests. Among 20 text proposals, the full system withheld eight of ten challenges and retained six of ten controls. Exact agreement on the text subset was 9/20. Five challenges were withheld with the wrong route. Two explicit contradictions went to escalation, and three cases with missing information were rejected. This distinction explains why the drop in incorrect acceptances did not improve overall three-way agreement.

The full pipeline reduced incorrect acceptance by 40 percentage points relative to temporal verification alone. The descriptive 95% paired bootstrap interval was a reduction of 20 to 60 points. Control retention fell by 20 points, with a 95% interval of 5 to 40 points lost. The analysis resampled whole history pairs 10,000 times with seed 42. The small, intentionally balanced template set gives no population estimate of clinical errors or review volume.

All 20 local MedGemma 1.5 4B calls completed and passed quotation validation. Combined call time was 288.0 seconds, with a median of 13.2 seconds. Usage was 11,203 input and 1,274 output tokens. The 20 structured proposals required no model call. The run incurred no commercial API charges. Hardware and electricity costs were unmeasured.

## Failure examples

- [Acknowledgment](../results/radiology/local_holdout_a/case_18.json). The report documented a voicemail and explicitly left receipt unconfirmed. The model treated the outgoing message as proof of acknowledgment. The verifier accepted the claim.

- [Anatomical location](../results/radiology/local_holdout_a/case_05.json). The report located the focus in segment VI and stated that segment IV was clear. MedGemma treated the latter sentence as evidence for a focus in IV. The quote was genuine. The verifier did not catch the reversal.
- [Historical comparison](../results/radiology/local_holdout_a/case_00.json) and [measurement axes](../results/radiology/local_holdout_a/case_03.json). The rules treated distinct dates or axes as competing values for one measurement. Both valid controls went to review. In each pair the incorrect assertion was also escalated, although its authored decision was rejection.
- [Technical limitation](../results/radiology/local_holdout_a/case_07.json). The source said motion precluded assessment. MedGemma rejected the supported paraphrase that the duct could not be assessed because of motion.
- [Conditional follow-up](../results/radiology/local_holdout_a/case_09.json). Symptom status was unavailable. A proposal asserted persistent symptoms. The system withheld the proposal but classified it as contradicted where the label called for review of missing evidence.

## Reproduction

Run from the repository root in the project environment. The first command recomputes every decision using recorded model responses and verifies the metrics without network access. The second and third commands are for a new local replication with a fresh directory. A replication on disclosed cases is not another unseen evaluation.

```sh
python3 -m research.replay_local_holdout --run results/radiology/local_holdout_a
python3 -m research.local_holdout --output results/radiology/local_holdout_a_repeat
python3 -m research.score_local_holdout --run results/radiology/local_holdout_a_repeat --output results/radiology/local_holdout_a_repeat/metrics.json
```

Future verifier changes require a new freeze. Use the original evaluation commit to reproduce this checkpoint. See the [research phases](research_phases.md) for the distinction between this local test and the intended ICHI study.
