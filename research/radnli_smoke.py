"""Disposable invented records only."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from research.clinical_local import run
from research.radnli_local import infer


def smoke(transport=None):
    with TemporaryDirectory() as folder:
        root = Path(folder).resolve()
        with (root/"radnli_dev_v1.jsonl").open("w") as f:
            for index,(text,label) in enumerate([
                ("A left lung nodule is present.","entailment"),
                ("No lung nodule is present.","contradiction"),
                ("The ribs appear intact.","neutral")]):
                f.write(json.dumps(dict(pair_id=str(index),sentence1=text,
                       sentence2="There is a left lung nodule.",gold_label=label))+"\n")
        run(root,"prepare","dev",None)
        if transport is None:
            infer(root,"dev")
        else:
            infer(root,"dev",transport)
        run(root,"score","dev",None)
        return json.loads((root/"dev.score.json").read_text())


if __name__=="__main__":
    print(smoke())
