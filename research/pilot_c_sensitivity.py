"""Post hoc diagnostics only. No live policy edits, model calls or reference changes."""
from collections import Counter
from copy import deepcopy
from llm.sonnet_budget import ROOT
from research.pilot_design import DATA, read
from research.governance_c import project, decide
from research.provenance import digest
from research.verification_study import write_new


def diagnose(provider):
    metrics = read(ROOT/f"{provider}_metrics.json")
    counts,changed,records = Counter(),[],[]
    for row,result in zip(read(DATA)["scenarios"],metrics["rows"],strict=True):
        case,truth = row["case"],row["reference"]
        assert case["case_id"] == result["id"] and result["reference"]==truth
        generated = result["generated"]
        if not generated:
            counts["unavailable"] += 1
            continue
        p = generated["proposal"]
        assert digest(p)==generated["sha256"] and decide(case,p)==generated["full"]
        h,_ = project(case)
        # Test only the marginal sensitivity to a missing assignment citation.
        # Preserve the evidence cutoff, event identity and every other gate.
        additions = [key for key in h.chain if h.active[key]["kind"]=="assigned"
                     and key not in p["evidence_ids"]]
        q = deepcopy(p)
        q["evidence_ids"].extend(additions)
        before,after = generated["full"]["action"],decide(case,q)["action"]
        good = p["target_state"]==truth["state"]
        counts["correct" if good else "incorrect"]+=1
        if before!=after:
            changed.append(result["id"])
        if after=="accept":
            counts["correct_retained" if good else "incorrect_passed"]+=1
        records.append(dict(id=result["id"],proposal_sha256=digest(p),correct_state=good,
                            before=before,added_assignment_citations=additions,after=after))
    return dict(counts=dict(counts),changed=changed,records=records)


def report():
    return dict(scope="Exploratory only. Append existing verified assignment citations without changing state. "
                      "This intervention modifies the citation list and is separate from the locked replay.",
                local=diagnose("local"),claude=diagnose("claude"))


if __name__ == "__main__":
    write_new(ROOT/"citation_sensitivity.json",report())
