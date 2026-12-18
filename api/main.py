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


class LongitudinalRequest(BaseModel):
    model_config = {"extra": "forbid"}
    case: dict
    proposal: dict


@app.post("/radiology/v2/verify")
def verify_longitudinal(request: LongitudinalRequest):
    """Synthetic research only. The client cannot specify the roster or a paid provider."""
    from llm.research_providers import local_provider
    from research.longitudinal import govern
    from research.temporal_study import ROSTER

    try:
        return govern(request.case, request.proposal, ROSTER, client=local_provider(),
                      audit_directory="results/radiology/audit_v2")
    except (ValueError, TypeError, KeyError, AttributeError) as error:
        raise HTTPException(status_code=422, detail="Invalid synthetic longitudinal input") from error


class PatientVerificationRequest(BaseModel):
    model_config = {"extra": "forbid"}
    case: dict
    proposals: list[dict]


@app.post("/radiology/v3/verify-patient")
def verify_patient_route(request: PatientVerificationRequest):
    """Verify synthetic finding-scoped assertions with local inference and no clinical writes."""
    from llm.research_providers import local_provider
    from research.governance_c import verify_patient
    from research.temporal_study import ROSTER
    try:
        return verify_patient(request.case, request.proposals, ROSTER, local_provider(),
                              audit_directory="results/radiology/audit_v3")
    except (ValueError, TypeError, KeyError, AttributeError) as error:
        raise HTTPException(status_code=422, detail="Invalid synthetic patient or proposal") from error


@app.post("/radiology/v4/verify-patient")
def verify_patient_v4(request: PatientVerificationRequest):
    """Synthetic development endpoint. Server-side roster and loopback model only."""
    from llm.research_providers import local_provider
    from research.phase4 import verify_patient
    from research.temporal_study import ROSTER
    try:
        return verify_patient(request.case, request.proposals, ROSTER, local_provider(),
                              audit_directory="results/radiology/audit_v4")
    except (ValueError, TypeError, KeyError, AttributeError) as error:
        raise HTTPException(status_code=422, detail="Invalid synthetic patient or proposal") from error


class PairedRequest(LongitudinalRequest):
    claims: list[str]


@app.post("/radiology/v5/assess")
def assess_paired(request: PairedRequest):
    """Synthetic research assessment with separate state and two-part claim decisions."""
    from llm.research_providers import local_provider
    from research.phase4b import consult
    try:
        return consult(request.case, request.proposal, request.claims, local_provider(),
                       audit_directory="results/radiology/audit_v5")
    except (ValueError, TypeError, KeyError, AttributeError) as error:
        raise HTTPException(status_code=422, detail="Invalid synthetic case or claim contract") from error


@app.post("/radiology/v6/assess")
def assess_claim_evidence(request: PairedRequest):
    """Synthetic claim-level verification with audited, local-only interpretation."""
    from llm.research_providers import local_provider
    from research.phase4c import consult
    try:
        return consult(request.case, request.proposal, request.claims, local_provider(),
                       audit_directory="results/radiology/audit_v6")
    except (ValueError, TypeError, KeyError, AttributeError) as error:
        raise HTTPException(status_code=422, detail="Invalid synthetic case or claim contract") from error
