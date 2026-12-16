# Radiology transition

The December 15 plan prioritizes evidence grounding (RQ1), temporal/state verification (RQ2), and escalation (RQ3). RQ2 is the intended distinguishing contribution, subject to literature review. Baseline/ablation analysis supports these questions; cross-model experiments are secondary.

## Preservation and removals

The complete tracked discharge working state, including previously uncommitted work, was committed on `archive/discharge-before-radiology-2026-12-15` before removal. New work uses `research/radiology-governance` in the same directory. The local origin remote remains unchanged. Synced `sources/` and other working directories were not edited.

Removed from this branch: discharge agents and prompts, task/barrier taxonomies, discharge policies, database models and routes, discharge UI, scenario generators, discharge datasets/results and their tests, retrieval/RL experiments, CVPR abstract and discharge-specific study/profile documentation. They remain recoverable from the archive branch. Ignored environment files and installed dependencies are not versioned by this archive.

Retained/adapted: FastAPI entry point, generic database connection and local LLM client, audit logger, content hashing, annotation instrument with radiology wording, and artifact-validation helpers. The old database itself was not migrated, modified or deleted. No production deployment, credentials, paid API calls or data downloads were performed.

## Current limitations and next work

This is the architecture-transition foundation, not completion of the research plan. The [phase plan](research_phases.md) distinguishes development fixtures from the frozen local synthetic holdout. Both have author-assigned expectations. Independent clinical labels, real report data and a novelty assessment remain outstanding.

1. Confirm research scope/authorship and review the cited competing studies using their actual full papers; references in the plan are not sufficient bibliographic evidence.
2. Review and extend the explicit evidence/state contract with domain expertise. Alternative clinical resolutions, conditional follow-up and finding identity across report families need richer representations.
3. Semantic claim verification is now implemented through local model judgments plus deterministic citation/coverage checks; see `local_semantic_workflow.md`. Independent validation of its judgments remains pending.
4. Local Ollama generation and verification are connected to CLI/API with raw responses, usage, timing and model provenance. Commercial-provider adapters and spending controls remain pending.
5. Add radiology persistence and UI using new tables, without touching the archived discharge database. Implement authenticated review decisions before automatic state commits.
6. Build base-patient-separated synthetic cases and independent reference judgments, including valid paraphrases. Preserve real report provenance separately from simulated workflow events if credentialed data later become authorized.
7. Implement and run B1–B4/full-system comparisons. The `temporal=False` function is a citation-only ablation, not a complete LLM baseline. All full-system API calls use temporal verification.
8. Rebuild a radiology-specific NIST alignment profile and evaluation report. The prior discharge profile is archived rather than presented as current evidence.

The retained human-review instrument is available for later annotation; the user has canceled the self-review pilot. No new pilot session was generated.
