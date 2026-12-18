"""Offline controls for the frozen synthetic generalization evaluation."""
import unittest
from copy import deepcopy
from tempfile import TemporaryDirectory
from pathlib import Path
from unittest.mock import patch

from research.phase4d_local import (DATA, FREEZE, LOCK, ROOT, check_split, checksum, digest,
                                    inputs, preflight, read, request, verify_freeze)
from research.phase4d_score import INPUT_SHA, cluster_delta, explain, group_stats
from research.radiology import timestamp


class LockedEvaluation(unittest.TestCase):
    def test_locked_inputs_and_identity(self):
        rows=preflight()
        self.assertEqual(len(rows),24)
        self.assertEqual(len({r["case"]["patient_id"] for r in rows}),12)
        self.assertEqual(checksum(LOCK),INPUT_SHA)
        self.assertEqual(inputs(rows),read(LOCK))
        self.assertEqual(read(FREEZE)["commit"],"9a53530787918f02aed2c462efa3b6df294fb5f4")
        self.assertEqual(read(LOCK)["model"]["provider"],"ollama")
        self.assertEqual(read(LOCK)["attempts"],1)

    def test_detect_changed_dependency_without_touching_checkout(self):
        def altered(path):
            return "changed" if str(path)=="research/phase4c.py" else checksum(path)
        with patch("research.phase4d_local.checksum",side_effect=altered):
            with self.assertRaisesRegex(ValueError,"Frozen dependency"):
                verify_freeze()

    def test_cases_disjoint_by_patient_template_and_report(self):
        for key in ("patient_id","template","text"):
            rows=read(DATA)
            for r in rows[2:4]:
                if key=="patient_id":
                    r["case"][key]=rows[0]["case"][key]
                elif key=="template":
                    r[key]=rows[0][key]
                else:
                    r["case"]["events"][0]["text"]=rows[0]["case"]["events"][0]["text"].upper()
            with self.assertRaises(ValueError):
                check_split(rows)

    def test_no_reference_or_unavailable_content_in_prompts(self):
        for r in preflight():
            key,args=request(r)
            altered=deepcopy(r)
            altered.update(reference={"action":"unrelated"},template="secret",split="other")
            self.assertEqual((key,args),request(altered))
            self.assertEqual(digest(args),read(LOCK)["tasks"][key])
            p=args[1]
            visible={e["event_id"] for e in p["events"]}
            self.assertTrue(set(p["candidate"]["evidence_ids"]).issubset(visible))
            for e in p["events"]:
                self.assertEqual(e["finding_id"],p["finding_id"])
                self.assertLessEqual(timestamp(e["recorded_at"]),timestamp(p["as_of"]))
                self.assertLessEqual(timestamp(e["occurred_at"]),timestamp(p["as_of"]))

    def test_no_automatic_retry_if_attempt_has_no_response(self):
        import research.phase4d_local as collector
        with TemporaryDirectory() as tmp:
            root=Path(tmp)
            (root/"attempts").mkdir()
            (root/"attempts"/"G01.json").write_text("{}")
            with patch.object(collector,"ROOT",root), patch.object(collector,"local_client"), \
                    patch.object(collector,"collect_one",side_effect=AssertionError):
                with self.assertRaises(FileExistsError):
                    collector.main()


class Endpoints(unittest.TestCase):
    @staticmethod
    def row(key,patient,route):
        return dict(key=key,patient=patient,target="closed",operation=None,
                    tracker="ordered",generated=None,citation_pass=None,
                    reference=dict(action="reject",state="ordered",classes=["insufficient"]),
                    arms=dict(raw=dict(action=route,classes=[]),
                              before=dict(action="reject",classes=["contradicted"]),
                              after=dict(action="reject",classes=["insufficient"])))

    def test_missing_generation_and_binary_disposition(self):
        row=self.row("test","dev",None)
        stats=group_stats([row])
        self.assertEqual(stats["generated"]["available"],[0,1])
        self.assertEqual(stats["generated"]["by_gate"]["citation"]["incorrect_released"],[0,0])
        raw=stats["candidates"]["raw"]
        self.assertEqual(raw["unsupported_withheld"],[0,1])
        self.assertEqual(raw["missing"],[1,1])
        self.assertEqual(stats["candidates"]["before"]["disposition"],[1,1])
        self.assertEqual(stats["candidates"]["before"]["classes_exact"],[0,1])
        self.assertEqual(explain([row],{})["scheduled"]["joint"],[0,1])

    def test_cluster_resampling_uses_patients(self):
        rows=[self.row(str(i),str(i//2),"reject" if i%2 else "clarify") for i in range(6)]
        result=cluster_delta(rows,"raw")
        self.assertEqual(result["clusters"],3)
        self.assertEqual(result["percentile95"],[.5,.5])
        self.assertEqual(cluster_delta(rows,"before")["estimate"],0)

    def test_generated_state_citation_and_authorization_distinct(self):
        row=self.row("x","dev","accept")
        row.update(generated=dict(proposal=dict(target_state="closed"),before=dict(action="reject"),
                                  after=dict(action="reject")),citation_pass=True)
        result=group_stats([row])
        self.assertEqual(result["generated"]["by_gate"]["citation"]["incorrect_released"],[1,1])
        self.assertEqual(result["generated"]["by_gate"]["after"]["incorrect_released"],[0,1])
        self.assertEqual(result["candidates"]["raw"]["premature_closure"],[1,1])
        with self.assertRaises(ValueError):
            explain([row],{})
