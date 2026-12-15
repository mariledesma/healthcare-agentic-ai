# Paper focus and abstract revision

## What the supplied comparison abstract contributes

The comparison concerns medical coding/billing, whereas this project concerns discharge coordination. We have the user-supplied abstract only, without a title, authors, full methods or results. Its claims have not been independently verified. Do not cite it as established evidence or infer that our implementation has comparable performance.

Its useful structure is: workflow problem → bounded AI architecture → human decision points → evaluation → residual risks. It also identifies why expert oversight should be evaluated as part of a system rather than merely added to a diagram.

Its claims about precision, turnaround, audit readiness and human–AI superiority are not accompanied in the supplied text by sample sizes, effect sizes, uncertainty, reviewer information or baseline details. Our paper should provide those details for any outcomes we claim. Logs alone do not demonstrate audit readiness; routing alone does not demonstrate effective oversight; using a risk framework does not demonstrate legal compliance or clinical trust.

## Focus and contribution

Suggested title: **Evidence Verification for Supervised Discharge-Coordination Agents: Capabilities and Limitations**.

Primary question: How much does evidence verification reduce unsupported recommendations, and what does that protection cost in required-task retention and human-review workload?

The technical contribution is a bounded verification-and-routing architecture with a paired evaluation that isolates its effects. The current controller is deterministic; describe it that way. The empirical contribution will be its measured protection and failure boundaries, including negative results. NIST alignment supplies the documented risk-management process around the experiment; it is not itself an algorithmic novelty claim.

Priorities, in order:

1. Independently label naturally generated recommendations and required tasks; retain errors in rationales, mixed claims and supported paraphrases.
2. Freeze implementation and evaluate new underlying templates with identical saved proposals across LLM conditions. The five-arm design already exists in code.
3. Report unsupported release, supported rejection, completeness, review counts, runtime/cost, paired uncertainty and concrete failures. Keep natural and mutation analyses distinct.
4. Evaluate human reviewers directly: correction quality, elapsed time, reliance errors, unresolved work and qualitative feedback. Until then, describe review burden as a recommendation-count proxy.
5. Maintain the risk register, actual owners, tolerances and incident decisions alongside each experiment. Keep retrieval and Q-learning exploratory unless they improve this primary evaluation.

## Current evidence versus future claims

| Claim | Current standing |
|---|---|
| A bounded verification/review architecture is implemented | Supported by implementation and software checks |
| Exact task-field checks have identifiable limitations | Development tests demonstrate false-rationale acceptance and supported-paraphrase rejection |
| Verification reduces natural LLM errors on unseen cases | Not established; held-out independently labeled experiment needed |
| Human oversight improves accuracy or efficiency | Not established; reviewer study needed |
| Review workload is manageable | Not established; time/capacity observations needed |
| The project documents selected AI RMF activities and gaps | Supported by the project-authored partial profile and evidence inventory |
| Clinical effectiveness, broad fairness, regulatory compliance or NIST certification | Not established |

## Abstract draft for the current project stage

Agentic AI offers opportunities to support healthcare coordination, but its recommendations require safeguards against unsupported claims and incomplete workflow plans. In hospital discharge coordination, checking that a recommendation matches an expected task does not establish that its explanation is supported by the available evidence. We present a framework for investigating the capabilities and limitations of evidence verification in this setting. The architecture combines local language-model generation, deterministic task-field verification, and a bounded controller that assesses source quality and routes uncertain or sensitive recommendations for human review. Raw proposals, rejection reasons, and decision traces are preserved in run-linked records with integrity checks.

Development evaluation uses 240 synthetic discharge cases and 2,160 deliberately constructed mutation scenarios. The verifier flags all tested mutations while accepting all 240 clean reference recommendation sets. These findings demonstrate consistency checking within the authored suite, rather than general robustness to naturally occurring model errors. Additional tests show that the verifier can accept unsupported explanations when task fields match the reference, while rejecting valid recommendations expressed in different wording. Together, these findings distinguish structural consistency from semantic support and identify a tradeoff between rejecting unsupported content and preserving useful recommendations.

To support further evaluation, we implement a five-condition protocol comparing a rule-based checklist, structured model output, schema validation, evidence verification, and verification with review routing. The model-based conditions reuse identical generated recommendations to measure unsupported release, supported rejection, required-task retention, review referrals, runtime, and model cost. A project-specific risk profile aligns selected controls and evaluation activities with NIST AI Risk Management Framework guidance. Evaluation remains limited to synthetic structured workflows; independent held-out performance, human-review effectiveness, and clinical validity have not been established. The study concludes that exact task-field verification can detect the tested inconsistencies but is insufficient to establish support for an entire recommendation, motivating evaluation that measures both unsupported content accepted and useful recommendations rejected.

Revise the abstract after completed studies with the actual case/run/reviewer counts, primary paired effect and interval, completeness change, review time or burden, and the most important residual failure. Do not replace these with generic claims of measurable improvement.
