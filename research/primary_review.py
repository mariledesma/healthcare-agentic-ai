"""Private packet preparation only. Never freeze, contact reviewers or call a model."""
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED
import json
import os
from research.primary_audit import inventory
from research.review_kit import create, read
from research.provenance import digest

ROOT = Path("private_review/primary_v1")
PUBLIC = Path("evaluation/primary_v1")


def prepare(root=ROOT):
    states, info = inventory()
    if info["eligible_hash"] != read(PUBLIC/"audit.json")["eligible_hash"]:
        raise ValueError("Audit drift")
    root.mkdir(mode=0o700, parents=True, exist_ok=False)
    folder = root/"source"
    create(folder,"source",states)
    for i in (1,2):
        reader = f"reader{i}"
        html = folder/(reader+".html")
        text = html.read_text().replace("Export progress","Export progress or final ratings")
        text = text.replace("let l=document.createElement('a');", """
const pending=data.filter(r=>Object.entries(r.ratings).some(([k,v])=>
  k!=='evidence' && (!v || !String(v).trim())));
if(pending.length && !confirm(pending.length+' incomplete. Save partial progress?'))return;
let l=document.createElement('a');""")
        text = text.replace("Imaging evidence review</h2>",
                    "Imaging evidence review · source round</h2><p>For authorized use only. "
                    "No real clinical examples or identifying details. Read the guide first.</p>")
        html.write_text(text)
        with ZipFile(root/(reader+"-source.zip"),"x",ZIP_DEFLATED) as z:
            z.write(html,"Review.html")
            z.write(PUBLIC/"reader.md","Guide.txt")
    verify(root)
    (root/"manifest.json").write_text(json.dumps({str(p.relative_to(root)):digest(p.read_bytes().hex())
        for p in root.rglob("*") if p.is_file()},indent=2))


def verify(root=ROOT):
    canonical = {r["key"]:r["task"] for r in inventory()[0]}
    ids = set()
    for i in (1,2):
        name = "reader"+str(i)
        folder = root/"source"
        linkage = read(folder/f"private{i}.json")
        rows = read(folder/(name+".json"))
        if len(rows)!=len(canonical) or set(linkage.values())!=set(canonical):
            raise ValueError("Roster drift")
        with ZipFile(root/(name+"-source.zip")) as z:
            if set(z.namelist())!={"Review.html","Guide.txt"} or z.testzip():
                raise ValueError("Distribution contents")
            html=z.read("Review.html").decode()
            if json.loads(html.split("const data=")[1].split(", options=")[0])!=rows:
                raise ValueError("Embedded roster drift")
            if any(x in html for x in ("SV2-","ACQ-","https://","http://","private1","private2")):
                raise ValueError("Unexpected identifier or dependency")
        if {r["id"] for r in rows}!=set(linkage):
            raise ValueError("Linkage drift")
        for row in rows:
            rid=row["id"]
            if rid in ids or set(row)!={"id","case","ratings"} or any(row["ratings"].values()):
                raise ValueError("Not blank or blinded")
            ids.add(rid)
            task=canonical[linkage[rid]]
            if row["case"]!=dict(task,patient=rid,sources=[dict(s,patient=rid) for s in task["sources"]]):
                raise ValueError("Evidence changed")


if __name__=="__main__":
    os.umask(0o077)
    prepare()
