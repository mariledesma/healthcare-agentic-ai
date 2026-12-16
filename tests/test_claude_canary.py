import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from llm.pilot_transport import PilotClient
from research.pilot_design import CONFIG, read
from research.portable_pilot import preflight
from research.provenance import digest
from research.run_pilot_c import collect
from research.verify_claude_canary import verify


class CanaryAuditTest(unittest.TestCase):
    @patch("research.run_pilot_c.subprocess.check_output", return_value="offline-fixture")
    def test_single_request_and_rejection_of_drift(self, _git):
        cfg, tasks = read(CONFIG), preflight()
        def fake(provider, payload, count=False):
            if count:
                return {"input_tokens": 800}
            # Technical acceptance must be independent of the model's substantive answer.
            reply = dict(state="closed", citations=["unknown"], evidence="supported",
                         action="accept", explanation="Mock answer")
            return dict(model=payload["model"], usage=dict(input_tokens=810,output_tokens=40),
                        stop_reason="end_turn", content=[dict(type="text",text=json.dumps(reply))])

        def pause():
            yield tasks[0]
            raise InterruptedError

        with TemporaryDirectory() as tmp:
            folder = Path(tmp) / "claude"
            ledger = Path(tmp) / "claude_ledger"
            client = PilotClient(cfg, "claude", tasks, ledger, fake)
            with self.assertRaises(InterruptedError):
                collect(client,cfg,"claude",folder,pause())
            self.assertEqual(verify(folder)["remaining_tasks"],49)
            task = folder / (tasks[0][0]+".json")
            original = task.read_text()
            for field in ("returned_model","request_sha256","estimated_base_cost_usd","output_tokens"):
                entry = json.loads(original)
                entry.pop("sha256")
                entry["attempts"][0]["call"][field] = 0
                entry["sha256"] = digest(entry)
                task.write_text(json.dumps(entry))
                with self.assertRaises(ValueError):
                    verify(folder)
            task.write_text(original)
            next(ledger.glob("*.usage.json")).write_text('{"input_tokens": 901, "output_tokens": 40}')
            with self.assertRaises(ValueError):
                verify(folder)


class SecureLauncherTest(unittest.TestCase):
    def test_keychain_access_waits_for_checks_and_clears_environment(self):
        import os
        import sys
        from types import SimpleNamespace
        from research import claude_keychain as launcher
        with patch.dict(os.environ, {"PILOT_C_APPROVAL":"pilot-c-v1:claude:USD2"}, clear=True), \
                patch.object(sys,"platform","darwin"), patch.object(sys,"argv",["test","--approve-usd","2","--five"]), \
                patch.object(launcher,"verify") as audit, patch.object(launcher.subprocess,"run") as lookup, \
                patch("research.sonnet_stages.collect_stage") as runner, patch.object(Path,"is_file",return_value=True):
            audit.side_effect = ValueError("mismatch")
            with self.assertRaises(ValueError):
                launcher.main()
            lookup.assert_not_called()
            audit.side_effect = None
            lookup.return_value = SimpleNamespace(returncode=0,stdout=b"sk-ant-" + b"fixture")
            runner.side_effect = RuntimeError("simulate interruption")
            with self.assertRaises(RuntimeError):
                launcher.main()
            self.assertNotIn("ANTHROPIC_API_KEY",os.environ)
            self.assertNotIn("fixture",repr(lookup.call_args))
            self.assertNotIn("fixture",repr(sys.argv))
