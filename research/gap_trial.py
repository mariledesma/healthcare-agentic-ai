"""Development-only fixed archived proposals, one attempt per step."""
import json,os,subprocess,sys,time
from pathlib import Path
from research.short_agent import MODEL,request,write_new,submit,summary,RESERVE,SCALE,_http
from research.index_trial import cases
from research.phase4f_cases import examples
from research.gap_recovery import recover,gate,RULE,ANSWER
from research.short_parity import independent

ROOT=Path("results/radiology/recovery")
BOOK=ROOT/"sonnet_spend.jsonl"


def read(p):
    return json.loads(p.read_text())


def roster(provider):
    for row in examples():
        k=row["key"]
        if k in ("N01","N02","N09","N10","N15","N16"):
            r=read(ROOT.parent/"short"/provider/(k+".json"))
        elif provider=="sonnet" and k in ("N27","N28","N29","N30"):
            def answer(arm):
                return read(ROOT.parent/"phase4f/claude"/(k+"-"+arm+".json"))["output"]
            r=dict(proposal={a:b for a,b in answer("B3").items() if a!="events"},direct=answer("B2"))
        else:
            continue
        yield k,row["task"],r
    for k,t in cases():
        path=ROOT.parent/"index_trial"/("local_enum" if provider=="local" else provider)/(k+".json")
        if path.exists():
            r=read(path)
            raw=read(path.with_name(k+"-review.reply.json"))["raw"]
            r["review"]=json.loads(raw["response"] if provider=="local" else raw["content"][-1]["text"])
            yield k,t,r

def run(provider):
    folder=ROOT/provider
    folder.mkdir(exist_ok=False)
    for key,task,r in roster(provider):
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
                write_new(path.with_suffix(".input.json"),body)
                if BOOK.exists() and summary(BOOK)["attempts"]>=28:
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
        p=r["proposal"]
        review=r.get("review") or ask("review",RULE+" Independently reconsider the proposed verdict using the entire case.",
                                       dict(case=task,proposal=p),ANSWER)
        try:
            result=recover(task,p,ask)
        except ValueError as exc:
            result=dict(action=None,error=str(exc),fallback=gate(task,p))
        write_new(folder/(key+".json"),dict(proposal=p,review=review,result=result))
        print(key,result["action"],flush=True)


if __name__=="__main__":
    if sys.argv[1:]==["local"]:
        run("local")
    elif sys.argv[1:]==["sonnet"]:
        books=[summary(p) for p in ROOT.parent.glob("*/sonnet_spend.jsonl")]
        if (BOOK.exists() or any(b["pending"] for b in books) or
            abs(sum(b["accounted_usd"] for b in books)-1.146146)>1e-7 or 28*RESERVE/SCALE>.54):
            raise SystemExit("Ledger drift")
        os.environ["SSL_CERT_FILE"]="/etc/ssl/cert.pem"
        key=subprocess.run(["/usr/bin/security","find-generic-password","-a",os.environ["USER"],
                            "-s","radiology-pilot-c","-w"],capture_output=True,timeout=180,check=True)
        os.environ["ANTHROPIC_API_KEY"]=key.stdout.strip().decode()
        run("sonnet")
