import json
from pathlib import Path

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from assurance.differential.engine import verify
from assurance.formal_z3.solver import verify_interest


ROOT = Path(__file__).resolve().parents[1]
REPORTS = ROOT / "evidence" / "reports"

app = FastAPI(
    title="LegacyLift Assurance Engine",
    description="Independent legacy modernization verification",
    version="1.0.0"
)

MODULES = [
    {
        "id": "A",
        "name": "Differential Execution",
        "technology": ["GnuCOBOL", "Python", "Hypothesis"],
        "description": "Compare legacy and modern program outputs"
    },
    {
        "id": "B",
        "name": "Formal Verification",
        "technology": ["Z3", "Python AST", "COBOL parser"],
        "description": "Source-derived equivalence verification"
    },
    {
        "id": "C",
        "name": "Business Invariants",
        "technology": ["Python", "Pytest", "Hypothesis"],
        "description": "Financial consistency and business rules"
    },
    {
        "id": "D",
        "name": "Reliability Verification",
        "technology": ["PostgreSQL", "Docker", "Locust"],
        "description": "Concurrency, fault tolerance and performance"
    },
    {
        "id": "E",
        "name": "Mutation Testing",
        "technology": ["Python", "Pytest"],
        "description": "Controlled software defect detection"
    }
]


class InterestRequest(BaseModel):
    balance: int = Field(
        ge=0,
        le=10000000,
        strict=True
    )


def read_report(relative_path):

    path = REPORTS / relative_path

    if not path.is_file():
        raise HTTPException(
            status_code=404,
            detail="Verification evidence not generated"
        )

    try:
        return json.loads(
            path.read_text(encoding="utf-8-sig")
        )

    except (OSError, ValueError):
        raise HTTPException(
            status_code=500,
            detail="Verification evidence unavailable"
        )


@app.get("/")
def home():
    return {
        "service": "LegacyLift Assurance Engine",
        "version": "1.0.0",
        "documentation": "/docs"
    }


@app.get("/health")
def health():

    return {
        "service": "assurance-engine",
        "status": "UP",
        "evidence_directory_available": REPORTS.is_dir()
    }


@app.get("/api/assurance/modules")
def modules():
    return {
        "total_modules": len(MODULES),
        "modules": MODULES
    }


@app.get("/api/assurance/differential")
def differential():
    return read_report("latest.json")


@app.get("/api/assurance/formal")
def formal():

    try:
        return verify_interest()

    except Exception:
        raise HTTPException(
            status_code=503,
            detail="Formal verification unavailable"
        )


@app.get("/api/assurance/reliability")
def reliability():
    return read_report("reliability_latest.json")


@app.get("/api/assurance/mutation")
def mutation():
    return read_report(
        "mutation/mutation_latest.json"
    )


@app.post("/api/assurance/verify/interest")
def verify_single_interest(request: InterestRequest):

    try:
        return verify(request.balance)

    except Exception:
        raise HTTPException(
            status_code=503,
            detail="Differential execution unavailable"
        )


@app.get("/api/assurance/summary")
def summary():

    evidence = {}

    reports = {
        "differential_and_formal": "latest.json",
        "reliability": "reliability_latest.json",
        "mutation": "mutation/mutation_latest.json"
    }

    for name, path in reports.items():

        try:
            report = read_report(path)

            evidence[name] = {
                "status": report.get("status", "UNVERIFIED"),
                "verification_id": report.get("verification_id"),
                "source": path
            }

            if name == "mutation":
                evidence[name].update({
                    "total_mutants": report.get("total_mutants"),
                    "killed": report.get("killed"),
                    "mutation_score_percent": report.get(
                        "mutation_score_percent"
                    )
                })

            if name == "reliability":
                evidence[name]["summary"] = report.get("summary")

        except HTTPException as error:

            evidence[name] = {
                "status": (
                    "NOT_RUN"
                    if error.status_code == 404
                    else "ERROR"
                )
            }

    return {
        "project": "LegacyLift",
        "modules": MODULES,
        "evidence": evidence,
        "scope": "Controlled assurance benchmark",
        "deployment_approved": False,
        "integration_status": "PENDING"
    }


from threading import Lock
from assurance.pipeline import run_pipeline

PIPELINE_LOCK = Lock()


@app.post("/api/assurance/run")
def execute_assurance_pipeline():

    if not PIPELINE_LOCK.acquire(blocking=False):

        raise HTTPException(
            status_code=409,
            detail="Verification already running"
        )

    try:

        return run_pipeline()

    except Exception:

        raise HTTPException(
            status_code=500,
            detail="Verification pipeline failed"
        )

    finally:

        PIPELINE_LOCK.release()


@app.get("/api/assurance/results/latest")
def latest_pipeline_result():

    return read_report(
        "pipeline/pipeline_latest.json"
    )


@app.get("/api/assurance/invariants")
def invariant_results():

    report = read_report(
        "pipeline/pipeline_latest.json"
    )

    for module in report["modules"]:

        if module["module"] == "C":
            return module

    raise HTTPException(
        status_code=404,
        detail="Invariant evidence not available"
    )


from assurance.passport import generate_passport


@app.post("/api/assurance/passport")
def create_verification_passport():

    if not PIPELINE_LOCK.acquire(blocking=False):
        raise HTTPException(
            status_code=409,
            detail="Verification operation already running"
        )

    try:
        return generate_passport()

    except Exception:
        raise HTTPException(
            status_code=409,
            detail="Valid pipeline evidence required"
        )

    finally:
        PIPELINE_LOCK.release()


@app.get("/api/assurance/passport/latest")
def latest_verification_passport():

    return read_report(
        "passport/passport_latest.json"
    )


from assurance.deployment_gate import evaluate_deployment


@app.post("/api/assurance/deployment/evaluate")
def deployment_decision():

    if not PIPELINE_LOCK.acquire(blocking=False):

        raise HTTPException(
            status_code=409,
            detail="Verification operation already running"
        )

    try:

        return evaluate_deployment()

    except Exception:

        raise HTTPException(
            status_code=503,
            detail="Deployment evaluation unavailable"
        )

    finally:

        PIPELINE_LOCK.release()


@app.get("/api/assurance/deployment/latest")
def latest_deployment_decision():

    return read_report(
        "deployment/deployment_latest.json"
    )
