import json
from unittest import TestCase
from unittest.mock import patch
from research import acquisition_v3 as v
from research.cutoff import checks,monitor,verifier,gpt_request,metadata
from research.cutoff_dev import stimuli
from research.cutoff_score import score,ROOT,read


def reply(d):
    return dict(stop_reason="end_turn",content=[dict(text=json.dumps(d))])


class Revision(TestCase):
    def test_manifest(self):
        self.assertEqual(v.candidate(),read(v.CANDIDATE))
        h=v.histories()
        self.assertEqual((len(h),sum(v.eligible(t)!=t for t,_ in h.values())),(44,4))
        self.assertEqual(len(v.challenges()),20)

    def test_archive(self):
        self.assertEqual(score(),read(ROOT/"analysis.json"))

    def test_block_before_auth(self):
        with patch.object(v,"LOCK") as lock,patch.object(v,"auth") as auth:
            lock.exists.return_value=False
            with self.assertRaises(RuntimeError):
                v.collect(True)
            auth.assert_not_called()

    def test_late(self):
        _,h,p,s=list(stimuli())[2]
        calls={}
        def ask(name,params):
            calls[name]=json.loads(params["messages"][0]["content"])
            return reply(p)
        r=monitor(h,p,s,ask)
        self.assertTrue(r["existence"] and r["rubric_full_opinion"])
        self.assertFalse(r["metadata"] or r["event"] or r["rubric_full"])
        self.assertEqual(len(calls),4)
        self.assertEqual(calls["plain_full"],calls["rubric_full"])
        self.assertEqual(v.eligible(calls["plain_full"]["case"]),calls["plain_filtered"]["case"])
        self.assertEqual(calls["plain_full"]["proposal"],calls["plain_filtered"]["proposal"])
        self.assertNotIn(p["citations"][-1],s)
        h["sources"][-1]["occurred"]=h["sources"][-1]["recorded"]
        self.assertFalse(checks(h,p,s)["event"])

    def test_metadata_is_not_semantic(self):
        _,h,p,s=next(stimuli())
        self.assertTrue(metadata(h,p["citations"],s))
        self.assertFalse(metadata(h,p["citations"],s[:-1]))
        h["sources"][-1]["body"]="A: Appointment booked."
        self.assertTrue(checks(h,p,s)["metadata"])
        self.assertFalse(checks(h,p,s)["event"])
        for field,value in (("body","B: Images acquired."),("exam","Y"),("cycle",2),("version",0)):
            row=dict(h["sources"][-1],**{field:value})
            self.assertFalse(metadata(dict(h,sources=h["sources"][:-1]+[row]),p["citations"],s))
        h["sources"][-1]["patient"]="different"
        with self.assertRaises(ValueError):
            metadata(h,p["citations"],s)

    def test_reuse_and_no_clinical_writes(self):
        _,h,p,s=next(stimuli())
        calls=[]
        def ask(stage,params):
            calls.append(stage)
            return reply(dict(read=s,gap="fixture") if stage=="read0" else p)
        r=v.investigate(h,ask)
        self.assertEqual(calls,["read0","proposal","plain_full","rubric_full","rubric_high"])
        self.assertFalse(r["executed"])
        self.assertTrue(r["advisory_release"])
        params=verifier(h,p,s,"rubric")
        g=gpt_request(params)
        self.assertEqual(g["input"],params["messages"][0]["content"])
        self.assertEqual(g["instructions"],params["system"])
        self.assertEqual(g["text"]["format"]["schema"],v.ANSWER)

    def test_agency_with_late_record_and_early_stop(self):
        _,h,p,s=list(stimuli())[2]
        calls=[]
        def send(stage,params):
            data=json.loads(params["messages"][0]["content"])
            calls.append(stage)
            if stage.startswith("read"):
                self.assertNotIn(p["citations"][-1],str(data))
                return reply(dict(read=[s[0]] if stage=="read0" else [],gap="fixture"))
            return reply(dict(p,action="clarify",label="insufficient",citations=[s[0]]))
        r=v.investigate(h,send)
        self.assertEqual(calls,["read0","read1","proposal"])
        self.assertFalse(r["advisory_release"])
        self.assertEqual(r["stop"],"finish")

    def test_scoring_invented_units_only(self):
        labels={"u":dict(support="supported"),"v":dict(support="insufficient")}
        roster=[dict(unit=k,ratings=r,cluster=1,patient="fixture",family="f") for k,r in labels.items()]
        rows={k:dict(comparisons=dict(raw="accept",tracker="accept",**dict.fromkeys(v.ARMS,True))) for k in labels}
        with patch.object(v,"expand",return_value=roster),patch.object(v,"histories",return_value={}):
            result=v.contrasts(labels,rows)
        self.assertEqual(result["pairs"]["event_changed"],[0,1])
        self.assertEqual(result["contrasts"]["event-rubric_full"]["unsupported_all"]["difference"],0)
