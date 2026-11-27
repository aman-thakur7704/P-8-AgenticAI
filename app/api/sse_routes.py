import logging
import json
import asyncio
from typing import AsyncGenerator, Optional, Dict, Any
from fastapi import APIRouter, Depends, HTTPException, Body
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session
from sqlalchemy import select

from app.database import get_db
from app.models.sql_models import CaseFile, PipelineRun
from app.pipeline.state import PatientRecordState
from app.orchestration.workflow import get_clinical_workflow
from app.pipeline.coordinator import pipeline_coordinator

logger = logging.getLogger("clinical_discharge.api.sse")
router = APIRouter(prefix="/api/pipeline", tags=["Live Agent Workflow Stream"])

@router.post("/execute-stream/{case_id}")
async def execute_pipeline_sse_stream(
    case_id: int,
    custom_text: Optional[str] = None,
    payload: Optional[Dict[str, Any]] = Body(None),
    db: Session = Depends(get_db)
):
    """
    FastAPI Server-Sent Events (SSE) live streaming endpoint.
    Streams real-time agent execution events directly to the browser.
    """
    text_to_use = None
    if payload and "custom_text" in payload and payload["custom_text"]:
        text_to_use = payload["custom_text"]
    elif custom_text:
        text_to_use = custom_text

    stmt = select(CaseFile).where(CaseFile.id == case_id)
    case_file = db.execute(stmt).scalar_one_or_none()
    if not case_file:
        raise HTTPException(status_code=404, detail="Case file not found")

    workflow = get_clinical_workflow()
    queue = asyncio.Queue()

    def sse_event_listener(event_dict):
        try:
            queue.put_nowait(event_dict)
        except Exception as e:
            logger.error(f"SSE queue error: {e}")

    workflow.register_event_listener(sse_event_listener)

    async def event_generator() -> AsyncGenerator[str, None]:
        # Launch pipeline execution in background thread
        loop = asyncio.get_running_loop()
        future = loop.run_in_executor(None, pipeline_coordinator.execute_pipeline, case_id, db, text_to_use)

        yield f"event: pipeline_init\ndata: {json.dumps({'case_id': case_id, 'title': case_file.title})}\n\n"

        while not future.done() or not queue.empty():
            try:
                event = await asyncio.wait_for(queue.get(), timeout=0.2)
                event_name = event.get("event", "message")
                data_str = json.dumps(event.get("data", {}))
                yield f"event: {event_name}\ndata: {data_str}\n\n"
            except asyncio.TimeoutError:
                continue

        try:
            final_state = await future
            yield f"event: pipeline_finished\ndata: {json.dumps({'status': final_state.pipeline_status, 'safety_passed': final_state.safety_checkpoint_passed, 'package_id': final_state.discharge_package_id})}\n\n"
        except Exception as e:
            yield f"event: pipeline_error\ndata: {json.dumps({'error': str(e)})}\n\n"

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no"
        }
    )
