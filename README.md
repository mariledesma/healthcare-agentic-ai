# Evidence-Grounded Governance of Radiology Follow-up

Working paper: **Evidence-Grounded Governance of Agentic AI for Closed-Loop Management of Radiological Incidental Findings**. Proposed venue: IEEE ICHI 2027.

This branch studies whether structured, temporal evidence permits an agent's proposed workflow state. The implementation combines a bounded deterministic controller with local model generation and model-assisted semantic checks. It is a research prototype, not a clinically validated tracker. It accepts independently synthetic records only and executes no clinical actions.

## Active design · solo v2

Use the [single-author protocol](docs/ichi_primary.md), [fixed rubric](evaluation/solo/rubric.md), [source matrix](docs/solo_sources.md) and [development results](docs/solo_results.md). Run `python -m research.primary_ready`. The 44 distinct views preserve 32 matched comparisons and 12 groups. All previous recruitment, review kit and inter-rater instructions are historical only. No recruitment, clinical validation claims or external records in primary inference.

## Mac research checkout

Open this folder directly in Codex. This linked worktree uses the existing sibling Python environment. Check the branch and divergence before pulling. Use the pull command on a clean compatible tree.

```sh
cd "$HOME/Documents/healthcare-agentic-ai-radiology"
open .
git status -sb
git fetch origin research/radiology-governance
git log --left-right --oneline HEAD...@{upstream}
git pull --ff-only origin research/radiology-governance
source ../healthcare-agentic-ai/.venv/bin/activate
python -m pip check
python -m unittest discover -s tests
python -m research.portable_pilot --provider local
python -m uvicorn api.main:app --host 127.0.0.1 --port 8000
```

The preview checks locked inputs offline. Open http://127.0.0.1:8000/docs for the development API. Stop with Control-C. After reviewing and committing passing changes use `git push origin HEAD:research/radiology-governance`. See [working instructions](AGENTS.md).

## Current research checkpoint

[Phase 4f results and replay](docs/research_progress.md) cover 72 Sonnet generations and eight matched local calls. Governance improved exact routing from 28/36 to 34/36. The deterministic tracker reached 35/36. Three dependency checks failed in a separate stress test. Keep the official evaluation sealed.

[Phase 4e Sonnet comparison](docs/phase4e_results.md) preserves 64 new generations, matched local results and controlled proof-at-signoff experiments. Paid collection is closed. The [official protocol draft](evaluation/phase4e/official_draft.md) keeps the reserve sealed.

[Phase 4d local generalization study](docs/phase4d_generalization.md) preserves the frozen verifier, 12 new paired histories, all 24 local attempts and their provisional explanation audit.

[Phase 4c results and reproduction](docs/phase4c_results.md) cover claim-level evidence, report amendments and the evidence available at signoff. The local-only development endpoint is `POST /radiology/v6/assess`. Twelve new MedGemma calls and offline replay of both Pilot D archives are preserved.

## Prior model comparison

[Pilot D comparison](docs/pilot_d_comparison.md) records 20 Sonnet generations, 15 matched MedGemma responses, governance tradeoffs and the receipt audit. Paid collection is closed. Use the offline commands in that report for replay.

[Phase 4 local results](docs/phase4b_results.md) and the [original protocol](docs/pilot_d_protocol.md) describe the baseline and the new workflow. Use `POST /radiology/v5/assess` for a synthetic case, proposal and claims list of length zero or two.

## Prior local checkpoint

[Phase 4 local results](docs/phase4_local.md) cover state-specific citations, report advice and tracking events, parallel exams and policy precedence. Use `POST /radiology/v4/verify-patient` for this development version. The original pilot remains available for exact replay.

## Phase 3 baseline

See the [20-scenario MedGemma pilot results](docs/pilot_c_results.md) and [reproduction and Claude operating protocol](docs/pilot_c_protocol.md). The archived run includes failed attempts. The new `POST /radiology/v3/verify-patient` research endpoint accepts a synthetic v2 case and a list of proposals. It scopes evidence to each finding. The [completed Sonnet pilot](docs/sonnet_pilot_results.md) includes matched replay, spending and the observed costs of withholding correct state labels. Paid collection is closed.

## Earlier research checkpoint

Read the [research progress report](docs/research_progress.md) for the recovered experiment, explanation audit, temporal ablations, pilot limitations and proposed research distinction. The original verifier and its holdout remain reproducible. The separate `POST /radiology/v2/verify` research route accepts a synthetic version 2 case and a proposal. An optional atomic `claim` triggers local evidence interpretation. The study roster is server-side. The endpoint performs no clinical actions.

For a version 2 example, use the `case` and `proposal` fields of a row in the [temporal development study](results/radiology/temporal_dev_v2.json). Keep the sealed reserve out of development.

## Run locally

```sh
python3 run_prototype.py data/radiology/complete.json
python3 run_prototype.py data/radiology/scheduled_not_closed.json
python3 -m unittest discover -s tests -p 'test_*.py'
# With project dependencies installed:
python3 -m uvicorn api.main:app --reload
```

`POST /radiology/verify` accepts `case` and `proposal` objects. `GET /health` identifies the active radiology workflow. These endpoints do not use the old discharge tables. The local Ollama generator and semantic checker are connected; radiology persistence remains pending. See [local semantic workflow](docs/local_semantic_workflow.md) for generation, verification, API endpoints and test commands.

## Local model workflow

```sh
python3 run_prototype.py data/radiology/complete.json --generate --output results/radiology/new_run.json
python3 -m research.test_local_workflow --output results/radiology/new_smoke_run --generate
```

