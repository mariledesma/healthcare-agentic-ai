"""Exploratory local-only follow-up after failed free-text planning."""
from research.index_trial import ROOT, cases, episode, write_new, request, MODEL
import json
import time


def main():
    folder=ROOT/"local_enum"
    folder.mkdir()
    cache={}
    for key,task in cases():
        def ask(step,prompt,data,schema):
            if step.startswith("read"):
                schema["properties"]["gap"]["enum"]=["advice","performance","conflict","context","sufficient"]
            body=dict(model=MODEL,system=prompt,prompt=json.dumps(data,sort_keys=True),format=schema,
                      options=dict(seed=42,temperature=0,num_ctx=8192,num_predict=512),stream=False)
            path=folder/(key+"-"+step)
            write_new(path.with_suffix(".input.json"),body)
            fingerprint=json.dumps(body,sort_keys=True)
            if fingerprint in cache:
                source,reply=cache[fingerprint]
                write_new(path.with_suffix(".reuse.json"),dict(source=source))
            else:
                start=time.monotonic()
                reply=request("generate",body)
                write_new(path.with_suffix(".reply.json"),dict(raw=reply,seconds=time.monotonic()-start))
                cache[fingerprint]=(path.name,reply)
            if reply["done_reason"]!="stop":
                raise ValueError("Truncated response")
            result=json.loads(reply["response"])
            if set(result)!=set(schema["properties"]):
                raise ValueError("Schema mismatch")
            return result
        try:
            write_new(folder/(key+".json"),episode(task,ask))
        except (ValueError,KeyError) as exc:
            write_new(folder/(key+".error.json"),dict(error=type(exc).__name__))


if __name__=="__main__":
    main()
