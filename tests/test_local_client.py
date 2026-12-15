import json
import unittest
from unittest.mock import patch
from llm.llm_client import LLMClient,ModelError

class LocalClientTests(unittest.TestCase):
    def test_remote_endpoint_is_refused(self):
        with patch.dict('os.environ',{'OLLAMA_HOST':'https://example.com'}):self.assertRaises(ValueError,LLMClient)
    def test_metadata_and_usage_are_preserved(self):
        client=LLMClient()
        def request(path,payload=None):
            if path=='/api/tags':return {'models':[{'name':client.model,'digest':'fixture'}]}
            self.assertFalse(payload['stream']);self.assertEqual(payload['options']['temperature'],0)
            return {'done':True,'done_reason':'stop','message':{'content':'{"value":1}'},'prompt_eval_count':10,'eval_count':4}
        with patch.object(client,'_request',side_effect=request):
            self.assertEqual(client.generate_json('prompt',{},'test',{}),{'value':1})
        self.assertEqual(client.last_call['model_digest'],'fixture');self.assertEqual(client.last_call['output_tokens'],4)
    def test_truncated_response_not_accepted_even_if_json_parses(self):
        client=LLMClient()
        with patch.object(client,'readiness',return_value={'ready':True,'model_digest':'fixture'}),patch.object(client,'_request',return_value={'done':True,'done_reason':'length','message':{'content':'{}'}}):
            self.assertRaises(ModelError,client.generate_json,'prompt',{},'test',{})
        self.assertEqual(client.last_call['status'],'failed');self.assertEqual(client.last_call['raw_response'],'{}')
