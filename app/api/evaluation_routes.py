import logging
import subprocess
import sys
import re
import time
from typing import Dict, Any, List
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app.database import get_db
from app.evaluation.evaluator import system_evaluator
from app.models.schemas import EvaluationResult

logger = logging.getLogger("clinical_discharge.api.evaluation")
eval_router = APIRouter(prefix="/api/evaluation", tags=["System Evaluation"])

_cached_evaluation_result = None

@eval_router.post("/run")
def run_system_evaluation(db: Session = Depends(get_db)):
    """
    Executes automated evaluation across all 8 synthetic benchmark cases.
    Computes:
    - Seeded Interaction Detection Sensitivity & Specificity
    - Missing-Field Error Detection Accuracy
    - Safety Checkpoint Enforcement Rate
    - Pipeline Latencies
    """
    global _cached_evaluation_result
    try:
        logger.info("Executing benchmark evaluation across 8 synthetic clinical cases...")
        results = system_evaluator.run_evaluation(db)
        _cached_evaluation_result = results
        return {
            "success": True,
            "message": "Benchmark evaluation completed across 8 synthetic clinical cases.",
            "metrics": results
        }
    except Exception as e:
        logger.exception("Benchmark evaluation run failed")
        raise HTTPException(status_code=500, detail=str(e))

@eval_router.get("/latest")
def get_latest_evaluation():
    """
    Returns the most recent evaluation benchmark results.
    Does NOT auto-run on page load to prevent unintended background executions.
    """
    global _cached_evaluation_result
    if _cached_evaluation_result:
        return {"has_run": True, "metrics": _cached_evaluation_result}
    
    return {
        "has_run": False,
        "message": "No benchmark evaluation has been executed yet. Click 'Run Benchmark' to execute."
    }

@eval_router.post("/run-pytest")
def run_pytest_suite():
    """
    Executes the full automated unit and integration test suite via pytest.
    Returns individual test results, pass/fail counters, and execution duration.
    """
    try:
        start_time = time.time()
        result = subprocess.run(
            [sys.executable, "-m", "pytest", "tests/", "-v", "--tb=short"],
            capture_output=True,
            text=True,
            timeout=60
        )
        duration_s = round(time.time() - start_time, 2)

        tests: List[Dict[str, str]] = []
        for line in result.stdout.splitlines():
            m = re.match(r"^(tests/[^:]+)::(.+?)\s+(PASSED|FAILED|SKIPPED)", line.strip())
            if m:
                file_path, test_name, status = m.groups()
                tests.append({
                    "file": file_path,
                    "name": test_name,
                    "status": status
                })

        passed_count = sum(1 for t in tests if t["status"] == "PASSED")
        failed_count = sum(1 for t in tests if t["status"] == "FAILED")
        skipped_count = sum(1 for t in tests if t["status"] == "SKIPPED")

        return {
            "success": result.returncode == 0,
            "total_tests": len(tests),
            "passed": passed_count,
            "failed": failed_count,
            "skipped": skipped_count,
            "duration_seconds": duration_s,
            "tests": tests,
            "raw_output": result.stdout
        }
    except Exception as e:
        logger.exception("Pytest execution failed")
        raise HTTPException(status_code=500, detail=str(e))
