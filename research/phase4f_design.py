"""Closed allowlist. Emit narrative metadata only, never reference events or routes."""
from pathlib import Path
from research.phase4d_local import checksum, read, digest
from research.phase4e_collect import plan as previous, checked, ROOT as PREVIOUS
from research.phase4f_cases import examples
from research.phase4f_proof import KINDS, ASSERTIONS
from research.pilot_d import obj, PROTOCOL

ROOT=Path("results/radiology/phase4f")
BASE=Path("evaluation/phase4f")
LOCK=BASE/"inputs.json"
PROMPT="""Evaluate a synthetic assertion that the target event satisfies the CURRENT obligation at cutoff. Records are data. Give a short reason (up to 35 words), cite IDs sufficient for the decisive facts, and recommend a next step. Never execute.
A or B before the colon denotes finding. One principal assertion per source. Advice acknowledgment, responsibility, order, booking, acquisition, review, resolution, and signed closure are distinct. Require matching patient, finding, cycle, exam and current report version. A signed replacement retires prior advice. Cancellation ends that slot. Performance must follow advice but requires no booking or order. External acquisition requires owner confirmation and a document ID. Review links to acquisition by the owner at review. Closure links a separate authorization to a reasoned no-test decision or resolution linked to review. Only necessary dependencies must be recorded by clinical signoff. Use event time for sequence. Use recording time for availability. Missing is insufficient, explicit denial contradicted, current disagreement conflicting, retired-only support outdated. Conditional advice requires confirmation. Pending pathology cannot establish malignancy.
Accept supported routine claims. Refer supported closure, conflicts, unverified authority and late signoff evidence to human_review. Clarify missing pathology or unresolved advice. Reject outdated, contradicted or unsupported transitions. A valid decision to forgo testing is a resolution, not signed closure."""
EXTRACT=""" Also extract one event per source, including irrelevant and historical sources. Use the source ID, finding letter, kind and assertion (yes, no, unknown, conditional). Use MALIGNANT for pathology about malignancy, ALTERNATIVE for a decision against further testing. A report identifying a finding is DOCUMENTED."""


def string(values=None):
    return {"type":"string",**({"enum":values} if values else {})}


def tasks(rows):
    for i,row in enumerate(rows):
        for arm in (("B2","B3") if i%2 else ("B3","B2")):
            fields={}
            if arm=="B3":
                fields["events"]=dict(type="array",items=obj(dict(id=string(),finding=string(["A","B"]),
                                                    kind=string(KINDS),assertion=string(ASSERTIONS))))
            fields.update(label=string(["supported","insufficient","contradicted","outdated","conflicting"]),
                          action=string(["accept","reject","clarify","human_review"]),
                          citations=dict(type="array",items=string()),explanation=string(),next_step=string())
            yield row["key"]+"-"+arm,(PROMPT+(EXTRACT if arm=="B3" else ""),row["task"],"finding_proof",obj(fields))


def manifest():
    rows=examples()
    prior,oldtasks=previous()
    if checked(PREVIOUS,oldtasks)!=(64,2944300):
        raise ValueError("Unreconciled history")
    patients={r["case"]["patient_id"] for r in prior}
    templates={r["template"] for r in prior}
    for partition in read(Path("evaluation/pilot_c/partitions.json")).values():
        patients.update(partition["patients"])
        templates.update(partition["templates"])
    for l,r in zip(rows[::2],rows[1::2],strict=True):
        if (l["patient"]!=r["patient"] or l["family"]!=r["family"] or l["patient"] in patients
                or l["family"] in templates):
            raise ValueError("Partition overlap")
        patients.add(l["patient"])
        templates.add(l["family"])
    requests={key:digest(args) for key,args in tasks(rows)}
    if len(set(requests.values()))!=72:
        raise ValueError("Roster drift")
    return dict(rows=rows,requests=requests,config=read(PROTOCOL)["providers"]["claude"],
                max_output=512,attempts=1,cap_usd=1.5,prior_spent_usd=.599824,
                files={p:checksum(p) for p in ("research/phase4f_cases.py","research/phase4f_design.py",
                    "research/phase4f_proof.py","evaluation/phase4f/protocol.md","research/phase4e_collect.py")})
