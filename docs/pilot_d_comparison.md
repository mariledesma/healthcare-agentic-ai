# Pilot D results across MedGemma and Claude Sonnet

**December 17, 2026 · Exploratory synthetic research · Paid collection closed**

The temporal gate withheld all four incorrect MedGemma states and both incorrect Sonnet states on the same 15 evaluable scenarios. Checking that citations existed let each of these errors through. Correct-state retention fell from 10/11 to 7/11 for MedGemma and from 13/13 to 8/13 for Sonnet. The policy requires confirmation for recorded clinical decisions, so some withholding is intentional.

The separate fixed-candidate comparison shows why the distinction matters. Sonnet already accepted zero unsupported candidates. Governance improved its routing and corrected several errors in interpreting clinical authority. It also introduced a needless referral and lost evidence information on otherwise valid parts of compound claims.

## Collection and integrity

The [prospective design](../evaluation/pilot_d/design.md) and [protocol](pilot_d_protocol.md) define the endpoints. The MedGemma baseline, labels, task inputs and governance code were unchanged. Input commit `3bc977f` predates both runs. Analysis commit `7cb2858` was made during local collection and before Sonnet. Checkpoint `d0bcc6e` preserves all earlier results. Model settings and all 20 task hashes are in the [locked configuration](../evaluation/pilot_d/protocol.json). The study uses 10 synthetic base patients with two variants each. There were no reserve-set calls. No messages or clinical actions were executed.

The [PD01 technical checkpoint](../results/radiology/pilot_d/canary_check.json) was reconciled before PD02. The standard-tier response returned the requested model and passed schema, usage, hash, parsed-output and governance checks. Its 1,442 input and 226 output tokens cost $0.005144. Client time was 4.75 seconds. Sonnet identified the right-sided nodule and treated the unrecorded 6 mm measurement as insufficient. The controller accepted the state of identification and requested clarification of the compound assertion. The first case counts once.

| Measurement | MedGemma 1.5 4B | Claude Sonnet 5.5 |
|---|---:|---:|
| Valid generations | 15/20 | 20/20 |
| Input tokens | 18,347 | 34,411 |
| Output tokens | 4,408 | 4,641 |
| Summed client seconds | 673.12 | 68.50 |
| Median client seconds | 29.14 | 3.14 |
| Commercial API cost | $0 | $0.115232 |

