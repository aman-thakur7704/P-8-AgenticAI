import logging
import time
from typing import Dict, Any, List, Optional
from opentelemetry import trace
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.resources import Resource
from opentelemetry.trace import StatusCode, Status

from app.config import settings

logger = logging.getLogger("clinical_discharge.observability")

class ClinicalTelemetry:
    """
    OpenTelemetry Instrumentation for Clinical Multi-Agent Discharge Workflow.
    Features:
    - End-to-end tracing across pipeline lifecycle, agent nodes, tools, and MCP servers.
    - Zero Protected Health Information (PHI) in telemetry spans (HIPAA / Privacy compliant).
    - Token tracking and estimated API cost accounting.
    - Human-in-the-loop approval auditing.
    - In-memory trace store for API and frontend inspection.
    """

    def __init__(self):
        resource = Resource.create({"service.name": settings.OTEL_SERVICE_NAME})
        self.provider = TracerProvider(resource=resource)
        self.tracer = self.provider.get_tracer("clinical_discharge.tracer", settings.APP_VERSION)
        
        # In-memory structured telemetry store for inspection: pipeline_id -> telemetry summary
        self.pipeline_traces: Dict[int, Dict[str, Any]] = {}
        self.active_spans: Dict[str, Any] = {}

    def start_pipeline_span(self, pipeline_run_id: int, case_id: int):
        span = self.tracer.start_span(f"pipeline_run_{pipeline_run_id}")
        span.set_attribute("pipeline.id", pipeline_run_id)
        span.set_attribute("case.id", case_id)
        span.set_attribute("workflow.orchestrator", "LangGraph")
        
        self.active_spans[f"pipeline_{pipeline_run_id}"] = span
        self.pipeline_traces[pipeline_run_id] = {
            "pipeline_id": pipeline_run_id,
            "case_id": case_id,
            "start_time": time.time(),
            "end_time": None,
            "duration_ms": 0.0,
            "agents": [],
            "tools_called": [],
            "mcp_calls": [],
            "rag_queries": [],
            "llm_calls": [],
            "token_usage": {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0},
            "estimated_cost_usd": 0.0,
            "safety_status": "PENDING",
            "human_approval": None
        }
        return span

    def end_pipeline_span(self, pipeline_run_id: int, final_status: str, safety_passed: bool):
        span_key = f"pipeline_{pipeline_run_id}"
        if span_key in self.active_spans:
            span = self.active_spans.pop(span_key)
            span.set_attribute("pipeline.status", final_status)
            span.set_attribute("safety.passed", safety_passed)
            span.set_status(Status(StatusCode.OK if safety_passed else StatusCode.ERROR))
            span.end()

        if pipeline_run_id in self.pipeline_traces:
            trace_rec = self.pipeline_traces[pipeline_run_id]
            trace_rec["end_time"] = time.time()
            trace_rec["duration_ms"] = round((trace_rec["end_time"] - trace_rec["start_time"]) * 1000, 2)
            trace_rec["safety_status"] = final_status

    def record_agent_span(
        self,
        pipeline_run_id: int,
        agent_name: str,
        step_number: int,
        duration_ms: float,
        status: str,
        alerts_count: int = 0
    ):
        with self.tracer.start_as_current_span(f"agent_{agent_name.replace(' ', '_').lower()}") as span:
            span.set_attribute("pipeline.id", pipeline_run_id)
            span.set_attribute("agent.name", agent_name)
            span.set_attribute("agent.step_number", step_number)
            span.set_attribute("agent.duration_ms", duration_ms)
            span.set_attribute("agent.status", status)
            span.set_attribute("agent.alerts_count", alerts_count)
            span.set_status(Status(StatusCode.OK if status == "SUCCESS" else StatusCode.ERROR))

        if pipeline_run_id in self.pipeline_traces:
            self.pipeline_traces[pipeline_run_id]["agents"].append({
                "agent_name": agent_name,
                "step_number": step_number,
                "duration_ms": duration_ms,
                "status": status,
                "alerts_count": alerts_count,
                "timestamp": time.time()
            })

    def record_tool_span(
        self,
        pipeline_run_id: int,
        tool_name: str,
        duration_ms: float,
        success: bool,
        items_processed: int = 0
    ):
        with self.tracer.start_as_current_span(f"tool_{tool_name.lower()}") as span:
            span.set_attribute("pipeline.id", pipeline_run_id)
            span.set_attribute("tool.name", tool_name)
            span.set_attribute("tool.duration_ms", duration_ms)
            span.set_attribute("tool.success", success)
            span.set_attribute("tool.items_processed", items_processed)

        if pipeline_run_id in self.pipeline_traces:
            self.pipeline_traces[pipeline_run_id]["tools_called"].append({
                "tool_name": tool_name,
                "duration_ms": duration_ms,
                "success": success,
                "items_processed": items_processed,
                "timestamp": time.time()
            })

    def record_mcp_span(
        self,
        pipeline_run_id: int,
        server_name: str,
        tool_name: str,
        duration_ms: float,
        success: bool
    ):
        with self.tracer.start_as_current_span(f"mcp_{tool_name.lower()}") as span:
            span.set_attribute("pipeline.id", pipeline_run_id)
            span.set_attribute("mcp.server", server_name)
            span.set_attribute("mcp.tool", tool_name)
            span.set_attribute("mcp.duration_ms", duration_ms)
            span.set_attribute("mcp.success", success)

        if pipeline_run_id in self.pipeline_traces:
            self.pipeline_traces[pipeline_run_id]["mcp_calls"].append({
                "server": server_name,
                "tool": tool_name,
                "duration_ms": duration_ms,
                "success": success,
                "timestamp": time.time()
            })

    def record_rag_span(
        self,
        pipeline_run_id: int,
        retrieval_mode: str,
        chunks_count: int,
        top_relevance_score: float,
        evidence_sufficient: bool
    ):
        with self.tracer.start_as_current_span("rag_retrieval") as span:
            span.set_attribute("pipeline.id", pipeline_run_id)
            span.set_attribute("rag.retrieval_mode", retrieval_mode)
            span.set_attribute("rag.chunks_retrieved", chunks_count)
            span.set_attribute("rag.top_score", top_relevance_score)
            span.set_attribute("rag.evidence_sufficient", evidence_sufficient)

        if pipeline_run_id in self.pipeline_traces:
            self.pipeline_traces[pipeline_run_id]["rag_queries"].append({
                "mode": retrieval_mode,
                "chunks_retrieved": chunks_count,
                "top_score": top_relevance_score,
                "evidence_sufficient": evidence_sufficient,
                "timestamp": time.time()
            })

    def record_llm_span(
        self,
        pipeline_run_id: int,
        model_name: str,
        prompt_tokens: int,
        completion_tokens: int,
        duration_ms: float
    ):
        total_tokens = prompt_tokens + completion_tokens
        # Pricing model: $0.20 per 1M prompt tokens, $0.60 per 1M completion tokens
        cost_usd = round((prompt_tokens * 0.00000020) + (completion_tokens * 0.00000060), 6)

        with self.tracer.start_as_current_span("llm_inference") as span:
            span.set_attribute("pipeline.id", pipeline_run_id)
            span.set_attribute("llm.model", model_name)
            span.set_attribute("llm.prompt_tokens", prompt_tokens)
            span.set_attribute("llm.completion_tokens", completion_tokens)
            span.set_attribute("llm.total_tokens", total_tokens)
            span.set_attribute("llm.cost_usd", cost_usd)
            span.set_attribute("llm.duration_ms", duration_ms)

        if pipeline_run_id in self.pipeline_traces:
            trace_rec = self.pipeline_traces[pipeline_run_id]
            trace_rec["llm_calls"].append({
                "model": model_name,
                "prompt_tokens": prompt_tokens,
                "completion_tokens": completion_tokens,
                "total_tokens": total_tokens,
                "cost_usd": cost_usd,
                "duration_ms": duration_ms
            })
            trace_rec["token_usage"]["prompt_tokens"] += prompt_tokens
            trace_rec["token_usage"]["completion_tokens"] += completion_tokens
            trace_rec["token_usage"]["total_tokens"] += total_tokens
            trace_rec["estimated_cost_usd"] = round(trace_rec["estimated_cost_usd"] + cost_usd, 6)

    def record_human_approval_span(
        self,
        pipeline_run_id: int,
        doctor_id: str,
        decision: str,
        override_used: bool
    ):
        with self.tracer.start_as_current_span("human_physician_approval") as span:
            span.set_attribute("pipeline.id", pipeline_run_id)
            span.set_attribute("doctor.id", doctor_id)
            span.set_attribute("doctor.decision", decision)
            span.set_attribute("doctor.override_used", override_used)

        if pipeline_run_id in self.pipeline_traces:
            self.pipeline_traces[pipeline_run_id]["human_approval"] = {
                "doctor_id": doctor_id,
                "decision": decision,
                "override_used": override_used,
                "timestamp": time.time()
            }

    def get_pipeline_telemetry(self, pipeline_run_id: int) -> Optional[Dict[str, Any]]:
        return self.pipeline_traces.get(pipeline_run_id)

clinical_tracer = ClinicalTelemetry()
