# Acquisition v3 · revised prospective comparison

Supersedes the **unrun** v2.1 collection at 0c27724. Preserve its candidate and controller. Use v3 commands exclusively. No human recruitment, clinical data or external labels. This is a controlled single-author synthetic systems study. [Source register](solo_sources.md) and [reference rubric](../evaluation/solo/rubric.md) remain unchanged. No source label, reference route or intervention ID is passed to an agent or verifier.

## Eligibility and authority

The read-only Sonnet 5.5 agent receives only an as-of directory. It chooses IDs and investigates gaps over up to four read decisions, then proposes one disposition. Record tool observations, source count, evidence gaps, stop decisions, malformed attempts, timestamps, costs and failures. Inspect trajectories for actual adaptation. Revision after veto is a separate development task. The agent never orders imaging, alters records or closes cases.

Join every original full history to its original eligible view and verify exact agreement after masking identifiers. Only the retrospective auditors get future documentation. They see the complete raw chronology with occurrence and recording timestamps and the original cutoff. A source must match the patient and satisfy occurrence ≤ recording ≤ cutoff. Later corrections must neither justify nor invalidate a historical decision. Full and filtered LLM calls differ only in source visibility. Both see which documents the agent read. Withholdings cannot be promoted. No call is repeated when payloads match.

1. Existence checks only authentic IDs in the retrospective archive. It can flag a release despite unavailable evidence. This deliberately weak diagnostic has no authority.
2. Metadata checks nonempty observed citations, time, patient, exam, cycle, supplied A/B finding prefix when present and current version via the maximum eligible matching radiologist version. This proxy relies on the synthetic version convention. It does not inspect acquisition language or require prerequisites.
3. Plain and rubric Sonnet use identical proposals, authority, policy, observations and input histories. Record raw opinions before any guard. Operational comparator releases require accept plus supported, eligible observed proposal IDs and nonempty eligible reviewer citations. A successful metadata check does not establish semantic adequacy. Unconstrained opinions expose errors that this common visibility guard masks.
4. The event gate receives the same full history, computes eligibility internally, and checks current evidence, dependencies, authority, affirmative acquisition and observed witness citations. It alone may release an advisory claim. Tracker and ungoverned generator remain standalone comparisons.

## Analysis fixed before outcomes

Primary contrast is event minus full-history structured Sonnet, on **natural** proposals. Joint endpoints are released / all author-nonsupported states and retained / all author-supported states. Repeat within original approvals and paired complete outputs. Report raw verifier opinions, plain, existence, metadata, tracker, high effort and filtered configurations separately. Missing malformed outputs are nonreleases with failure counts and upper bounds. No outcome-based retries. Score raw agent and tracker routes, simulated review among non-review references and citation sufficiency. Code only original explanations before viewing arm scores, crossing exact route correctness with valid/invalid reasons and counting missing, failed and unevaluable separately.

Use 44 distinct snapshots, 32 matched interventions and 12 overlap components (8 × 2 and 4 × 7). Use paired percentage-point differences, discordances and descriptive percentile intervals from 10,000 whole-component bootstrap draws, seed 42. Exclude undefined draws with counts. Show component counts and omit-one-family estimates. Shared authorship and templates persist. No effective independent patient count or significance claim. No primary expansion before this audit. Eight new defensible independent families would require additional design, overlap checks and author review. Rephrasing four documents would not provide them.

Only four states differ between full and filtered histories. Report those separately, including how many raw approvals actually elicited verification. Availability and the seen-ID list can both reveal a late source. This tests exposure to additional records under a fixed policy, not unaided temporal reasoning. A filter audit cannot isolate the full event algorithm. Metadata versus event contrasts bundle semantic, authority and prerequisite checks.

Secondary fixed replay uses both endpoints of every booking, finding, availability and replacement intervention. A single assertion and the same report, advice and purported scan identifiers are used independent of labels. All eligible records count as read in this simulated all-record comparator. A late ID is a deliberately injected retrospective error, never an agent observation. Sixteen pairs reduce to 20 distinct proposals in four components. Reuse shared controls once. Score with the locked author labels even if intended contrasts fail. Never combine with natural rates. Report descriptive counts first given the four groups.

## Collection and limits

Serial standard claude-sonnet-5-5, between_tools, 512 maximum output, low effort except high structured sensitivity at the same cap. Development tested high at 1024 only, so report truncations separately. No retries, auto-credit or cache writes. Model calls are content-addressed and reused across stages. Up to 220 agent slots and 3 × 64 full verifier slots plus 2 × 8 distinct filtered slots = 428 standard generations. At 2,300 input and 155 output each this upper-volume planning scenario costs $2.6322. A 7,000 input plus 512 output reservation yields $8.18336 before controls. Actual cap $1.90 and total repository accounting at most $4, preserving $1 of original funds. Check current account balance before locking. A cap stop leaves an incomplete experiment. Document any change before resuming. No selection by observed performance. GPT adapter is an unexecuted request template, outside the primary contrast. Adding a funded cross-family arm requires a separate version before collection.

## Private author procedure

Use the existing blank solo_work/author-final.html and original rubric. Save all 44 personally resolved rows to solo_work/author-audit.json. Never guess unresolved items. Record ambiguity and stop for unresolved material rules. Document exposure privately in solo_work/provenance.json as described in [v2 checklist step 4](ichi_primary.md). Do not run v2 collection or lock. From the project root with the research environment active

```sh
python -m research.solo_reference check
python -m research.acquisition_v3 | diff - evaluation/solo/acquisition_v3.json
# Only after signoff, provenance review and funding decision
python -m research.solo_reference lock-author-audit
python -m research.acquisition_v3 lock
```

Only after explicit start approval use research.acquisition_v3 collect-approved. Then use prepare to create the private explanations_v3.json packet, code validity, citation sufficiency, decisive IDs and basis under the locked rubric, and only then use score. Keep raw results private until audit completion. Do not share clinical data, any answers, auth files or participant material.
