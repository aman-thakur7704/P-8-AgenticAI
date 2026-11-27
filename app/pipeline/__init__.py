from app.pipeline.state import PatientRecordState, AgentExecutionStep

def get_pipeline_coordinator():
    from app.pipeline.coordinator import pipeline_coordinator
    return pipeline_coordinator

__all__ = [
    "PatientRecordState",
    "AgentExecutionStep",
    "get_pipeline_coordinator"
]
