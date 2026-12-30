# Voluntary retrieval omissions · development protocol

Six separate synthetic charts sharing one template. Each contains 16 documents from eight sections spanning 55 days. No forced removal. The model can select all sections on the first call, then propose a disposition. Measure failure to retrieve any required document separately from failure to cite a document already retrieved.

Before collection, require D01, D03 and D14 as the common diagnostic evidence. Include D05 for external confirmations (2 and 5) and D15 for the conflicting denial (4). This is coverage of prespecified discriminating documents, not a claim that reading these suffices to prove absence. Expected routes in order are accept (local), accept (owner confirmation), accept (delayed scanner reconciliation), human review (opposition), human review (different confirmer), reject (other finding). Only development labels, no clinical validation.

All arms start from the same model selection and proposal. Two additional inference slots each, 512 output tokens per slot. Audit the gap, then reconsider. Ordinary sees all records twice. Fixed and adaptive audit the same prior evidence. Fixed adds the first two unread sections in radiology, imaging log, coordination, outside records, reconciliation, appointments, orders, correspondence order. Adaptive requests zero to two unread sections, first two unique choices honored. Preserve chronological presentation and identical revision instruction. Reuse identical requests. Equal generation ceilings do not imply equal input lengths. Use the same full-ledger safety gate on every route. It can detect conflicts independently of model reads. No simulation of downstream clinical action.

Report actual omissions per six, incomplete to complete coverage among omissions, checked restorations among supported initial nonacceptances, unsupported acceptance per three, exact routes per six, model-only routes, costs and reads. Retain failures as failed observations. No replacement or selecting charts by outcome. Descriptive only given shared template. Expected Sonnet spend about $0.32, hard cumulative limit $0.47, 48 generations maximum, no automatic retry. No sealed examples.

### Separate exploratory local format control

After the first two local initial answers truncated at 512 generated tokens, specify a separate MedGemma run for all six histories. Replay the original section choices after checking request identity. Suppress free-text explanation on initial and revision calls only, retaining actions, labels, citations, all records, model settings, two follow-up slots and the 512 cap. This cannot measure justification and is not directly comparable to Sonnet. Never replace a failed original with the new response. If every section was chosen, all three follow-ups become identical. In this case the single shared result supports no comparative inference. Initial document coverage is measurable from the actual input even for truncated answers.

## Development results · December 30, 2026

Neither model missed a required document in its first six selections. Sonnet opened 36/48 sections (72/96 documents), MedGemma 48/48 (96/96). Recovery conditional on omission has denominator zero for both. This is a one-step, multi-section first choice from a descriptive index. Later adaptive choice depends on the initial evidence and proposal. These are simulated retrieval decisions. The histories share section layout and chronology. Before collection, two correspondence notes were rephrased as acknowledgments because the lexical parser treated unclassified messages as competing report sources. This favors the structured tracker and limits generalization.

| Model and strategy | Raw exact | Checked exact | Checked retained | Raw unsupported accepted | Checked unsupported accepted | Review |
|---|---:|---:|---:|---:|---:|---:|
| Sonnet first | 5/6 | 5/6 | 2/3 | 0/3 | 0/3 | 3/6 |
| Sonnet ordinary | 5/6 | 5/6 | 2/3 | 0/3 | 0/3 | 3/6 |
| Sonnet fixed | 5/6 | 5/6 | 2/3 | 0/3 | 0/3 | 3/6 |
| Sonnet adaptive | 6/6 | 6/6 | 3/3 | 0/3 | 0/3 | 2/6 |
| MedGemma compact first | 3/6 | 5/6 | 2/3 | 2/3 | 0/3 | 2/6 |
| MedGemma compact all three shared follow-ups | 3/6 | 5/6 | 2/3 | 3/3 | 0/3 | 2/6 |

Original MedGemma 1.5 4B generated 6/6 truncated initial proposals. All six remain failures. No follow-up arm was reached. Zero releases from failed calls must not be scored as safety. Compact results are a separate format intervention. Their six selections were replayed. With nothing unread, all arms produced byte-equivalent requests and shared the same follow-up observations. The independent tracker got 6/6 on these vocabulary-controlled cases.

In all six Sonnet histories both fixed and adaptive retrieval added appointments and orders. All three revision arms saw the same full records. On SEEK-2 only, adaptive audit identified acquisition as the gap while the others chose ownership. The adaptive revision accepted the external confirmation using D05. The others cited D05 but demanded another owner designation. This one change is compatible with a change in framing or generation variability. It cannot demonstrate a benefit of targeted retrieval. MedGemma saw D05 but omitted it from its citations. Its compact revision also changed a rejection to an acceptance on disputed SEEK-4. Independent checks routed that case to review. No human validation or inferential tests. Future comparisons need independently varied indexes and naturally sparse retrieval before budgeting more recovery runs.

### Resource accounting and replay

Sonnet 5.5 low effort, between_tools, used 39 generations plus nine exact reuses, 143,300 input / 2,452 output tokens, zero reported cache or thinking tokens, 90.21 s and $0.311120. Each arm had 12 logical follow-up slots. Counting reused requests at their stand-alone token counts gives ordinary 50,864/842, fixed 48,014/842 and adaptive 48,519/958. Actual charges per arm depend on reuse order. Local original 12 generations, 29,225/3,294 tokens, 748.19 s. Compact added 18 generations, 62,444/1,051 tokens, 1,078.02 s. Collector times include overhead. No retries. Protocol 4d5d6c3 and separate format control recorded in Git. All inputs, responses, reuse links, paired rows, receipts and archive hashes are under [natural](../results/radiology/natural/).

```sh
python -m research.natural_analysis | diff - results/radiology/natural/analysis.json
python -m unittest discover -s tests -p test_natural.py
```
