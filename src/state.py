from typing import TypedDict, NotRequired

class Claim(TypedDict):
    text: str
    source_id: str

class TicketState(TypedDict):
    question: str
    scenario: NotRequired[str]
    triage_result: dict
    retrieved_passages: list[dict]
    draft_answer: list[Claim]
    reviewer_findings: list[dict]
    revision_count: int
    status: str
    final_answer: str
    trace: list[dict]
    evidence_issue: str
    conflicts: list[dict]
    human_summary: dict
    backend: str
    model_mode: str
    orchestration: str

def trace(state,agent,output):
    return [*state["trace"],{"agent":agent,"revision":state["revision_count"],"output":output}]
