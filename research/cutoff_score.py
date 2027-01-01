"""Development calibration only."""
import json
from research.cutoff_dev import ROOT, stimuli, jobs, read, parse, ANSWER, votes, checks
from llm.sonnet_budget import charge,SCALE


def score():
    cases={k:(h,p,s) for k,h,p,s in stimuli()}
    tasks=list(jobs())
    if tasks!=read(ROOT/"reservation.json")["requests"]:
        raise ValueError("Development drift")
    results=read(ROOT/"results.json")
    messages={r["custom_id"]:r["result"]["message"] for r in results}
    if len(messages)!=len(results) or set(messages)!={j["custom_id"] for j in tasks}:
        raise ValueError("Lost call")
    rows=[]
    for job in tasks:
        key=job["custom_id"]
        h,p,s=cases[key[:7]]
        for model in ("sonnet","local"):
            if model=="local":
                if "high" in key:
                    continue
                record=read(ROOT/(key+".json"))
                raw=record["raw"]
                inputs=record["body"]
                params=job["params"]
                if (inputs["prompt"]!=params["messages"][0]["content"] or inputs["system"]!=params["system"]
                    or inputs["format"]!=ANSWER or inputs["options"]["num_predict"]!=params["max_tokens"]):
                    raise ValueError("Local configuration")
                info=dict(seconds=record["seconds"],input=raw["prompt_eval_count"],output=raw["eval_count"])
                message=dict(stop_reason="end_turn" if raw["done_reason"]=="stop" else "length",
                             content=[dict(text=raw["response"])])
            else:
                message=messages[key]
                u=message["usage"]
                info=dict(input=u["input_tokens"],output=u["output_tokens"],usd=charge(u)/(2*SCALE),
                          thinking=u.get("output_tokens_details",{}).get("thinking_tokens",0),
                          cache=u["cache_read_input_tokens"]+u["cache_creation_input_tokens"])
            try:
                answer=parse(message,ANSWER)
                info.update(action=answer["action"],label=answer["label"],**votes(h,p,s,answer))
            except ValueError as err:
                info.update(error=str(err))
            rows.append(dict(key=key,model=model,**info))
    return dict(calls=rows,deterministic={k:checks(*v) for k,v in cases.items()})


if __name__=="__main__":
    print(json.dumps(score(),indent=2,sort_keys=True))
