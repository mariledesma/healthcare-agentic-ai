"""Radiology-only research API. No discharge routes or clinical write tools."""
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from run_prototype import run_pipeline

app=FastAPI(title='Radiology Evidence Governance',version='0.1.0')

class VerificationRequest(BaseModel):
    case: dict
    proposal: dict
    semantic: bool = True

@app.get('/health')
def health(): return {'status':'ok','workflow':'radiology_incidental_findings','execution_enabled':False}

@app.post('/radiology/verify')
def verify_route(request:VerificationRequest):
    try:return run_pipeline(request.case,request.proposal,'results/radiology/audit',semantic=request.semantic)
    except (ValueError,TypeError,KeyError,AttributeError) as error:
        raise HTTPException(status_code=422,detail='Invalid radiology case or proposal') from error


class GenerationRequest(BaseModel):
    case: dict

@app.get('/radiology/model')
def model_status():
    from llm.llm_client import LLMClient
    try: return LLMClient().readiness()
    except ValueError: raise HTTPException(status_code=503,detail='Invalid local model configuration')

@app.post('/radiology/generate')
def generate_route(request:GenerationRequest):
    try:return run_pipeline(request.case,audit_directory='results/radiology/audit',generate=True)
    except (ValueError,TypeError,KeyError,AttributeError) as error:
        raise HTTPException(status_code=422,detail='Invalid case or local model configuration') from error
