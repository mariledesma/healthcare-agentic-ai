"""Non-authorizing candidate inventory. Never opens reserve or invokes inference."""
from hashlib import sha256
from pathlib import Path
import json
from research.short_v2 import build, BASE

FILES=["research/"+name+".py" for name in (
    "short_v2","short_agent","short_parity","phase4f_design","phase4f_proof","phase4g",
    "index_trial","short_statistics","review_kit","short_agreement","short_review","radiology")]
FILES+=["evaluation/short_v2/design.json","evaluation/short_v2/README.md",
        "docs/short_gate.md","research/reader.html","llm/sonnet_budget.py","llm/pilot_transport.py"]


def inspect():
    rows=json.loads((BASE/"design.json").read_text())
    if rows!=build():
        raise ValueError("Draft drift")
    primary=[r for r in rows if not r["permutation"]]
    return dict(status="draft",primary=len(primary),families=len({r["family"] for r in primary}),
                patients=len({r["task"]["patient"] for r in primary}),
                blockers=["adjudication","index metadata","provider lock","budget","author signoff"],
                files={p:sha256(Path(p).read_bytes()).hexdigest() for p in FILES})


if __name__=="__main__":
    print(json.dumps(inspect(),indent=2))
