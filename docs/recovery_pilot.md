# Acquisition recovery development protocol

Before collection, select archived N01/02, N09/10 and N15/16 in both models, Sonnet N27–30 (extraction cohort), and indexed clear/dispute where completed. Preserve the local categorical configuration separately. References follow original Phase 4f labels plus clear accept and dispute human review. No label in recovery. The six common cases are the model comparison. Cases are known development failures. Primary contrast is retention and unsupported release against original event veto and full-record model reconsideration. Compare independent reconstruction as a simpler alternative. One plan and one revision per triggered case. New B6 reviews only for four extraction proposals. No retries. Failed revisions count as failures and default to prior gate for operational fallback. At most 28 generations, $0.53536 reserved, estimated $0.11 at prior mean. Do not pool these data with prospective cases.

## Implementation and scope

Use only original proposals generated on eligible snapshots. Require a new upstream proposal if later evidence entered its context, even when that evidence was omitted from citations. Pilot inputs contain no future records. The agent validates source scope, computes the existing event veto and skips an already accepted supported answer. For other cases the model identifies a gap and chooses the first section using an eligible index. A deterministic controller then checks report versions, acquisition and disputes, fetching authority on observing external evidence. Stop on conflict, exhaustion of relevant sections or four reads. The revision receives the original proposal and structured observations including partial verification reasons. Resubmit against the entire eligible ledger with the existing event and witness rules. Unverified acceptance is withheld. Review takes precedence over the model. All routes are simulated. A rejected model revision's prose is never a verified explanation for a different final action.

This architecture re-reads many already seen records. Most starting proposals had full context. The gap name is recorded but does not independently control subsequent routing. An empty initial section consumes a read. Detector outputs and timestamps assume the existing synthetic schema. Separate observed changes in evidence coverage from effects of prompt wording, additional inference, and ordering.

## Failure inventory before intervention

- In six matched short-pilot states the Claude agent withheld all 3/3 valid claims. On N09 it applied an extra sequencing condition, and on N02 and N16 it demanded linkage or authority beyond the stated service requirements. Vetoes could restore 0/3. Reconsideration restored 3/3. MedGemma credited 3/3 invalid transitions across booking, finding mismatch and earlier imaging. All cited real IDs.
- In Phase 4f direct and extraction prompts each called 2/13 insufficient states contradicted (earlier scan and canceled slot). These labels are debatable. The synthetic NLI check separately classified 1/1 neutral example as contradiction. No benchmark-level generalization follows. Observable hidden failures in earlier unblinded coding were 4/22 and 3/27 evaluable correct decisions respectively. Incomplete or ambiguous explanations remain outside those denominators.
- In the indexed local run the only free-text planning attempt truncated. In the separate categorical variant both traces stopped without reading the acquisition log, one of two final generations truncated and one accepted on a scheduling record. The completed case is a candidate hidden failure. Sonnet's two indexed cases both matched the intended routes. No claim about internal reasoning or independent human agreement follows.

## Methodological boundaries

