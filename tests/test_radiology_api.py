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
        self.assertEqual(len(response.json()['trace']),3)
        self.assertFalse(response.json()['execution_performed'])
    def test_invalid_case_rejected(self):
        response=TestClient(app).post('/radiology/verify',json={'case':{},'proposal':{}})
        self.assertEqual(response.status_code,422)
    def test_no_old_discharge_routes(self):
        self.assertEqual(TestClient(app).get('/cases').status_code,404)
