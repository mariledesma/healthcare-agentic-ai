"""Compare two completed independent development packets without changing study labels."""
import argparse
from collections import Counter
from pathlib import Path
from research.phase4_evaluation import review_packet
from research.pilot_design import read, ROUTES
from research.longitudinal import STATES
from research.provenance import digest
from research.verification_study import write_new

FIELDS = {"expected_state","route","required_citations","rationale","ambiguity"}


def validate(packet, template):
    if set(packet)!=set(template):
        raise ValueError("Missing or extra review items")
    for key, item in packet.items():
        if set(item)!=set(template[key]) or any(item[k]!=v for k,v in template[key].items() if k not in FIELDS):
            raise ValueError("Review evidence changed")
        if (item["expected_state"] not in STATES | {"undetermined"} or item["route"] not in ROUTES
                or type(item["ambiguity"]) is not bool or not isinstance(item["rationale"],str)
                or not item["rationale"].strip()):
            raise ValueError("Incomplete review")
        ids=item["required_citations"]
        if (not isinstance(ids,list) or len(ids)!=len(set(ids))
                or not set(ids).issubset({e["event_id"] for e in item["events"]})):
            raise ValueError("Invalid citation selection")


def compare(first,second):
    template,_=review_packet()
    for packet in (first,second):
        validate(packet,template)
    fields=("expected_state","route","required_citations","ambiguity")
    counts=Counter()
    disputes=[]
    for key in template:
        a,b=first[key],second[key]
        different=[]
        for field in fields:
            pair=[r[field] for r in (a,b)]
            if field=="required_citations":
                pair=list(map(set,pair))
            if pair[0]==pair[1]:
                counts[field]+=1
            else:
                different.append(field)
        if different or a["ambiguity"] or b["ambiguity"]:
            disputes.append(dict(item=key,fields=different,judgments=[{k:r[k] for k in sorted(FIELDS)}
                                                                 for r in (a,b)]))
    return dict(scope="Pre-adjudication agreement. Reviewer independence requires separate collection.",
                packet_hashes=[digest(first),digest(second)],n=len(template),
                agreement={k:[counts[k],len(template)] for k in fields},needs_adjudication=disputes)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("first",type=Path)
    parser.add_argument("second",type=Path)
    parser.add_argument("--out",type=Path,required=True)
    args=parser.parse_args()
    if args.first.samefile(args.second):
        parser.error("Two separate review files required")
    write_new(args.out,compare(read(args.first),read(args.second)))