[Reflexion](https://arxiv.org/abs/2303.11366) studies feedback and reflection, [Self-RAG](https://arxiv.org/abs/2310.11511) adaptive retrieval and critique, [CRAG](https://arxiv.org/abs/2401.15884) correcting retrieval, and [VeriFact](https://arxiv.org/abs/2501.16672) verification of clinical assertions against EHR evidence. [Eminovic et al.](https://arxiv.org/pdf/2611.11541) already combine rule and model safeguards in radiology. Our narrower question concerns whether recovering eligible witnesses for a particular finding and episode can reverse erroneous holds without creating new unsafe releases. Priority is unestablished.

The full-context B6 arm uses saved second-pass judgments where available, including lexical policy differences across older runs. The four extraction cases add fresh independent review. Gated B6 applies the same citation and event veto to that answer. The ungated revision isolates the final check. Independent full reconstruction is a no-new-inference comparator. Fixed reports-first replay measures coverage and read counts only. It cannot estimate the effect of a different prompt on a newly generated answer. The authored controlled probes inject bad assertions into six histories. The links removal relaxes multiple prerequisite checks. The negation ablation forces positive polarity. Relaxed arms are offline diagnostics only.

## Reproduction

Run python -m research.gap_analysis and python -m research.gap_audit from the activated checkout. See results/radiology/recovery for original receipts and traces. Use python -m unittest discover -s tests for software verification. The development collector is single-use. No prospective collector or authorization follows from this protocol.

## Results at protocol d3a1cac

Six Claude histories, four local histories, six matched states in three common histories. 12 Sonnet states comprise 6 earlier tool-agent, 4 extraction and 2 indexed. Seven MedGemma states comprise 6 earlier tool-agent and one completed categorical indexed case. The earlier truncated local dispute remains excluded as no usable proposal existed. Do not interpret cross-cohort totals as a model ranking.

| Configuration | Sonnet exact /12 | Retained /6 | Unsupported released /6 | Local exact /7 | Retained /4 | Unsupported released /3 |
|---|---:|---:|---:|---:|---:|---:|
| Independent rules |12|6|0|7|4|0|
| Direct |7|3|0|4|4|3|
| Original proposals |6|2|0|4|4|3|
| Citation existence |6|2|0|4|4|3|
| Event veto |5|1|0|6|3|0|
| Model reconsideration |10|6|0|4|4|3|
| Reconsideration then veto |10|6|0|6|3|0|
| Ungated revision |9|5|0|4|4|3|
| Recovery after verification |9|5|0|7|4|0|
| Rules reconstruction |12|6|0|7|4|0|

On common cases exact B5/B6/recovery were 2/5/5 of six for Sonnet and 6/3/6 of six locally. Recovery gained no exact decisions over the stronger comparator on either model. In the full Sonnet set the paired exact gain versus veto was 33.3 points (95% patient bootstrap 16.7 to 50), versus reconsideration −8.3 (−25 to 0). Retention differences were +66.7 (+33.3 to +100) and −16.7 (−50 to 0). These are selected cases with known failures. No population or independence claim. Family fields here use patient IDs because each pair corresponds to one scenario. Local indexed evidence is a singleton. Consult the per-arm machine-readable results for sparse intervals.

Recovery restored N02, N09, N16 and N27. N27 had already been accepted before strict citation checking. On N30 Sonnet discounted a valid external confirmation and imposed a timing condition on ownership absent from policy. N10 and N28 remained clarify instead of reject. Recovery sent 2/12 Sonnet and 0/7 local to review, both Sonnet referrals required. No new unsafe releases, with only six and three opportunities. Ungated MedGemma revisions still accepted all three invalid transitions. Only the independent gate blocked them. Its indexed clear revision retrieved x and y, recovered the required x, yet conflated billing cancellation with scan cancellation and cited exam Y. Candidate hidden failure pending independent assessment. All 12 and 7 final proposal citation lists covered the authored minimum and contained real IDs, a weak proxy that ignores misleading extras. Proposed classification matched 11/12 and 4/7. No independent prose judgments. Private recovery forms include 11 and 4 triggered revisions.

The 25 Sonnet and 8 local section reads covered identical records to fixed reports-first retrieval in 11/11 and 4/4 triggered cases. On the six shared histories there were no new IDs. A plan may change ordering, but no evidence of an adaptive coverage gain. The 30 authored adverse probes were blocked across five mechanisms, six variants each. Relaxing the corresponding constraint released all six per mechanism. This checks implementation only.

26 Sonnet calls (11 plans $0.035406, 11 revisions $0.056088, 4 reviews $0.019638), 45,316 input and 2,050 output tokens, no reasoning or cache tokens, no retries or failures, 50.42 summed client seconds. Eight local calls, 7,643 input and 420 output tokens, 188.36 seconds. No new invalid responses. The $0.111132 incremental spend leaves an estimated $3.742722. At observed rates 64 triggered states would add about $0.53 excluding original proposals and review. No expansion recommended. Keep the original primary comparison and investigate recovery only on independently authored, genuinely missing observations with retrieval cost and matched authority controlled.
