"""Two synthetic development tasks only. No prospective data path."""
from copy import deepcopy
from pathlib import Path
import json
import time
import os
import subprocess
from research.short_agent import ANSWER, obj, string, write_new, MODEL, request, _http, submit, summary, SCALE, RESERVE
from research.short_parity import RULE, compare
from research.phase4f_cases import note

ROOT=Path("results/radiology/index_trial")
BOOK=ROOT/"sonnet_spend.jsonl"


def cases():
    def entry(key,day,body,section,**kw):
        return dict(note(key,day,body,patient="DEV-RIS",**kw),section=section)
    docs=[entry("r",0,"A: Incidental right renal lesion.","interpretation",actor="rad"),
          entry("a",1,"A: Interval imaging advised.","interpretation",actor="rad"),
          entry("t",2,"A: Scan booked.","scheduling"),
          entry("x",5,"A: Images acquired. Final local log.","imaging_log"),
          entry("n",6,"A: Examination never performed.","reconciliation"),
          entry("y",7,"A: Images acquired.","imaging_log",exam="Y")]
    for key in ("clear","dispute"):
        rows=deepcopy(docs)
        if key=="clear":
            rows[4]["body"]="A: Duplicate billing entry canceled."
        yield key,dict(patient="DEV-RIS",target="PERFORMED",finding="A",cycle=1,exam="X",
                       cutoff=note("c",9,"")["occurred"],sources=rows,
                       roster={"svc":"service","rad":"radiologist"})


def episode(task,ask):
    docs=task["sources"]
    directory=[{k:s[k] for k in ("id","section","exam","recorded")} for s in docs]
    index={k:v for k,v in task.items() if k!="sources"}
    remaining=list(dict.fromkeys(s["section"] for s in docs))
    seen=[]
    trace=[]
    for i in range(4):
        options=remaining+(["finish"] if seen else [])
        plan=ask(f"read{i}",RULE+" Choose a section to investigate gaps or conflicts. Finish once sufficient. "
                 "Explain the gap briefly. Four reads maximum.",
                 dict(objective=index,directory=directory,observations=deepcopy(seen),choices=options),
                 obj(dict(tool=string(options),gap=string())))
        if plan["tool"]=="finish":
            trace.append(dict(plan=plan,records=[]))
            break
        remaining.remove(plan["tool"])
        records=[s for s in docs if s["section"]==plan["tool"]]
        seen.extend(records)
        trace.append(dict(plan=plan,records=records))
    proposal=ask("agent",RULE,dict(index,sources=seen),ANSWER)
    direct=ask("direct",RULE,task,ANSWER)
    matched=ask("matched",RULE,dict(index,sources=seen+[s for s in docs if s not in seen]),ANSWER)
    return dict(trace=trace,proposal=proposal,direct=direct,matched=matched,
                comparison=compare(task,proposal,ask),retrieved=len(seen),available=len(docs))


def run(provider):
    folder=ROOT/provider
    folder.mkdir(parents=True,exist_ok=provider=="sonnet")
    for key,case in cases():
        def ask(step,prompt,data,schema):
            path=folder/(key+"-"+step)
            start=time.monotonic()
            if provider=="local":
                body=dict(model=MODEL,system=prompt,prompt=json.dumps(data,sort_keys=True),format=schema,
                          options=dict(seed=42,temperature=0,num_ctx=8192,num_predict=512),stream=False)
                write_new(path.with_suffix(".input.json"),body)
                reply=request("generate",body)
                text=reply["response"]
                done=reply.get("done_reason")=="stop"
            else:
                body=dict(model="claude-sonnet-5-5",system=prompt,max_tokens=512,
                          messages=[dict(role="user",content=json.dumps(data,sort_keys=True))],
                          thinking=dict(type="between_tools"),
                          output_config=dict(effort="low",format=dict(type="json_schema",schema=schema)))
                saved=path.with_suffix(".input.json")
                if saved.exists():
                    if json.loads(saved.read_text()) != body:
                        raise ValueError("Input drift")
                else:
                    write_new(saved,body)
                for prior in folder.glob("*.input.json"):
                    raw=prior.with_name(prior.name.replace(".input.",".reply."))
                    if raw.exists() and json.loads(prior.read_text())==body:
                        if prior!=saved and not path.with_suffix(".reuse.json").exists():
                            write_new(path.with_suffix(".reuse.json"),dict(source=prior.name))
                        return json.loads(json.loads(raw.read_text())["raw"]["content"][-1]["text"])
                count=_http("anthropic",{k:v for k,v in body.items() if k!="max_tokens"},count=True)
                if BOOK.exists() and summary(BOOK)["attempts"]>=16:
                    raise ValueError("Attempt limit")
                reply=submit(body,path.name,count["input_tokens"],_http,BOOK)
                text=reply["content"][-1]["text"]
                done=reply["stop_reason"]=="end_turn"
            write_new(path.with_suffix(".reply.json"),dict(raw=reply,seconds=time.monotonic()-start))
            result=json.loads(text)
            if not done or set(result)!=set(schema["properties"]):
                raise ValueError("Invalid response")
            for k,s in schema["properties"].items():
                if ("enum" in s and result[k] not in s["enum"] or
                    s["type"]=="string" and not isinstance(result[k],str) or
                    s["type"]=="array" and (not isinstance(result[k],list) or
                                           not all(isinstance(x,str) for x in result[k]))):
                    raise ValueError("Invalid field")
            return result
        report=episode(case,ask)
        if not (folder/(key+".json")).exists():
            write_new(folder/(key+".json"),report)
        print(key,report["comparison"],flush=True)


if __name__=="__main__":
    import sys
    if sys.argv[1:]==["local"]:
        run("local")
    elif sys.argv[1:]==["sonnet"]:
        books=[summary(p) for p in ROOT.parent.glob("*/sonnet_spend.jsonl") if p!=BOOK]
        if ((BOOK.exists() and (summary(BOOK)["pending"] or summary(BOOK)["attempts"]>=16)) or any(b["pending"] for b in books)
                or abs(sum(b["accounted_usd"] for b in books)-1.088052)>1e-7
                or len(list(cases()))*8*RESERVE/SCALE>.31):
            raise SystemExit("Budget or ledger drift")
        os.environ["SSL_CERT_FILE"]="/etc/ssl/cert.pem"
        key=subprocess.run(["/usr/bin/security","find-generic-password","-a",os.environ["USER"],
                            "-s","radiology-pilot-c","-w"],capture_output=True,timeout=180,check=True)
        os.environ["ANTHROPIC_API_KEY"]=key.stdout.strip().decode()
        run("sonnet")
