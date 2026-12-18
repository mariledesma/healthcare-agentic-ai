## December 18, 2026 · Phase 4f recovery and decision audit

The Mac reconciliation at 539a95c joined the original worktree edits (5043a70) to the experiment history. The removed module docstring triggered 35 checksum errors. Restoring the locked file yielded 227/227 passing software tests. The earlier README wording survives. Commit 7cae86d fixed 18 synthetic patient pairs, 20a494e added scoring, 713658a archived Claude and 8db797f specified follow-up probes. The local audit and analyses were recovered from untracked files. [Protocol](../evaluation/phase4f/protocol.md) · [individual outcomes](../results/radiology/phase4f/analysis/metrics.json) · [local comparison](../results/radiology/phase4f/secondary.json)

### RQ2 and evidence sufficiency

The research checker stores DOCUMENTED, RECOMMENDED, ACKNOWLEDGED, ASSIGNED, ORDERED, SCHEDULED, PERFORMED, REVIEWED and CLOSED as distinct assertions. It checks patient, finding, surveillance cycle, exam, report replacement chain and cutoff. An authorized replacement retires earlier advice. Separate linked acknowledgment and ownership statements establish receipt and responsibility. Orders and active bookings establish their own events. A linked cancellation retires its slot. Acquisition after applicable advice can count without scheduling. Outside acquisition requires owner confirmation and a document ID. Review links the responsible reader to the exam. Resolution after review or a reasoned owner decision against testing needs separate signed closure and human confirmation. Necessary evidence must be recorded by signoff. Missing support, explicit opposition, competing accounts and retired support yield different classifications. No actions execute. [Algorithm](../research/phase4f_proof.py)

| Method | Exact route | Class | Retained | Review precision | Recall |
|---|---:|---:|---:|---:|---:|
| Lexical extraction plus same checker |35/36|35/36|15/16|7/8|7/7|
| Direct Claude |23/36|28/36|12/16|6/8|6/7|
| Claude with extraction |28/36|31/36|14/16|7/7|7/7|
| Citation existence replay |28/36|31/36|14/16|7/7|7/7|
| Full reconstruction |34/36|35/36|15/16|6/6|6/7|

RQ1 and RQ3. Each row allowed 0/16 unsupported claims, 0/12 invalid transitions and 0/2 premature closures. Full checking rejected one eligible claim. External acquisition became acknowledgment in N29 and N30, causing a missed referral and false rejection. The lexical system missed the valid paraphrase N20. Full review burden was 6/36 with 0/29 unnecessary referrals. Human effort remains unmeasured.

RQ4. Direct and extraction prompts each used an independent single call per case. All downstream comparisons replay extracted events. Exact route improved by 16.7 percentage points over extraction alone (18-patient paired bootstrap 95% interval 2.8 to 30.6). Six gains changed clarification to rejection. Binary accuracy rose only from 34/36 to 35/36. Full minus lexical was −2.8 points (−16.7 to 8.3). Both routes correct on changed pairs rose from 7/14 to 13/14 and on invariant pairs from 3/4 to 4/4. Removing the conditional pair with a simultaneous actor change gives 26/34 versus 32/34.

Presence alone released 8/16 unsupported claims. Removing identity, time, replacement, assertion polarity or prerequisite checks released 3, 1, 1, 3 or 2 respectively. Removing confirmation bypassed 4/7 required reviews. Removing escalation missed 7/7. Extraction matched 140/143 event tuples. Explicit finding prefixes simplify association. Both Claude arms covered required citations on 30/36 and misclassified evidence on 3/16 withheld unsupported claims.

Provisional unblinded AI coding of observable explanations gave correct-valid, correct-invalid, incorrect-valid and incorrect-invalid counts of 18/4/7/5 direct and 24/3/6/2 extracted. Two and one ambiguous judgments remain separate. Hidden failures occurred in 4/22 and 3/27 assessable correct routes, 4/34 and 3/35 assessed overall, or 4/36 and 3/36 scheduled. Before recruitment obtain institutional review determination. Give two independent qualified reviewers only the shuffled masked packet and policy, withholding linkage and reference labels. Record support, route, citations, timing, prose validity, uncertainty, time and comments independently. Report agreement, kappa and disagreements before third-reader adjudication.

RQ5. On four exploratory pairs chosen during Claude collection, medgemma1.5:4b returned 8/8 parseable but incomplete lists (7/27 exact events recovered). Raw routes matched 5/8 with five hidden failures. Governance referred 8/8, blocking 3/3 unsupported and losing 5/5 eligible claims. Claude improved from 5/8 to 8/8. Avoid extrapolation.

The [post hoc probes](../results/radiology/phase4f/stress.json) supplied event labels directly. Seven valid controls passed. Three of seven challenges incorrectly passed with disputed advice, disputed ownership or simultaneous owners. Next test conflict propagation through required dependencies and scope disputes to the relevant owner and time. Obtain independent policy labels and test new families before opening the reserve. Literature synthesis remains pending. No novelty or clinical benefit claim.

### Costs and offline reproduction

Claude-sonnet-5-5 at low effort, between_tools, 512 output cap, 72/72 valid, zero retries, 122754 input and 15232 output tokens, zero cache or thinking tokens, median client 3.01 seconds. At $2/$10 per million the phase cost $0.397828. Prior $0.599824 gives $4.002348 estimated remaining from $5. Recheck account before future spending.

From the activated checkout use a fresh output name each time.

```sh
out=$(mktemp -d ./replay.XXXXXX)
python -m research.phase4f_score --audit results/radiology/phase4f/audit.json --out "$out/analysis"
python -m research.phase4f_secondary --out "$out/secondary.json"
python -m research.phase4f_stress --out "$out/stress.json"
diff -qr "$out/analysis" results/radiology/phase4f/analysis
cmp "$out/secondary.json" results/radiology/phase4f/secondary.json
cmp "$out/stress.json" results/radiology/phase4f/stress.json
```
