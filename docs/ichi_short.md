# When a real citation is insufficient for radiology follow-up

**Question.** For the same agent-generated proposal, does checking finding identity, event prerequisites and evidence availability reduce unsupported credit compared with citation existence and a fully informed model reviewer, while retaining supported decisions?

## Six-page IEEE conference outline

1. Abstract, failure example and question. Estimate incremental protection and lost utility. Keep the abstract descriptive until independent review.
2. Related work and system boundary. [Eminovic et al.](https://arxiv.org/pdf/2611.11541), methods and Appendices E1–E4, already test six agents, 91 variants, 11 pre-action rules, current citations, permissions and semantic checks. Their M3 distinguishes recommended, scheduled, performed, assessed, changed and open, including clarification. They also evaluate a stronger checker. [Parkland](https://pubmed.ncbi.nlm.nih.gov/42418605/) targets detection. Occurrence and database recording approximate [valid and transaction time](https://www2.cs.arizona.edu/~rts/pubs/TRmerged.pdf#page=31). Actual availability can differ from both. Our candidate contribution is a paired test of authentic citations with invalid event implications, plus decision–justification disagreement and retention costs. Priority remains unestablished.
3. Figure and event table below. Include decision predicates and a minimal pair.
4. Matched design, sampling, independent annotation, blinding, analysis and release controls.
5. One primary results table with denominators, uncertainty, errors, latency and review burden. Include ties and adverse effects.
6. Limitations, conclusion, AI disclosure and references. All essential details must fit in six pages.

### Figure 1. Read-only control loop and supervised decision

```mermaid
flowchart LR
  O[Case and objective] --> A[Model selects read]
  A --> T[Reports or activity]
  T -->|Observation, one more read allowed| A
  T --> P[Claim, citations and rationale]
  P --> C[Citation check]
  P --> L[Independent model review]
  P --> G[Event and time checks]
  R[Full audit record] --> C & L & G
  G --> H[Advisory route to human]
```

Agency requires an observation-dependent choice that changes the evidence accessible to the proposal. Each read consumes a tool. After one observation the controller can finish or retrieve the other collection. After two it must propose. Errors halt collection. Only evidence retrieval occurs. The current synthetic router uses actor roles as collection proxies. The policy is explicit to all models. The agent's proposal sees retrieved records only. Direct generation, rules and both verifiers see the complete retrospective file. Direct inputs identical to the agent prompt can share one response. A second pass uses the same model with fresh context, so errors can correlate. Only humans can act.

### Table 1. Operational evidence contract

All rows require the same patient, finding, episode and applicable version. For an event at t assessed at c require t ≤ c and recorded ≤ c. For signoff require necessary evidence recorded by signing. Querying a retrospective archive tests invalid reliance on late records. Prospective inputs must separately mask them. Use [FHIR R4 workflow](https://hl7.org/fhir/R4/workflow.html) as a crosswalk.

| Event | Witness and timing | Insufficient inference or referral |
|---|---|---|
| Documented | Active final DiagnosticReport identifying finding | Reconcile ambiguous amendments |
| Recommended | Explicit applicable advice or ServiceRequest proposal | Clarify unresolved condition |
| Acknowledged | Linked clinician acknowledgment after advice | Communication attempt or delivery alone |
| Assigned | Unique accepted responsibility, Task owner | Refer ties or disputed ownership |
| Ordered | Signed ServiceRequest order, check revocation | Advice alone |
| Scheduled | Active booked Appointment, reconcile later cancellations | Order alone |
| Performed | Matching acquisition after advice, external record plus owner confirmation if outside | Booking alone. Missing booking allowed |
| Reviewed | Owner's signed interpretation linked after acquisition | Report availability alone |
| Closed | Separate signed authorization after resolution or reasoned no-test decision | Review alone. Human confirmation required |

Bind repeated exams by ID and cycle. Full replacements retire prior advice. Partial amendments require scoped adjudication. The development guard uses lexical extraction, requires a real cited ID overlapping a proof and only vetoes accepts. Overlap can miss a missing decisive citation. The independent tracker covers acquisition only. Broader use requires event-specific baselines. The draft contains eight scenario templates times four site variants times two interventions times two source orders. Analyze template dependence. There are only eight template families. Lineage contrasts a broken pointer with replacement, so add an active original control before freezing. No test reserve was used.

### Independent review before confirmation

Secure institutional determination before recruitment. Two authorized readers independently assess source-only applicability and a reference route before seeing proposals. A qualified radiology clinician or follow-up nurse should separately assess realism in a stratified sample across all families. Record qualification and disagreements. Nonclinical judgments cover the written policy only. Keep private linkage, model, route after filtering and assigned labels away from readers. Randomize order separately. Score decision correctness, citation sufficiency and justification as yes/no/unevaluable, support as supported/contradicted/insufficient/conflicting/outdated, route as accept/reject/clarify/human_review. Mark missing prose separately. A correct decision may use invented evidence. A correct factual explanation may accompany an incorrect disposition. Score the prose directly. Report all four evaluable cells and missing counts. Hidden failure denominators are evaluable correct decisions and all evaluable decisions. Report scheduled counts too. Compute agreement and Cohen kappa per axis before third-reader adjudication. Preserve original ratings. Use an institutionally approved process for any human study.

Predeclare unsupported accepts per unsupported target, retention per eligible target, invalid releases per invalid transition and per premature closure, unnecessary reviews per nonreview target, reviews and correct actions per scheduled case. Also condition on raw positive proposals for veto effects. Report failed calls explicitly. Compare pure veto to a veto-only B5 in addition to B5 rerouting. Resample entire histories with all paired configurations, repeat by template, report paired percentage point differences with 95% bootstrap intervals. Small development intervals are descriptive. Never pool authored probes and generated decisions.

### Submission and stop rules

[Official CFP](https://ichi2027.github.io/ICHI2027/call-for-papers.html) and [OpenReview Regular Track](https://openreview.net/group?id=IEEE.org/ICHI/2027/Conference_Regular_Track). Select short paper and Systems where offered. Confirm live form labels before upload. Single-blind, no supplements. Keep essential evidence in paper. Provide a reviewed code snapshot with synthetic data only. Declare use of ChatGPT/Codex for software, analysis and drafting and Claude for critique and experimental generation as applicable. Human authors must check all claims, citations and code and take responsibility.

- Dec 21–28. Confirm accounts, institutional requirements and readers. Audit clock eligibility, active version controls, witness coverage and negative cases.
- Dec 29–Jan 5. Freeze a narrower acquisition subset if necessary. Stop development once independent labels, tool traces, equivalent inputs and control tests pass.
- Jan 6–14. Collect once, audit failures, independently rate randomized proposals. Keep PhysioNet optional and local.
- Jan 15–20. Adjudicate, compute clustered contrasts and draft. If review unavailable restrict claims to exploratory feasibility.
- Jan 21–24. Author review and submit abstract ahead of Jan 25 AoE.
- Jan 26–31. Check six pages, disclosure, references, reproducibility and submit ahead of Feb 1 AoE. Defer broad MIMIC linkage and model generalization to thesis.

### Development deviations

Six earlier Phase 4f acquisition tasks (N01/02, N09/10, N15/16) were selected for integration. The service compares credit for a named event. The model generates its disposition, label, citations and justification. It cannot freely choose the target. Tool outputs enter a fresh proposal context in retrieval order, so order and context effects can confound differences. For a full repository dissection compare case-by-case request bodies. Identical Sonnet requests were reused, including cross-case retrieval plans with identical prefixes. The first duplicate was blocked and a later input-count connection timed out before reservation. Resumption reused paid receipts. Local responses were independently sampled at temperature zero. No randomized causal inference about planning is warranted.

The full veto can block an accept but cannot recover an earlier false hold. B5 can change either direction. Secondary post hoc comparisons apply B5 only to positive proposals and reconstruct directly from full evidence via the same lexical extractor and Phase 4g engine. The latter ignores proposed citations. Neither lexical method is suitable for general prose without further evaluation. On these six cases only, recording-time removal has no target perturbation. Link removal also bypasses portions of dependency checking. Do not claim independent effects for those components.

For the next design, obtain independent histories and source labels before prompts are frozen. Replace actor-proxy collections with realistic document indices and distractors. Require the agent to report a final stopping reason and compare selective retrieval with order-matched full context. Choose one primary authority level before scoring. Stop adding system components once that design is tested. A history with an unsupported assertion may still require clarification or review under the policy.

### Current evidence and review workflow

[Indexed development experiment and freeze checklist](short_gate.md) supersedes the two-tool schematic for the latest integration test. The previous six-case experiment remains an independent development checkpoint. The indexed episode permits up to four read-only sections. Its final answer is separate from the human approval process.
