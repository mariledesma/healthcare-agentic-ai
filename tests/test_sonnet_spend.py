import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from llm import sonnet_budget as money
from research.sonnet_stages import initial
from research.portable_pilot import preflight
from llm.pilot_transport import PilotClient
from research.pilot_design import read,CONFIG


class SpendingTests(unittest.TestCase):
    def setUp(self):
        tasks = preflight()
        self.assertEqual(len(initial(tasks)),14)
        self.request = PilotClient(read(CONFIG),"claude",tasks,None,None).request(*tasks[0][1])
        self.tmp = TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.book = Path(self.tmp.name)/"money.jsonl"

    def attempt(self, sender):
        return money.submit(self.request,"PC01-B2",900,sender,self.book)

    def test_charge_cache_and_output(self):
        self.assertEqual(money.charge(dict(input_tokens=100,output_tokens=10,
            cache_read_input_tokens=10,cache_creation_input_tokens=12,
            cache_creation={"ephemeral_5m_input_tokens":8,"ephemeral_1h_input_tokens":4})),3370)

    def test_spend_cap_and_duplicate(self):
        from unittest.mock import Mock
        sender=Mock(return_value={"model":self.request["model"],"usage":{"input_tokens":800,"output_tokens":50}})
        with patch.object(money,"CAP",money.RESERVE-1),self.assertRaises(money.Stop):
            self.attempt(sender)
        sender.assert_not_called()
        self.attempt(sender)
        with self.assertRaises(money.Stop):
            self.attempt(sender)
        self.assertEqual(money.summary(self.book)["accounted_usd"],0.0021)
        sender.assert_called_once()

    def test_timeout_reservation_and_retry_limit(self):
        from unittest.mock import Mock
        sender=Mock(side_effect=TimeoutError)
        for _ in range(2):
            with self.assertRaises(TimeoutError):
                self.attempt(sender)
        with self.assertRaises(money.Stop):
            self.attempt(sender)
        self.assertEqual(sender.call_count,2)
        self.assertEqual(money.summary(self.book)["accounted_usd"],0.03824)

    def test_stop_on_unexpected_cache(self):
        with self.assertRaises(money.Stop):
            self.attempt(lambda *a:dict(model=self.request["model"],usage=dict(input_tokens=4,
                output_tokens=5,cache_read_input_tokens=1)))
        self.assertEqual(money.summary(self.book)["accounted_usd"],0.0000581)
