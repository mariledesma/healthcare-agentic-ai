"""Exploratory matched replication. Patient positions 1, 6, 11, 16 (stride 5, one-based)."""
from research.phase4f_collect import locked, ROOT, read, PROTOCOL, digest, collect_one, load_record
from research.pilot_d import local_client, write_new
from research.score_d import validate_record


def sample():
    return [(key,args) for key,args in locked() if key.endswith("B3") and (int(key[1:3])-1)//2%5==0]


if __name__=="__main__":
    client=local_client(read(PROTOCOL))
    client.timeout=300
    for key,args in sample():
        path=ROOT/"local"/(key+".json")
        if not path.exists():
            write_new(ROOT/"local_attempts"/path.name,dict(key=key,task=digest(args)))
            collect_one(client,key,args,path.parent)
        validate_record(load_record(path,key,args),args,"local")
