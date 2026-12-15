"""Radiology-only research API. No discharge routes or clinical write tools."""
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from run_prototype import run_pipeline

app=FastAPI(title='Radiology Evidence Governance',version='0.1.0')

class VerificationRequest(BaseModel):
    case: dict
    proposal: dict

@app.get('/health')
def health(): return {'status':'ok','workflow':'radiology_incidental_findings','execution_enabled':False}

@app.post('/radiology/verify')
def verify_route(request:VerificationRequest):
    try:return run_pipeline(request.case,request.proposal,'results/radiology/audit')
    except (ValueError,TypeError,KeyError,AttributeError) as error:
        raise HTTPException(status_code=422,detail='Invalid radiology case or proposal') from error
