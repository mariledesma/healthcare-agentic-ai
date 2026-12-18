from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
import json
from research.phase4e_collect import (allowance, budget, Stop, plan, checked, collect, RESERVE,
                                       load, read, ROOT)
from research.phase4d_score import evaluate, ROOT as LOCAL


class ResearchControls(TestCase):
    def test_immutable_replay(self):
        with patch("urllib.request.OpenerDirector.open",side_effect=AssertionError), \
             patch("llm.llm_client.LLMClient.generate_json",side_effect=AssertionError), \
             patch("llm.research_providers.CommercialProvider.generate_json",side_effect=AssertionError):
            result,packet,key=evaluate(read(LOCAL/"explanation_audit.json"))
        for name,obj in zip(("metrics","review","coordinator_only"),(result,packet,key)):
            self.assertEqual(obj,read(LOCAL/"analysis"/(name+".json")))
        self.assertNotIn("patient_id",json.dumps(packet))
        self.assertEqual(len(packet)+len(result["failures"]),24)

    def test_equivalent_arms(self):
        rows,tasks=plan()
        self.assertEqual(len(tasks),64)
        for i,row in enumerate(rows):
            arms={key[-2:]:args for key,args in tasks[i*2:i*2+2]}
            prompt,data,name,schema=arms["B3"]
            direct={k:v for k,v in data.items() if k not in ("exam_ids","report_index")}
            self.assertEqual(arms["B2"],(prompt,direct,name,schema))
            self.assertNotIn("reference",data)
            self.assertEqual(row["case"]["data_origin"],"independent_synthetic")

    def test_cap_and_resumption(self):
        budget(0,64)
        with self.assertRaises(Stop):
            budget(allowance()-RESERVE+1,1)
        def mock(provider,body,count=False):
            if count:
                return {"input_tokens":300}
            answer=dict(state="identified",citations=["r"],action="accept",explanation="Fixture only.")
            for field in ("first","second"):
                answer[field]=dict(evidence="supported",citations=["r"])
            return dict(model=body["model"],content=[dict(type="text",text=json.dumps(answer))],
                        usage=dict(input_tokens=300,output_tokens=80),stop_reason="end_turn")
        with TemporaryDirectory() as temp:
            root=Path(temp)
            collect(root,mock,1)
            collect(root,mock,2)
            self.assertEqual(checked(root,plan()[1]),(2,28000))
            book=root/"sonnet_spend.jsonl"
            book.write_text("".join(book.read_text().splitlines(True)[:-1]))
            with self.assertRaises(ValueError):
                collect(root,mock,3)