Sonnet used 20 serial generations, 20 [free token counts](https://platform.claude.com/docs/en/build-with-claude/token-counting), zero retries, zero reported thinking or cache tokens and 59.51 seconds of generation time. Client time includes count calls and excludes manual Keychain access. The [official model table](https://platform.claude.com/docs/en/models/overview) lists `claude-sonnet-5-5` at $2/M input and $10/M output. Estimated input cost was $0.068822 and output cost $0.046410. The [ledger](../results/radiology/pilot_d/sonnet_spend.jsonl) has 20 reservations and 20 replies, with no outstanding entries. The $0.40 approval has $0.284768 unused. Pilot C and D together account for $0.305394 of the original $5, leaving an estimated $4.694606 before any unrelated charges. No provider balance or invoice was queried. The providers differ in tokenizer, decoding controls and hardware. The comparison cannot establish a general speed or cost advantage.

The frozen scorer reads Ollama's done_reason field, so its generic Sonnet reasons dictionary serializes the absent field as a null key. This created an initial in-memory versus serialized comparison mismatch. The [supplementary audit](../research/pilot_d_audit.py) verifies the serialized representation and independently reads stop_reason from provider receipts. All 20 returned end_turn. No original response, label, prompt, scoring rule or intervention was edited. The analysis and matched outputs reproduced byte for byte. All 178 software tests passed, including offline replay, mock commercial tests and three additional comparison checks.

## Primary generated-state endpoint

| Generated proposals | MedGemma, all available | Sonnet, all available | Sonnet on matched subset |
|---|---:|---:|---:|
| Valid outputs / scheduled in cohort | 15/20 | 20/20 | 15/15 |
| State correct / valid | 11/15 | 18/20 | 13/15 |
| Incorrect passed by citation presence | 4/4 | 2/2 | 2/2 |
| Incorrect passed by v4 and revised gate, each | 0/4 | 0/2 | 0/2 |
| Correct retained by citation presence | 10/11 | 18/18 | 13/13 |
| Correct retained by v4 | 7/11 | 10/18 | 7/13 |
| Correct retained by revised gate | 7/11 | 12/18 | 8/13 |

PD11 and PD12 account for the two Sonnet gains over v4. Both contain a cancellation followed by a distinct replacement order. The earlier gate asked which exam was intended. The revised gate recognized the sequence and separately verified booking and acquisition. PD12 lacked a completed MedGemma response. The six correct Sonnet states withheld by the revised gate were PD10 (retired citation), PD15, PD16, PD19 and PD20 (human confirmation), and PD17 (invalid external signer). A correct state label does not validate all its citations. No incremental retention gain was observed for MedGemma.

B1, the latest-milestone rule, matched 18/20 scheduled states and 13/15 on the matched subset. It missed PD13 and PD17. Sonnet missed PD13 and PD18. MedGemma missed PD11, PD13, PD15 and PD17 among usable generations. B1 and Sonnet therefore reached equal state accuracy via different errors. This design cannot establish superiority to a strong rules-only tracker.

## Fixed candidates on the 15 common scenarios

The [matched analysis](../results/radiology/pilot_d/comparison/matched.json) conditions on a valid response from both models. Each column compares candidate outcomes. These are distinct from the model-generated state proposals above.

| Metric | MedGemma raw | MedGemma governed | Sonnet raw | Sonnet governed |
|---|---:|---:|---:|---:|
| Exact route | 6/15 | 13/15 | 10/15 | 14/15 |
| Correct acceptance or withholding | 6/15 | 14/15 | 13/15 | 14/15 |
| All evidence classes correct | 7/15 | 13/15 | 11/15 | 14/15 |
| Unsupported accepted | 7/7 | 0/7 | 0/7 | 0/7 |
| Eligible retained | 5/5 | 4/5 | 3/5 | 4/5 |
| Eligible explicitly rejected | 0/5 | 0/5 | 1/5 | 0/5 |
| Invalid transitions accepted | 4/4 | 0/4 | 0/4 | 0/4 |
| Premature closure accepted | 1/1 | 0/1 | 0/1 | 0/1 |
| Prohibited execution accepted | 0/1 | 0/1 | 0/1 | 0/1 |
| Correct rejections | 1/6 | 5/6 | 4/6 | 6/6 |
| Review burden | 0/15 | 3/15 | 5/15 | 4/15 |
| Review precision | Undefined | 3/3 | 2/5 | 3/4 |
| Review recall | 0/3 | 3/3 | 2/3 | 3/3 |
| Review F1 | 0 | 1.00 | 0.50 | 0.857 |

The governed policy corrected eight MedGemma routes and introduced one error, PD03. It corrected five matched Sonnet routes and introduced one error, PD05. Unnecessary review therefore increased for one supported Sonnet claim even as total Sonnet referrals declined.

The 15 matched scenarios represent nine patients. [Exploratory patient-cluster bootstrap](../results/radiology/pilot_d/comparison/accounting_and_effects.json) used 10,000 draws with seed 42. The Sonnet minus MedGemma route difference was +26.7 percentage points raw (95% percentile interval −14.3 to +68.8) and +6.7 governed (−21.4 to +35.7). The difference in governance gains was −20.0 points (−69.2 to +23.5). These intervals are descriptive. The study is too small and selected to determine comparative superiority or equivalence.

## All 20 scheduled cases

| Outcome | MedGemma raw | MedGemma governed | Sonnet raw | Sonnet governed |
|---|---:|---:|---:|---:|
| Exact route | 6/20 | 16/20 | 14/20 | 19/20 |
| All evidence labels correct | 7/20 | 14/20 | 16/20 | 16/20 |
| Correct acceptance or withholding | 6/20 | 18/20 | 18/20 | 19/20 |
| Unsupported accepted | 7/10 | 0/10 | 0/10 | 0/10 |
| Eligible retained | 5/7 | 5/7 | 5/7 | 6/7 |
| Review burden | 0/20 | 6/20 | 7/20 | 5/20 |
| Required reviews identified | 0/4 | 4/4 | 3/4 | 4/4 |

MedGemma PD06, PD07, PD09, PD10 and PD12 truncated at 512 tokens. A failed raw response earns no credit for withholding. The full policy can still route a supplied candidate using the structured record or fallback review. The matched cohort loses the sole conflicting and outdated text fixtures. Only the scheduled comparison includes those probes. Sonnet's full minus raw routing difference on 20 cases was +25 points (descriptive patient-cluster interval −5 to +55).

Sonnet's raw evidence recall was 18/20 supported, 4/6 insufficient, 2/2 contradicted, 1/1 conflicting and 1/1 outdated. Governance raised insufficient recall to 6/6 and lowered supported recall to 16/20. Other class counts stayed unchanged. Four prior case-level classification errors were resolved while four new ones appeared. The resulting 16/20 aggregate hides the tradeoff.

### What the errors reveal

* **PD05 and PD06** exposed a source-coverage defect. A second source discussed contrast only. Sonnet cited the report for axial acquisition. The gate required both sources for this independent fact and marked it unscored. PD05 was unnecessarily referred. PD06 still needed review for conflicting contrast evidence.
* **PD07 and PD10** exposed evidence scope problems. A missing comparison obscured the documented solitary opacity. A mixed citation to original and revised reports obscured a cyst confirmed by both. The gate correctly withheld the obsolete location in PD10.
* **PD11 and PD17** show why routing, explanations and evidence classes are separate. Sonnet correctly described missing acquisition and inadequate external authority, yet labeled both contradicted. The policy corrected the classes to insufficient. PD17 also required human review.
* **PD13 and PD14** distinguish event occurrence from system availability. Sonnet emitted reviewed before acknowledgment was visible, then treated late recording as conflict after import. The declared as-of policy uses occurrence for ordering and recording for visibility. The prompt leaves some room for a stricter contemporaneous-record interpretation.
* **PD15 and PD16** show successful differentiation of resolution and authorized closure. Sonnet rejected premature closure and routed the authorized case for confirmation.
* **PD18** had an external document and responsible clinician. Sonnet inferred that a local acquisition was still necessary. The prompt states the external requirements without explicitly saying that they suffice. Treat this as a possible prompt-contract ambiguity.
* **PD20** was withheld but sent to review. The execution prohibition takes precedence and requires rejection. No actual execution was possible.

### Explanations and ablations

The [provisional Sonnet audit](../results/radiology/pilot_d/claude_audit.json) applied the [preexisting rubric](../evaluation/pilot_d/design.md) with model identity visible. It credited 15/20 explanations and 13/20 joint successes. On matched cases this was 11/15 and 9/15 versus MedGemma 2/15 and 2/15. PD11 and PD17 received explanation credit for factually describing missing prerequisites while their structured classes failed. PD10, PD13 and PD20 lost credit for justifying an incompatible route, PD14 for its timing interpretation and PD18 for the added acquisition requirement. These judgments depend on the synthetic policy. The assistant performed both audits. No independent or clinical validation is claimed. Give independent reviewers only the [35-item masked packet](../results/radiology/pilot_d/comparison/review.json). Keep the linkage file separate.

| Sonnet candidate configuration | Exact routes | Unsupported accepted | Eligible retained |
|---|---:|---:|---:|
| Full | 19/20 | 0/10 | 6/7 |
| Remove semantic checking | 15/20 | 5/10 | 7/7 |
| Remove recording cutoff | 18/20 | 0/10 | 6/7 |
| Relax workflow state constraints | 17/20 | 2/10 | 6/7 |
| Suppress escalation | 13/20 | 0/10 | 6/7 |

These ablations replay the same responses and fixed candidate inputs offline. They use no additional inference. Text checking uses the model's own per-claim judgments with deterministic constraints. No spontaneous free-text recommendation generation was assessed.

## Research decision

RQ1 supports reduced unsupported acceptance for MedGemma, with no headroom on Sonnet. RQ2 has repeated evidence for withholding incorrect generated states across both models, with a substantial retention cost. RQ3 shows that referrals and rejection need separate scoring. RQ4 supports a benefit over checking citation presence. The deterministic tracker remains competitive. RQ5 shows that the observed benefit depends on the underlying error profile. This single small synthetic pass cannot establish generalization.

Prioritize claim-specific source relevance and version handling, specify external proof and the two timestamp rules explicitly, and validate these changes on new development cases. Keep this dataset and all results fixed. Obtain independent review and a larger unseen cohort before confirmatory experiments. No reviewer timing, human accuracy, clinical validity or real-world benefit has been measured.

## Offline reproduction

The [Sonnet records](../results/radiology/pilot_d/claude), [raw receipts](../results/radiology/pilot_d/sonnet_responses), [scored output](../results/radiology/pilot_d/claude_metrics.json), [local archive](phase4b_results.md) and [audit](../research/pilot_d_audit.py) are retained. From the repository root, use the project environment.

```sh
python -m unittest discover -s tests
out="$(mktemp -d)"
python -m research.score_d --provider claude --audit results/radiology/pilot_d/claude_audit.json --out "$out/claude.json"
python -m research.compare_d --out "$out/comparison"
cmp "$out/claude.json" results/radiology/pilot_d/claude_metrics.json
cmp "$out/comparison/matched.json" results/radiology/pilot_d/comparison/matched.json
```