Semantic checks evaluate all claims and the full rationale, validate source quotations, and fail to human review when responses are incomplete or uncertain. Model judgments remain fallible and never override temporal or approval restrictions.

## Frozen local holdout

The [local holdout report](docs/local_holdout_a.md) covers 40 paired proposals on 20 new synthetic histories. Adding semantic verification reduced incorrect acceptances from 10 to 2 out of 20 challenges and reduced retention from 20 to 16 out of 20 controls. The [protocol](docs/local_holdout_protocol.md) and [five-phase plan](docs/research_phases.md) distinguish this local checkpoint from the later ICHI study.

Replay the saved responses offline with `python3 -m research.replay_local_holdout --run results/radiology/local_holdout_a`.

## Longitudinal development evaluation

The [65-scenario study](docs/longitudinal_evaluation.md) compares citation checks, temporal verification and the full local workflow on the same proposals across five synthetic patient histories. It includes conflicting report sections, corrected findings, stale reviews and premature closure. The [paired retest](results/radiology/longitudinal_v3/comparison.json) compares the original and revised verifiers. All 20 revised MedGemma responses passed source validation. The verifier retained 10 of 12 supported controls and falsely rejected two paraphrases. These development cases informed the changes and have no independent labels.

## Implemented foundation

- Versioned reports and longitudinal events with source, finding, examination, occurrence and recording identifiers/timestamps.
- Structured chain: identified → recommended → ordered → scheduled → performed → reviewed. Direct ordered → performed is supported when a scheduling record is absent.
- A proposal may assert the evidenced state; closure requires explicit human review and is never automatically authorized.
- Report amendments invalidate the older evidence chain; duplicate latest versions and declared conflicts escalate.
- Wrong-finding citations, future evidence, premature closure and execution requests are rejected.
- Cancellations reset the relevant chain. Outside-network/unconfirmed evidence and documented no-follow-up decisions escalate; they do not automatically resolve a case.
- Missing documentation describes the last evidenced state, not proof an action never happened.
- Audit logging, content hashes and the local annotation instrument are retained. No self-review pilot is active.

Read [migration and scope](docs/radiology_transition.md) for preservation details and remaining work. Read [case contract](docs/radiology_case_contract.md) before authoring examples.

## Previous discharge research

Archive branch: `archive/discharge-before-radiology-2026-12-15`, commit `b9977cd`. This preserves the prior implementation, UI, datasets, experiments, annotation tools and documentation. The current branch removes their discharge-specific implementations rather than relabeling old results as radiology findings.

To inspect without switching branches: `git show archive/discharge-before-radiology-2026-12-15:README.md`.

## External evidence

[PhysioNet access, mapping and offline commands](docs/physionet.md) cover the synthetic-tested local adapter. Run `python -m unittest discover -s tests -p test_clinical_local.py` for fixture tests. Keep all real data outside Git and Codex.

## Phase 4g

Run `python -m research.phase4g` for frozen dependency replay and `python -m research.radnli_smoke` for three invented pairs using local Ollama. See [offline instructions](docs/physionet.md) and [results](docs/research_progress.md). The new research decision function is research.phase4g.decision. Historical endpoints retain their original behavior.

## IEEE ICHI 2027 Systems short paper

[Focused question, event contract, agent diagram, annotation and schedule](docs/ichi_short.md). Use `python -m research.short_results` to reproduce the paired pilot from saved responses. The draft benchmark is unscored. The prior Phase 4f archive remains separate. Never run commercial collection on external data.

### Pre-freeze comparison

[Historical acquisition benchmark](evaluation/short_v2/README.md). Run `python -m unittest discover -s tests -p test_short_v2.py` for offline checks. The versioned draft is unscored.

## Indexed development study and private review

Read [the evidence and freeze checklist](docs/short_gate.md). Offline replay uses `python -m research.index_summary`. Verify the candidate inventory with `python -m research.preflight_short | diff - evaluation/short_v2/candidate_hashes.json`. The current roster is unscored. The private_review directory stays local.

[Experimental evidence-gap recovery](docs/recovery_pilot.md) includes the pilot and negative results. Reproduce offline with `python -m research.gap_analysis` and `python -m research.gap_audit`.

[Controlled omissions, ordinary reconsideration and recovery](docs/missed.md) includes matched development results and offline reproduction with `python -m research.missed_analysis`.

[Voluntary retrieval on 16-document development charts](docs/natural.md) compares equal inference budgets and preserves failed and compact MedGemma runs separately.

[Current Systems protocol](docs/ichi_primary.md) · [Language reconstruction, retrieval and strong-verifier rehearsal](docs/typed.md). Offline reproduction with `python -m research.typed_analysis`.

### January 1 primary candidate and manuscript

Start with [the private author audit instructions](docs/ichi_primary.md). Check the candidate offline with `python -m research.solo_run`. No personal judgments or primary results are supplied. [Matched wording results](docs/solo_results.md) and the [IEEE source draft](manuscript/ichi.tex) cover development evidence only. Keep all personal work under ignored solo_work.

### Current primary candidate · v3.0

Use [the revised acquisition protocol](docs/acquisition_v3.md) instead of the earlier collection commands. The private 44-view source workbook remains valid. No primary labels or inference yet. The [manuscript](manuscript/acquisition.tex) and [development calibration](docs/research_progress.md) distinguish full-history and filtered comparisons. Offline checks

```sh
python -m research.acquisition_v3 | diff - evaluation/solo/acquisition_v3.json
python -m research.cutoff_score | diff - results/radiology/cutoff_dev/analysis.json
python -m research.review_bundle
tectonic manuscript/acquisition.tex
```
