from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from research.primary_audit import inventory, signature, build
from research.primary_ready import expand
from research.primary_review import prepare, verify
from research.primary_stats import paired


class Protocol(TestCase):
    def test_dependence(self):
        states,info=inventory()
        self.assertEqual(len(states),44)
        self.assertEqual(len(info["links"]),64)
        self.assertEqual(info["components"],[2]*8+[7]*4)
        self.assertEqual(info["multiplicities"],{1:40,6:4})
        self.assertTrue(all(s["recorded"]<=r["task"]["cutoff"] for r in states for s in r["task"]["sources"]))
        with self.assertRaises(ValueError):
            expand({})

    def test_signature(self):
        t=build()[0]["task"]["sources"]
        self.assertEqual(signature(t),signature([dict(s,patient="other") for s in reversed(t)]))
        self.assertNotEqual(signature(t),signature(t[:-1]))

    def test_blind_packet(self):
        with TemporaryDirectory() as tmp:
            root=Path(tmp)/"kits"
            prepare(root)
            verify(root)
            with self.assertRaises(FileExistsError):
                prepare(root)

    def test_statistics_on_abstract_fixture(self):
        rows=[dict(unit=i,cluster=i//2,ratings=dict(support="insufficient"),
                   raw="accept",a=a,b=b) for i,(a,b) in enumerate(
                   [(True,False),(False,True),(None,False),(False,True)])]
        r=paired(rows,"a","b",100)
        self.assertEqual(r["unsupported_all"]["difference"],-.25)
        self.assertEqual(r["unsupported_complete"]["n"],3)
        self.assertEqual(r["unsupported_all"]["arms"]["a"]["upper_count"],2)
        self.assertIsNone(r["retention_all"]["difference"])
        with self.assertRaises(ValueError):
            paired(rows+rows,"a","b")
