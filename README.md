# Evidence-Grounded Governance of Radiology Follow-up

Working paper: **Evidence-Grounded Governance of Agentic AI for Closed-Loop Management of Radiological Incidental Findings**. Proposed venue: IEEE ICHI 2027; submission requirements and novelty have not yet been verified.

This branch studies whether structured, temporal evidence permits an agent's proposed workflow state. The initial implementation is a deterministic governance foundation, not a completed agentic system or a clinically validated tracker. It accepts independently synthetic records only and executes no clinical actions.

## Run locally

```sh
python3 run_prototype.py data/radiology/complete.json
python3 run_prototype.py data/radiology/scheduled_not_closed.json
python3 -m unittest discover -s tests -p 'test_*.py'
# With project dependencies installed:
python3 -m uvicorn api.main:app --reload
```

`POST /radiology/verify` accepts `case` and `proposal` objects. `GET /health` identifies the active radiology workflow. These endpoints do not use the old discharge tables. The generic database connection infrastructure and Ollama client remain available; radiology persistence and generation integration are pending.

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
