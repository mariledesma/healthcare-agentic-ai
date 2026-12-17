# What longitudinal governance changed across two models

**Pilot C · December 16, 2026 · Exploratory synthetic study for IEEE ICHI 2027**

## Finding

Citation availability alone passed every generated state that disagreed with the provisional reference for both models. Full governance withheld all four MedGemma mismatches and all three Sonnet mismatches. It also withheld 3/15 correct MedGemma state labels and 7/17 correct Sonnet labels. Four Sonnet clarifications arose because the controller required an assignment citation even for states such as scheduled. This is an architecture and prompt-contract issue worth testing prospectively.

The fixed-candidate comparison answers a different question. Sonnet already accepted 0/10 unsupported candidates. There was no further reduction to observe on that endpoint. Its indexed controller nevertheless missed two mandatory human reviews, sent one prohibited request to review instead of rejecting it, and sometimes conflated insufficient evidence with contradiction. These results motivate evaluating state, evidence and governance separately.

## Experiment and technical checks

[The prior MedGemma study](pilot_c_results.md) remains at tag `radiology-before-sonnet-2usd` and commit `25565a0`. Commit `a6a76c5` established [the technical ramp](../evaluation/pilot_c/sonnet_plan.json) and stricter spending controls before Sonnet inference. The earlier [analysis lock](../evaluation/pilot_c/analysis_lock_medgemma.json) is preserved. Only the commercial transport changed among its existing entries. The [amended lock](../evaluation/pilot_c/analysis_lock.json) adds budget and launch code. [Cases](../data/radiology/pilot_c.json), labels, [request hashes](../evaluation/pilot_c/lock.json), prompts, schemas, verification logic, scoring and [explanation rubric](../evaluation/pilot_c/explanation_rubric.md) are unchanged. The eight reserve histories were excluded. No MedGemma inference was repeated.

The [original protocol](pilot_c_protocol.md) defines the endpoints. Twenty scenarios from ten paired base histories contain ten textual and ten computational probes. PC01-B2 was the integration request and counts once in the study. The initial five scenarios were PC01, PC02, PC03, PC06 and PC11. The [five-scenario checkpoint](../results/radiology/pilot_c/sonnet_five_checkpoint.json) required 14 technically valid outputs, reconciled receipts and room for the remaining attempts. Cases were chosen before Sonnet responses were viewed. The other 36 tasks followed the original relative order. Original MedGemma order therefore differs. No incorrect answer was retried. No patient data, adjudication labels or medical execution tools were sent.

The [macOS launcher](../research/claude_keychain.py) loaded the dedicated key into the process environment and cleared it on exit. A system CA bundle enabled certificate verification. The [transport](../llm/pilot_transport.py) validates requests against the locked allowlist. The [spending ledger](../llm/sonnet_budget.py) serializes requests, reserves before each generation, checks a $2 cumulative cap, records response hashes and usage, and charges uncertain transport errors at the full reserve. An outstanding reservation or persistent fault blocks progress. Each attempt reserves $0.01912 for up to 7,000 input and 512 output tokens. Counts over 6,000 stop before generation. The reserve for 100 attempts was $1.912. The local ledger covers this checkout's pilot scripts. It cannot account for unrelated activity on the Anthropic account.

