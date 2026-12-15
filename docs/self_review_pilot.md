# Self-review pilot

The first pilot tests the measurement workflow with the project author. It supports the project's alignment with NIST AI RMF guidance on evaluation and human oversight. It is not an independent validation study. No reviewer answers, times or feedback have been fabricated.

## Complete the prepared pilot

Open `results/human_review/self_pilot_01/START_PILOT.html` in a desktop browser. It is a standalone local HTML file with no network dependencies. Use a pseudonym such as `self-pilot-01`, read the instructions, and select Begin pilot. Reveal the case when ready; the timer starts at reveal.

For each recommendation, classify evidence support, choose keep/reject/further review, and explain the judgment. Review the whole recommendation, including its rationale. Pause for interruptions. The instrument hides the case when paused or when the window loses focus; resume explicitly. Complete the three ratings and three free-text prompts, then download `self-review-session.json`.

Keep the page open until export succeeds. There is no autosave or reload recovery. Partial exports contain only submitted cases and do not resume a session. Review answers are never sent to a server. Keep `private_key.json` separate and do not read it before completing the pilot. The instrument contains no ground-truth labels or verification decisions, but source text and recommendation identifiers may reveal provenance. Previously discussed examples may already be familiar.

Return the downloaded JSON for analysis, or run from the project root:

```bash
python3 -m research.human_review analyze \
  --packet results/human_review/self_pilot_01/packet.json \
  --key results/human_review/self_pilot_01/private_key.json \
  --session /ABSOLUTE/PATH/TO/self-review-session.json \
  --output results/human_review/self_pilot_01/analysis.json
```

Outputs use exclusive creation. Do not overwrite an earlier session or analysis; give repeats distinct filenames and identify practice exposure. No clinical approval or production review record is created by this instrument.

## What is measured

- **Provisional reference agreement:** exact support classifications compared with existing development labels. Uncertain answers stay in the denominator. Supported-recognition and unsupported-detection rates are separate; absent classes have null rates. This becomes an accuracy interpretation only with appropriate independently adjudicated references; this self-pilot does not supply them.
- **Disposition:** unsupported recommendations kept, supported recommendations rejected, and further-review requests. These are distinct from classification accuracy; recognizing an error and deciding to keep it are separate observations.
- **Review time:** active seconds and total elapsed seconds per case. Active time excludes explicit pause and window-hidden/unfocused periods; it includes reading, deliberation and writing explanations. Feedback time is excluded. Browser focus cannot detect all idle time; interruptions are also self-reported. Time and identity are not authenticated.
- **Feedback:** evidence clarity, mental effort and confidence on individually anchored five-point scales; difficulties/missing information, trust cues, and suggested improvements. These custom questions are exploratory, not a validated questionnaire or a composite usability score.

The scorer retains explanations and verbatim feedback for later qualitative coding. It does not invent themes or replace feedback with generated responses. For this first pilot, summarize observations with examples and proposed instrument changes; do not claim thematic saturation or population findings.

## Assignment and interpretation

The preparer selects one saved run per case with a recorded random seed and shuffles case order. All sessions show source evidence and raw recommendations; there is no condition comparison. The existing example dataset contains one case, so the prepared pilot is a one-case workflow check. It may contain only one support class. Do not enlarge the apparent sample by showing all five mutated versions of that same case to one reviewer.

For a larger study, create a dataset of distinct underlying cases, independently adjudicate labels, deliberately balance supported and unsupported examples, and prespecify assignment and sampling. The preparer's random run selection does not guarantee class balance. A future counterbalanced comparison must explicitly assign conditions across participants; this pilot does not implement that study design. Keep self-review, test fixtures and independent sessions separate.

```bash
python3 -m research.human_review prepare \
  --data data/verification/development_example.json \
  --output-dir results/human_review/another_pilot --seed 42
python3 -m unittest tests.test_human_review tests.test_rmf_assessment tests.test_verification_study
```

## Status

Implemented: local instrument, timing, feedback capture, separate reference key, scoring and validation tests. Pending: the user's completed pilot, analysis of actual responses, revisions informed by feedback, and any subsequent independent study. Browser interaction remains to be checked by the user because the available browser tool blocks local-file URLs; Python tests do not establish browser usability.
