import unittest
from unittest.mock import patch
from tests.test_radiology import fixture
try:
    from fastapi.testclient import TestClient
    from api.main import app
except ImportError:
    TestClient=None

@unittest.skipIf(TestClient is None,'FastAPI test dependencies unavailable')
class ApiTests(unittest.TestCase):
    def test_verified_proposal_trace_and_routing(self):
        c,p=fixture()
        with patch('run_prototype.AuditLogger'):
            response=TestClient(app).post('/radiology/verify',json={'case':c,'proposal':p})
        self.assertEqual(response.status_code,200)
        self.assertEqual(len(response.json()['trace']),4)
        self.assertFalse(response.json()['execution_performed'])
    def test_invalid_case_rejected(self):
        response=TestClient(app).post('/radiology/verify',json={'case':{},'proposal':{}})
        self.assertEqual(response.status_code,422)
    def test_no_old_discharge_routes(self):
        self.assertEqual(TestClient(app).get('/cases').status_code,404)

    def test_longitudinal_authorization_is_never_an_execution_grant(self):
        from research.temporal_study import development
        row = development()[9]
        body = {"case": row["case"], "proposal": row["proposal"]}
        with patch("research.longitudinal.AuditLogger"):
            response = TestClient(app).post("/radiology/v2/verify", json=body)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["action"], "human_review")
        self.assertFalse(response.json()["policy"]["execution_permitted"])
        self.assertFalse(response.json()["execution_performed"])
        forged = TestClient(app).post("/radiology/v2/verify", json={**body, "roster": {"p1": "clinician"}})
        self.assertEqual(forged.status_code, 422)

    def test_v2_missing_evidence_routes_to_clarification(self):
        from research.temporal_study import development
        from tests.test_longitudinal_v2 import MockProvider, output
        row = development()[0]
        body = {"case": row["case"], "proposal": {**row["proposal"], "claim": "Prior exam was normal."}}
        with patch("research.longitudinal.AuditLogger"), patch(
                "llm.research_providers.local_provider", return_value=MockProvider(output("unknown"))):
            response = TestClient(app).post("/radiology/v2/verify", json=body)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["action"], "clarify")
        self.assertEqual(response.json()["semantic"]["classification"], "insufficient")
