"""Offline provenance audit of v2 against named, synthetic Git archives only."""
from collections import Counter, defaultdict
import json
from pathlib import Path
import subprocess

from research.provenance import digest
from research.short_parity import eligible
from research.short_v2 import BASE, build

ARCHIVES = "phase4 phase4c phase4d phase4e phase4f short typed natural missed index_trial recovery pilot_c pilot_d".split()
START = "5b441276d7f299dd00f86ec43bc24cc93246582a"


def signature(sources):
    # Preserve text, times, actors and links, ignore order and arbitrary identifiers.
    bodies = {s["id"]:s["body"] for s in sources}
    def normal(s):
        return {k:bodies.get(v,v) if k in ("link","replaces") else v
                for k,v in s.items() if k not in ("id","patient","section")}
    return digest(sorted(digest(normal(s)) for s in sources))


def inventory():
    rows = json.loads((BASE/"design.json").read_text())
    if rows != build():
        raise ValueError("Design drift")
    originals = {}
    states = {}
    mapping = {}
    edges = defaultdict(set)
    for row in rows:
        task = row["task"]
        if row["permutation"]:
            continue
        view = eligible(task)
        key = signature(view["sources"])
        originals[row["key"]] = signature(task["sources"])
        mapping[row["key"]] = key
        # Keep one original per identical cutoff view. Replace cohort ID before inference.
        unit = "ACQ-"+key[:12]
        clean = dict(view,patient=unit,sources=[dict(s,patient=unit) for s in view["sources"]])
        if key in states and states[key]["task"] != clean:
            raise ValueError("Nonidentical task collision")
        states[key] = dict(key=key,task=clean)
        edges[task["patient"]].add(key)
    clusters = []
    for group in edges.values():
        joined = set(group)
        for component in clusters[:]:
            if component & group:
                joined.update(component)
                clusters.remove(component)
        clusters.append(joined)
    return list(states.values()),dict(
        patients=len(edges), primary_rows=len(mapping), distinct_raw=len(set(originals.values())),
        distinct_eligible=len(states), multiplicities=Counter(Counter(mapping.values()).values()),
        components=sorted(map(len,clusters)), links=mapping,
        cluster={k:digest(sorted(c))[:12] for c in clusters for k in sorted(c)},
        design_hash=digest(rows), eligible_hash=digest(list(states.values())))


def documents(value):
    if isinstance(value, str) and value.lstrip().startswith(("{","[")):
        try:
            yield from documents(json.loads(value))
        except ValueError:
            pass
    elif isinstance(value, list):
        for v in value:
            yield from documents(v)
    elif isinstance(value, dict):
        for k,v in value.items():
            if k in ("sources","records") and isinstance(v,list) and v and all(
                    isinstance(s,dict) and {"id","body","occurred","recorded"} <= s.keys() for s in v):
                yield v
            yield from documents(v)


def audit():
    states, info = inventory()
    targets = {signature(r["task"]["sources"]) for r in build()} | set(info["links"].values())
    ids = {r["task"]["patient"] for r in build()}
    keys = set(info["links"])
    paths = ["results/radiology/"+a for a in ARCHIVES]
    files = subprocess.check_output(["git","ls-tree","-r","--name-only",START,"--",*paths],text=True).splitlines()
    seen, matches, identifiers, skipped = set(),set(),[],[]
    strings = set()
    count = 0
    for path in files:
        if not path.endswith((".json",".jsonl")) or any(w in path.lower() for w in ("reserve","sealed","heldout")):
            continue
        # Read only pinned versions, never untracked files.
        count += 1
        text = subprocess.check_output(["git","show",START+":"+path],text=True)
        if any(i in text for i in ids | keys):
            identifiers.append(path)
        try:
            values = [json.loads(line) for line in text.splitlines()] if path.endswith(".jsonl") else [json.loads(text)]
        except ValueError:
            skipped.append(path)
            continue
        for sources in documents(values):
            sig = signature(sources)
            seen.add(sig)
            strings.update(s["body"] for s in sources)
            if sig in targets:
                matches.add(path)
    bodies = {s["body"] for r in states for s in r["task"]["sources"]}
    return dict(info, base=START, archives=ARCHIVES, files=count, unparsed=skipped,
                archive_signatures=len(seen), identifier_matches=identifiers, chart_matches=sorted(matches),
                reused_body_text=sorted(bodies & strings), distinct_body_text=len(bodies))


if __name__=="__main__":
    print(json.dumps(audit(),indent=2))
