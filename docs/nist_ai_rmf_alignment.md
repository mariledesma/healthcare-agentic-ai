# Project alignment with NIST AI RMF 1.0

This is a project-authored, partial current/target profile for synthetic discharge-coordination research. It is not a NIST-issued profile, certification, legal compliance assessment, or permission for clinical deployment. The AI RMF is voluntary and organizes risk work through GOVERN, MAP, MEASURE and MANAGE. Governance spans the lifecycle. Source: [NIST AI RMF 1.0, January 2023](https://doi.org/10.6028/NIST.AI.100-1), Part 2, Tables 1–4.

The mappings below are our interpretation of relevant subcategories. They identify work to do; they do not assert that an outcome has been achieved.

| Function and selected subcategories | Current project evidence | Target and remaining gap |
|---|---|---|
| GOVERN 1.3, 1.5, 2.1, 3.2 | Versioned profile; proposed responsibilities; documented review boundaries | Named owners, approved risk tolerances, reviewer training and a recorded review schedule |
| MAP 2.2, 2.3, 3.5, 5.1 | Synthetic workflow scope; explicit verifier limitations; paired study protocol | Stakeholder interviews, independent required-task labels, impact assessment and realistic review constraints |
| MEASURE 1.3, 2.1, 2.5–2.11 | Comparison runner, regression tests, failure examples and audit artifacts | Independent held-out results, human evaluation, privacy/security assessment and justified subgroup analysis |
| MANAGE 1.4, 2.4, 3.2, 4.3 | Rejection/review routing; preserved proposals; model/configuration provenance | Exercised incident response, accountable residual-risk decisions and restart criteria |

## System context and people affected

The system proposes discharge-coordination tasks from synthetic structured records. A deterministic controller inspects evidence, checks proposals and routes review. The local language model generates text; it does not independently plan arbitrary tool actions. Rule-based tasks, policy controls, review storage and the user interface are separate components. Retrieval and Q-learning remain exploratory and do not authorize recommendations.

Intended research users are the developer and invited evaluators. Potential future affected parties include patients, caregivers, nurses, case managers, clinicians and administrators. Foreseeable harms include misleading recommendations, omitted work, unnecessary delays, excessive reviewer burden and misplaced confidence in verified-looking text. The prototype does not authorize discharge, prescribe, change doses or execute care. Human approval in the research interface is a recorded review decision, not a clinical order.

Proposed accountable roles appear in `governance/rmf_profile.json`. Every actual owner remains unassigned until someone accepts responsibility. A technical lead maintains controls; an evaluation lead manages splits and analysis; a domain reviewer adjudicates evidence; a data steward handles data access; the research lead records scope and residual-risk decisions. One person may fill multiple roles, but report developer–evaluator overlap explicitly. Mentor endorsement and independent clinical review have not been inferred.

## Risk register and tolerances

The machine-readable register lists eight open risks, existing artifacts, residual limitations and next actions. Severity labels are provisional project priorities; likelihood has not been estimated. They are not measured patient-risk probabilities. Existing code is evidence of an implemented mechanism, not evidence that its associated risk is solved.

Four proposed acceptance criteria cover unsupported release, supported rejection, required-task retention and review fraction. Thresholds intentionally remain null. Before final evaluation, the research team and domain reviewers should record tolerances and their rationale, including unacceptable failure types and tradeoffs. NIST does not supply numerical thresholds for this discharge prototype. A review count cannot establish manageable workload without reviewer time and capacity observations.

The assessment command records current evidence and unresolved criteria. It never returns a clinical release authorization or an overall compliance score. Even an observed mean within an approved threshold requires interpretation of uncertainty, sample size, error severity and representativeness.

```bash
python3 -m research.verification_study evaluate --data data/verification/development_example.json --output results/verification/rmf_development.json
python3 -m research.rmf_assessment --report results/verification/rmf_development.json --output results/verification/rmf_assessment.json
python3 -m unittest tests.test_rmf_assessment tests.test_verification_study
```

Existing reports remain immutable evidence of earlier code. Adding a module changes the implementation inventory; generate a new report rather than altering old hashes. The assessment verifies file existence and study metadata, not reviewer identity or substantive adequacy. An independent-review record is a declared reference, which a human must inspect.

## Trustworthiness work specific to this project

| Concern | Evidence and next evaluation |
|---|---|
| Validity and reliability | Independently labeled natural outputs; template-disjoint holdout; repeat generations; paired uncertainty; compare with rules |
| Safety | Record unsupported release, lost valid tasks and severe failure examples; do not equate exact-field matches with true rationale |
| Security and resilience | Test missing data, contradictory observations, instruction-like text, malformed output and unavailable model services; independent attack families remain needed |
| Accountability and transparency | Preserve raw proposals, source snapshots, decisions and versions; authenticated reviewer identity remains a gap |
| Explanation and interpretation | Show source links and rejection reasons; assess whether reviewers correctly understand the verifier's limited scope |
| Privacy | Continue synthetic-only evaluation; real-data access, retention and deletion controls remain unevaluated |
| Fairness | Prespecify relevant workflow and population comparisons with domain input; do not invent demographic fields or infer fairness from aggregate synthetic accuracy |

These are proposed project tasks informed by the framework, not completed assessments.

## Monitoring and incident procedure

Proposed cadence: review the register before each experiment freeze, after each model/prompt/verifier/data change, and at each research milestone. The assigned lead should record the date, evidence, decision and unresolved actions. No background monitoring service has been added.

A newly observed unsupported release, incorrect loss of a required task, approval bypass, sensitive-data exposure or unexpected drift should create an incident entry with: incident ID; detection date; artifact/run and version hashes; risk ID; expected/observed behavior; affected scope; containment; assigned owner; corrective action; regression evidence; residual risk; and restart decision. Store references rather than copying sensitive records into an incident log.

For a research incident, stop the affected inference/evaluation workflow, retain its artifacts, and review source records through a manual process. Offline rules are a diagnostic comparator, not a validated clinical fallback. The responsible person assesses the failure, updates development tests, and records a restart decision. A changed verifier needs a new frozen evaluation; the previous holdout becomes development evidence if used for tuning. No notification is sent automatically, and no operational deactivation mechanism is claimed by this document.

## Human evaluation: pilot prepared, results pending

The [self-review pilot](self_review_pilot.md) now captures judgments, active time and qualitative feedback locally. Its provisional reference agreement and author feedback are instrument-development evidence; no participant results exist until a session is completed.

For the subsequent independent study, conduct a bounded reviewer study after institutional determination of applicable research requirements. Recruit relevant discharge-workflow expertise and document roles and experience. Counterbalance conditions, avoid repeated exposure to the same case across conditions for a reviewer, and include difficult but supported recommendations alongside errors. Prespecify sample selection and analysis before collecting outcomes.

Measure final adjudicated task correctness/completeness, review seconds, missed unsupported clauses, unnecessary corrections, disagreement, queue items remaining and decisions to request clarification. Obtain qualitative feedback on source clarity, misleading verification cues, workload and appropriate reliance. Use an explicit coding scheme, preserve contrary feedback and report how many reviewers/cases contributed. Do not claim thematic saturation or expert validation without conducting that work. Human-review effectiveness and actual workflow turnaround remain unmeasured today.
