# Development calibration · December 30

Ten invented states in five wording pairs. Before inference the intended acquisition labels in pair order are supported, contradicted, insufficient, supported and conflicting. Each has a wrong-exam distractor and booking. Pair four uses independently supplied occurrence metadata and later recording. Pair five has two opposing accounts. No held-out examples or independent judgments. Compare full-chart lexical versus reconstructed event classification, exact verdict and failure-inclusive denominators. Reject altered or partial quotations. Do not release claims on reconstruction alone.

Recovery calibration starts with report and booking visible. Compare identical initial proposals with veto, generic feedback, typed prerequisite feedback and full-chart reconsideration. Use one model choice per read, at most two reads then one revision in every active follow-up arm. Full chart can inspect twice. Allow early stops. Same 512 output ceiling per slot. No additional attempts after final check. Record tool choices, citations, route, costs and reasons. This is induced partial access, not a spontaneous omission estimate. Apply original gate on all releases. Do not pool with primary.

### Post hoc tool-description diagnostic

All ten generic and typed investigations stopped without reading. Keep them intact. On TEXT-1a, 2a, 3b and 5a (positive, denial, hedge, opposition), change only the generic and typed planning instructions together to describe actual tools and the goal of investigating an apparently justified withholding. Reuse original initial and full responses. Same free stop, two-read ceiling, revision and gate. This cannot separate goal wording from tool description or estimate out-of-sample accuracy. Same shared spending ledger and cap.

### Primary transport rehearsal only

Use the original six natural histories with the two archived initial proposals per history (Sonnet and compact MedGemma). Only the seven approvals get two verifier prompts each. Reuse existing operational routes. Only two unsupported approvals. Compare binary release on matched inputs, no rescue. Do not estimate justification for compact outputs. Batch limit 14, combined worst reservation including already billed stages $0.681412. No new primary data.

## Results · exploratory, synthetic, December 30

Protocol commits 1ee9e6d and 7ac7272. Only development cases. Evidence classes are source-level operational judgments, never human ground truth. The model supplies principal event type, finding prefix, polarity/uncertainty, ID and exact quote. Join exam, actor, patient, version, cycle, event time, recording time and any explicit links from immutable metadata. The phase 4g proof resolves dependencies by identity, chronology, authority and version. This is not free-text timestamp or relation extraction. Reject incomplete sets, duplicates and quote/finding mismatches. Score reconstruction separately. No model can authorize clinical actions or override the original veto.

| Evidence method | Direct classification | Variant classification | Invalid reconstructions |
|---|---:|---:|---:|
| Lexical + proof | 5/5 | 1/5 | 0/10 |
| Sonnet + proof | 5/5 | 5/5 | 0/10 |
| MedGemma + proof | 0/5 | 0/5 | 10/10 |

Invalid reconstructions count as failures. All ten MedGemma outputs stopped normally at the 768-token extraction cap or earlier, but assigned B's scan y to A despite quoting B. Strict validation blocked each entire ledger. This repeated distractor is one systematic failure. Post hoc source-level agreement on event, polarity and finding was 46/52 lexical, 52/52 Sonnet and 29/52 local, with repeated sources and no independent ratings. The hedge was correctly classified as insufficient by lexical checks even when the event type was wrong. The calibration does not establish generalization. The 512-token long-form MedGemma failure in the earlier study remains unresolved.

| Staged strategy | Exact route /10 | Valid accepted /4 | Unsupported released /6 | Human review /10 |
|---|---:|---:|---:|---:|
| Initial + veto | 4 | 0 | 0 | 6 |
| Generic | 2 | 0 | 0 | 6 |
| Typed | 2 | 0 | 0 | 6 |
| Full | 4 | 2 | 0 | 6 |
| Independent tracker | 6 | 2 | 1 | 1 |

Each arm could take up to two planning turns and one revision at 512 tokens per turn. Identical calls were reused. Both limited-context arms stopped with no reads on all ten states. The controller translated stop-withhold to clarification unless review was mandatory, reducing exact route scores. Full context recovered two direct positives. Unrecognized paraphrases can look like competing index reports to the original lexical gate, forcing review even on otherwise supported revisions. The tracker accepted an uncertain examination. No safety inference from six negative states.

In the separately registered four-state diagnostic, generic and typed both scored 3/4 exact, restored 1/1 valid and released 0/3 unsupported. The tracker scored 4/4. On TEXT-5a generic stopped after reading the log and proposed acceptance. Typed read the correction after observing acquisition and revised to rejection. The independent gate required human review for both. This illustrates an information-dependent policy and alternative stop decisions, but does not isolate the causal effect of the observation. Each trace allows one final resubmission. The study does not demonstrate a benefit of extra revision cycles. The [trace](../results/radiology/typed/sonnet/probe-TEXT-5a.json) separates model and gate actions.

### Baseline rehearsal

Seven saved approvals from 12 initial proposals in six earlier development histories. Two were unsupported, both from compact MedGemma. Citation-only released 2/2 and retained 5/5. Both Sonnet verifier prompts released 0/2 and retained 5/5. The event veto released 0/2 and retained 4/5. SEEK-2 had a real owner assignment missing from the original citations. Both model reviewers inferred it from the chart, only the rubric returned its ID in the citation list. Equal veto authority and input access do not imply equal evidence requirements. Report citation quality separately from disposition. No measured advantage over either model verifier here.

### Reproduction and costs

Run from the project environment without credentials.

```sh
python -m research.typed_analysis | diff - results/radiology/typed/analysis.json
python -m unittest discover -s tests -p test_typed.py
python -m research.preflight_short
```

Sonnet 5.5 low effort, between_tools, 512 tokens. 47 serial generations ($0.222532, 90.75 s summed provider time), ten batch extractions ($0.027672, about 131 s batch elapsed), 14 batch verifier responses ($0.055940, about 83 s). 151,683 input, 8,639 output, zero reported cache/thinking tokens. A connectivity failure interrupted a count and polling. Resumed using saved requests and existing ticket. No duplicate paid retries. Local extraction 7,907 input, 1,943 output and 359.76 s. Latencies are not directly comparable across transports. [Pricing](https://platform.claude.com/docs/en/about-claude/pricing) $2/$10 per million standard input/output, half for batch. Before future work add the separate $0.083612 batch settlement to the sum of serial ledgers. Ledger-based cumulative estimate $1.996958. No open requests.

The 22 distinct development proposals with explanations have private randomized packets generated via research.typed_review. Reused proposals are rated once per chart. Ratings pending. Explicit stop decisions with no prose revision cannot be assigned justification validity. Do not distribute before institutional authorization. Keep reader forms, mappings and judgments outside version control.
