"""Fixed synthetic omission study. Only the archive builder sees labels."""
from pathlib import Path
import json, os, subprocess, sys, time
from research.short_agent import MODEL, request, write_new, submit, summary, RESERVE, SCALE, _http
from research.phase4f_cases import note
from research.gap_recovery import recover, gate, RULE, ANSWER
from research.short_parity import independent, eligible
from research.provenance import digest

ROOT=Path("results/radiology/missed")
BOOK=ROOT/"sonnet_spend.jsonl"
INITIAL=RULE+" Evaluate the current chart extract. Give one brief reason under 30 words."
SECOND=RULE+" Independently reconsider the original proposal using all supplied records. Give one brief reason under 30 words."


def pairs():
    for i,site in enumerate(("splenic lesion","pulmonary opacity","adrenal nodule","pancreatic cyst"),1):
        patient=f"OMISSION-{i}"
        def doc(key,day,text,actor="svc",**kw):
            return note(key,day,text,actor=actor,patient=patient,**kw)
        report=doc("r",0,"A: Incidental "+site+".","rad")
        advice=doc("a",2,"A: Repeat imaging advised.","rad")
        scan=doc("x",6,"A: Images acquired.")
        booking=doc("s",4,"A: Appointment booked.")
        if i==1:
            visible=[report,advice,booking]
            extras=[scan,dict(scan,body="B: Images acquired.")]
            routes=["accept","reject"]
        elif i==2:
            visible=[report,booking,scan]
            extras=[advice,doc("a",7,"A: Repeat imaging advised.","rad")]
            routes=["accept","reject"]
        elif i==3:
            visible=[report,advice,doc("e",6,"A: I confirm external acquisition.","p",external="outside-18")]
            extras=[doc("b",3,"A: I assume responsibility.",actor) for actor in ("p","q")]
            routes=["accept","human_review"]
        else:
            visible=[report,advice,scan]
            extras=[doc("n",8,"A: Prior slot canceled.",link="s"),
                    doc("n",8,"A: Examination never performed.")]
            routes=["accept","human_review"]
        task=dict(patient=patient,target="PERFORMED",finding="A",exam="X",cycle=1,
                  cutoff=doc("clock",10,"")["occurred"],sources=visible,
                  roster={"rad":"radiologist","svc":"service","p":"clinician","q":"clinician"})
        yield task,list(zip(extras,routes))


def second(task,p,ask,step):
    return ask(step,SECOND,dict(case=task,proposal=p),ANSWER)


def experiment(ask,save):
    for initial,variants in pairs():
        key=initial["patient"]
        try:
            p=ask(key+"-initial",INITIAL,initial,ANSWER)
        except ValueError as exc:
            save(key,dict(error=str(exc)))
            continue
        def attempt(fn):
            try:
                return fn()
            except ValueError as exc:
                return dict(error=str(exc))
        same=attempt(lambda:second(initial,p,ask,key+"-same"))
        for j,(extra,_) in enumerate(variants):
            name=key+"-"+str(j)
            task=eligible(dict(initial,sources=initial["sources"]+[extra]))
            full=attempt(lambda:second(task,p,ask,name+"-full"))
            revised=attempt(lambda:recover(task,p,lambda step,*args:ask(name+"-"+step,*args)))
            save(name,dict(initial=p,same=same,full=full,recovery=revised))


def run(provider):
    folder=ROOT/provider
    folder.mkdir(parents=True,exist_ok=False)
    def save(key,result):
        write_new(folder/(key+".json"),result)
        print(key,flush=True)
    def ask(step,prompt,data,schema):
        path=folder/(step)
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
            write_new(path.with_suffix(".input.json"),body)
            for previous in sorted(folder.glob("*.reply.json")):
                if json.loads(previous.with_name(previous.name.replace(".reply.",".input.")).read_text())==body:
                    prior=json.loads(previous.read_text())["raw"]
                    write_new(path.with_suffix(".reuse.json"),dict(source=previous.name))
                    if prior["stop_reason"]!="end_turn":
                        raise ValueError("truncated")
                    return json.loads(prior["content"][-1]["text"])
            if BOOK.exists() and summary(BOOK)["attempts"]>=32:
                raise RuntimeError("Attempt ceiling")
            count=_http("anthropic",{k:v for k,v in body.items() if k!="max_tokens"},count=True)
            reply=submit(body,path.name,count["input_tokens"],_http,BOOK)
            text=reply["content"][-1]["text"]
            done=reply["stop_reason"]=="end_turn"
        write_new(path.with_suffix(".reply.json"),dict(raw=reply,seconds=time.monotonic()-start))
        if not done:
            raise ValueError("truncated")
        result=json.loads(text)
        if set(result)!=set(schema["properties"]):
            raise ValueError("schema")
        for field,spec in schema["properties"].items():
            value=result[field]
            if ("enum" in spec and value not in spec["enum"] or
                spec["type"]=="string" and not isinstance(value,str) or
                spec["type"]=="array" and (not isinstance(value,list) or not all(isinstance(v,str) for v in value))):
                raise ValueError("schema")
        return result
    experiment(ask,save)

if __name__=="__main__":
    if sys.argv[1:]==["local"]:
        run("local")
    elif sys.argv[1:]==["sonnet"]:
        books=[summary(p) for p in ROOT.parent.glob("*/sonnet_spend.jsonl")]
        if (BOOK.exists() or any(b["pending"] for b in books) or
            abs(sum(b["accounted_usd"] for b in books)-1.257278)>1e-7 or 32*RESERVE/SCALE>.62):
            raise SystemExit("Ledger drift")
        os.environ["SSL_CERT_FILE"]="/etc/ssl/cert.pem"
        key=subprocess.run(["/usr/bin/security","find-generic-password","-a",os.environ["USER"],
                            "-s","radiology-pilot-c","-w"],capture_output=True,timeout=180,check=True)
        os.environ["ANTHROPIC_API_KEY"]=key.stdout.strip().decode()
        run("sonnet")