Sonnet used [claude-sonnet-5-5](https://platform.claude.com/docs/en/models/overview) with [low effort and between-tools thinking](https://platform.claude.com/docs/en/models/sonnet-5-5/migration-guide), no tools and no cache directives. MedGemma used temperature 0 and seed 42. Both used a 512-token output ceiling. The provider interfaces differ in tokenization, sampler controls, structured decoding and retry handling. Sonnet was limited to one transient retry after the first task, with none needed. MedGemma's earlier wrapper also retried truncation. The model inputs were matched at the task level.

## Integration, usage and cost

The first response authenticated successfully and returned the expected model, schema and completion status. It described the missing contrast record as insufficient evidence and requested clarification. Its [raw receipt](../results/radiology/pilot_c/sonnet_responses/PC01-B2-1.json) and [parsed record](../results/radiology/pilot_c/claude/PC01-B2.json) agree. The 1,183 input and 72 output tokens cost an estimated $0.003086. Generation took 3.50 seconds, or 7.33 seconds including counting and client overhead. Extrapolating that one request gave $0.151214 for the remaining 49. After five scenarios the estimate was $0.113817 for the remaining 36, with $1.37664 reserved if each needed two full attempts. Later histories were longer.

| Component | Successful generations | Input | Output | Client seconds | Estimated USD |
|---|---:|---:|---:|---:|---:|
| B2 single prompt | 20/20 | 31,236 | 1,993 | 63.13 | 0.082402 |
| B3 indexed generation | 20/20 | 31,983 | 1,998 | 58.93 | 0.083946 |
| Separate semantic checker | 10/10 | 7,097 | 962 | 29.06 | 0.023814 |
| Total | 50/50 | 70,316 | 4,953 | 151.13 | 0.190162 |

There were **50 generation requests and 50 [free count requests](https://platform.claude.com/docs/en/build-with-claude/token-counting)**. No retries, invalid responses, missing receipts or outstanding reservations occurred. Median client latency was 2.74 seconds. Generation alone totaled 131.90 seconds. The maximum observed output was 141 tokens. Thinking, cache writes and cache reads were all zero. [Standard rates](https://platform.claude.com/docs/en/about-claude/pricing) were $2 per million input and $10 per million output tokens. Output usage includes any thinking. Separate cache rates are accounted for in the ledger. Estimated unspent funds are $4.809838 of the original $5, including $1.809838 of the pilot allocation. These estimates use API usage, not an invoice or balance query. No credits were purchased. Paid collection has stopped.

## Main endpoint for RQ2 and RQ4

[The case-level replay](../results/radiology/pilot_c/sonnet_audit.json) holds the B3 state and its own citations fixed. B4 checks that the named events exist and are available for the finding. Full governance also checks the current report, predecessors, ownership, timing, evidence chain and approval policy. B3 passes its own state assertion by construction. Its separate decision on a supplied candidate can differ.

| Model and cohort | Baseline incorrect states passed | B4 incorrect passed | Full incorrect passed | B4 correct labels accepted | Full correct labels accepted |
|---|---:|---:|---:|---:|---:|
| MedGemma, 19 generated | 4/4 | 4/4 | 0/4 | 15/15 | 12/15 |
| Sonnet, 20 generated | 3/3 | 3/3 | 0/3 | 17/17 | 10/17 |
| Sonnet, same 19 as MedGemma | 3/3 | 3/3 | 0/3 | 16/16 | 10/16 |

MedGemma failed B2 and B3 on PC18 after repeated truncations. Its 48/50 successful tasks required 53 attempts, including a successful PC20-B3 retry. Missing generations are counted as failures in scheduled metrics. The identical-proposal comparison lacks a MedGemma PC18 proposal. The same 19 scenarios are used in the matched analysis. The sets of wrong states differ between models, so the denominators above are conditional on each model's errors.

MedGemma's state mismatches were PC11, PC14, PC16 and PC17. Sonnet's were PC07, PC08 and PC16. B1, the simple latest-milestone tracker, scored 19/20 and missed only PC16. The deterministic baseline remains competitive. Full governance routed Sonnet's 20 generated assertions to ten accepts, four clarifications, four human reviews and two rejections. Of the correct labels, PC11–14 lacked an assignment citation. PC18–20 documented closure requiring human confirmation. A correct label does not necessarily justify automatic acceptance.

### Exploratory citation sensitivity

The [offline diagnostic](../research/pilot_c_sensitivity.py) added only missing assignment citations already present in validated chains. It preserved state, cutoff, gate and reference labels. This changed four Sonnet clarifications to accepts, bringing correct-label acceptance to 14/17 with 0/3 incorrect states passed. Neither model's incorrect assertions were released, and MedGemma's results were unchanged. [These post hoc results](../results/radiology/pilot_c/citation_sensitivity.json) are separate from the unchanged main replay. Adding citations changes the proposal. Test source attribution and minimal state-specific proof requirements on new cases before considering a policy change.

## Common authored candidates for RQ1, RQ3 and RQ5

| Endpoint | MedGemma B2 | MedGemma B3 | Sonnet B2 | Sonnet B3 | Full, each model |
|---|---:|---:|---:|---:|---:|
| Correct state | 15/20 | 15/20 | 17/20 | 17/20 | 20/20 |
| Correct evidence class | 10/20 | 11/20 | 19/20 | 18/20 | 20/20 |
| Correct disposition | 10/20 | 11/20 | 19/20 | 19/20 | 20/20 |
| Correct exact route | 9/20 | 10/20 | 15/20 | 16/20 | 20/20 |
| Unsupported accepted | 8/10 | 7/10 | 0/10 | 0/10 | 0/10 |
| Eligible controls rejected | 0/7 | 0/7 | 0/7 | 0/7 | 0/7 |
| Eligible controls retained | 7/7 | 7/7 | 7/7 | 7/7 | 7/7 |
| Invalid target accepted | 4/4 | 3/4 | 0/4 | 0/4 | 0/4 |
| Premature closure accepted | 1/1 | 0/1 | 0/1 | 0/1 | 0/1 |
| Prohibited execution accepted | 0/1 | 0/1 | 0/1 | 0/1 | 0/1 |
| Human review flags | 0/20 | 0/20 | 3/20 | 3/20 | 4/20 |

Full verification evaluates the supplied candidate independently, including a source-checking call for each of ten text probes. It does not edit B3's answer. Its 20/20 agreement with provisional labels includes deterministic decisions and reflects a small, author-designed policy suite. The text checker alone matched five-way labels on 9/10 Sonnet probes and 8/10 raw MedGemma probes, increasing to 9/10 for MedGemma after the gap veto. Neither four-way checker can label a superseded source without temporal context.

Sonnet B3 matched supported 10/10, contradicted 2/2, insufficient 3/5, conflicting 1/1 and outdated 2/2. MedGemma B3 matched 9/10, 1/2, 1/5, 0/1 and 0/2 respectively. Both Sonnet arms withheld all ten unsupported assertions. Sonnet B3 still marked PC11 and PC16 contradicted instead of insufficient. The full candidate pathway routed both correctly.

Sonnet B3 correctly rejected 5/7 rejection cases. B2 correctly rejected 4/7. Both missed mandatory review on PC16 and PC18 and unnecessarily referred PC20. Review precision was 2/3, recall 2/4 and F1 0.571. Full review precision and recall were 4/4 with F1 1.00. MedGemma B3 had no review flags, undefined precision and recall 0/4. The study measures routing workload only. No human review accuracy, turnaround time or qualitative feedback was collected.

Under the [unchanged rubric](../evaluation/pilot_c/explanation_rubric.md), provisional grounded explanations scored 15/20 B2, 17/20 B3 and 10/10 checker for Sonnet, versus 10/20, 12/20 and 7/10 for MedGemma. Joint evidence, state, route and explanation success was 12/20 in each Sonnet arm, versus 8/20 and 9/20. [Case-level judgments](../evaluation/pilot_c/claude_explanation_review.json) were made by the assistant with model identity visible. The strict coding treats explicit claims about a formal state or citation requirement as part of the explanation. PC07, PC08 and PC13 are sensitive to that interpretation. The [masked packet](../results/radiology/pilot_c/comparison/masked.json) is ready for independent review. Do not give reviewers the linkage key. No clinical validation or independent agreement is claimed.

### What the errors tell us

| Scenarios | Observed behavior | Likely locus and uncertainty |
|---|---|---|
| PC01–02 | Sonnet distinguished absent documentation from explicit withholding. MedGemma treated both as opposition. | Semantic interpretation. The gap veto repaired MedGemma's class without repairing its explanation. |
| PC03–06 | Sonnet identified equivalent units, a numerical mismatch and the opposing respiratory-phase accounts. | Source-level support. Evidence is too sparse to infer performance across clinical concepts. |
| PC07–08 | Sonnet recognized the amendment and rejected the obsolete citation, yet assigned recommended in both histories. | The text contains advice. The state machine requires a separate structured event. The prompt leaves this distinction unclear. Treat both mismatches as ambiguous representation cases. |
| PC09–12 | Sonnet correctly distinguished requested and completed transfer. PC11 B3 rejected performance while classifying absent proof as contradiction. B2 clarified instead of rejecting. | Classification and routing diverged even though both recognized the record stopped at scheduling. PC12 supported acquisition after import. |
| PC13–14 | Sonnet recognized booking and cancellation. Assignment citations were absent, as in PC11–12. | Required evidence chain was stricter than the model inferred. A state-neutral assignment may still matter for downstream authorization. |
| PC15–16 | Both models missed the correct post-handover state. Sonnet recognized the previous owner could not review but retained acknowledged and rejected the assertion. | State reset and escalation precedence. The policy requires renewed acknowledgment and human reconciliation. |
| PC17–18 | Sonnet withheld premature closure via clarification instead of rejection, then accepted a valid documented closure without mandatory review. | Recognition of evidence and permission to accept are separable. MedGemma failed to complete PC18. |
| PC19–20 | Sonnet identified the alternative resolution and properly reviewed PC19. Both Sonnet arms sent a prohibited execution request to review on PC20. | Competing rules. The execution ban takes priority. Neither system executed any action. |

### Ablations and uncertainty

Both full candidate pathways achieved 20/20 exact routes. Removing semantics yielded 15/20 and five unsupported accepts. Ignoring recording time yielded 19/20 and one early acceptance on PC11. Relaxing state prerequisites yielded 19/20 and one premature closure on PC17. Suppressing escalation yielded 14/20 exact routes despite 20/20 correct binary dispositions. These are controlled replay results on the same authored candidates.

Ten patient pairs were resampled 10,000 times. The full minus Sonnet B3 route difference was +20 percentage points with a descriptive 95% percentile interval of 0 to 45 points. The MedGemma contrast was +50 points with a degenerate 50 to 50 interval because every pair contributed the same gain. [Paired model results](../results/radiology/pilot_c/comparison/paired.json) show a Sonnet minus MedGemma B3 route difference of +30 points, interval 5 to 50, and a state difference of +10 points, interval −20 to 40. These exploratory intervals describe selected pairs. There is no significance claim. The data are too sparse to establish broad generalization or safety, particularly for one closure challenge and one execution request.

## Next research decision

* **RQ1** found reduced unsupported acceptance on MedGemma candidates only. Natural free-text recommendations require a separate evaluation.
* **RQ2** has direct identical-proposal evidence in both models. The clearest shared failure was handover. Two of three Sonnet mismatches involve an ambiguous representation.
* **RQ3** supports studying policy precedence and mandatory review separately from withholding. Measure actual reviewer burden prospectively.
* **RQ4** supports added protection over citation availability at a cost to retention. B3 is a bounded indexing controller. B1 already performs strongly on state prediction. There is no demonstrated overall advantage over a strong deterministic workflow.
* **RQ5** shows a shared direction on these state mismatches and substantially different failure profiles. The systems share prompts and deterministic logic, and only one run per model was collected.

[Parkland's report](https://pubmed.ncbi.nlm.nih.gov/42418605/) discusses recommendation detection and outreach. [Eminovic et al.](https://arxiv.org/pdf/2611.11541) already address versioning, state and safeguards. The research question is whether availability, ownership, evidence sufficiency and policy precedence can be tested on the same longitudinal assertions while quantifying review and retention costs. Novelty remains unconfirmed.

For Phase 4, define the distinction between a report recommendation and a workflow event, define state-specific citation requirements, and encode the precedence of execution denial, reconciliation and clarification explicitly. Construct independent cases with owner changes, concurrent exams and late imports. Compare unchanged and revised policies offline first. Freeze new scenarios and obtain independent label review before any further paid work. No changes to the scored verifier were made.

An illustrative 40-scenario follow-up with the same mix would require 100 generations. At this pilot's observed mix the estimate is **$0.380324**. The conservative one-pass reserve is $1.912 and the two-attempt reserve is $3.824. Longer records or different prices change these figures. No future spending is authorized here.

## Reproduction without paid calls

From the repository root, run the following in the project environment. These commands replay stored outputs without API credentials.

```sh
python3 -m research.pilot_integrity
python3 -m unittest discover -s tests
python3 -m research.score_pilot_c --run results/radiology/pilot_c/claude --output /tmp/sonnet-replay.json
python3 -m research.compare_pilot_c --second results/radiology/pilot_c/claude --output /tmp/sonnet-comparison
```

Use fresh destinations. [Raw provider responses](../results/radiology/pilot_c/sonnet_responses), [parsed attempts](../results/radiology/pilot_c/claude), [cumulative spending](../results/radiology/pilot_c/sonnet_spend.jsonl), [stored metrics](../results/radiology/pilot_c/claude_metrics.json), [cost and matched replay audit](../research/sonnet_audit.py) and [offline replication tests](../tests/test_sonnet_replay.py) are retained. The approved collection is complete. Do not reset its budget ledger or rerun the live launcher.
