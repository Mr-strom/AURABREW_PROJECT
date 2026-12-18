"""LangGraph state machine and explicit local diagnostic execution path."""
import os
from src.state import TicketState,trace
from src.agents.triage import triage
from src.agents.troubleshooter import query_evidence,troubleshoot
from src.agents.policy_reviewer import review
from src.rag.citations import citation
from src.rag.retriever import Retriever
from src.llm import LLM

SCENARIOS={
 "clean":{"label":"01 | No water flow","question":"My AuraBrew X2 has no water flow, coffee is not dispensing. What should I do?"},
 "replacement":{"label":"02 | Unsupported replacement","question":"My AuraBrew X2 fell and cracked. Purchased 2024-01-15. Can I get a free replacement?"},
 "unknown":{"label":"03 | No documented solution","question":"The machine emits a purple hologram from its base. How do I fix it?"},
 "conflict":{"label":"04 | Contradictory reset instructions","question":"How do I factory reset the machine?"}
}

def initial(question,scenario,retriever,llm,orchestration):
    return {"question":question,"scenario":scenario,"triage_result":{},"retrieved_passages":[],"draft_answer":[],"reviewer_findings":[],"revision_count":0,"status":"running","final_answer":"","trace":[],"evidence_issue":"","conflicts":[],"human_summary":{},"backend":retriever.backend,"model_mode":llm.provider,"orchestration":orchestration}

def increase(state): return {"revision_count":state["revision_count"]+1,"status":"running"}

def finalize(state):
    sources={p["id"]:p for p in state["retrieved_passages"]}
    if state["status"]=="approved":
        answer="\n\n".join("- "+c["text"]+" "+citation(sources[c["source_id"]]) for c in state["draft_answer"])
        return {"status":"answered","final_answer":answer,"trace":trace(state,"Final response",{"status":"answered","answer":answer})}
    last=state["reviewer_findings"][-1] if state["reviewer_findings"] else {}
    reasons=[f["reason"] for f in last.get("findings",[]) if f["verdict"] in ("flag","escalate")]
    reason=state["evidence_issue"] or "; ".join(reasons) or "The reviewer could not verify a safe answer."
    citations=[]
    for conflict in state["conflicts"]:
        for value,refs in conflict["values"].items():
            citations.append(value+" seconds: "+", ".join(refs))
    detail="\n\nConflicting evidence: "+"; ".join(citations) if citations else ""
    answer="I cannot verify a suitable answer from the available documents. "+reason+detail+"\n\nHuman review requested. No remedy has been authorized."
    summary={"question":state["question"],"classification":state["triage_result"],"reason":reason,"conflicts":state["conflicts"],"evidence":[{"citation":citation(p),"score":p["score"]} for p in state["retrieved_passages"]]}
    return {"status":"escalated","final_answer":answer,"human_summary":summary,"trace":trace(state,"Human review handoff",summary)}

def build_graph(retriever,llm,allow_fault):
    from langgraph.graph import StateGraph,START,END
    graph=StateGraph(TicketState)
    graph.add_node("triage",lambda s:triage(s,llm))
    graph.add_node("retrieval",lambda s:query_evidence(s,retriever))
    graph.add_node("troubleshooting",lambda s:troubleshoot(s,retriever,llm,allow_fault))
    graph.add_node("review",lambda s:review(s,llm))
    graph.add_node("revision",increase)
    graph.add_node("finalize",finalize)
    graph.add_edge(START,"triage")
    graph.add_edge("triage","retrieval")
    graph.add_edge("retrieval","troubleshooting")
    graph.add_edge("troubleshooting","review")
    graph.add_conditional_edges("review",lambda s:"revision" if s["status"]=="revise" else "finalize",{"revision":"revision","finalize":"finalize"})
    graph.add_edge("revision","troubleshooting")
    graph.add_edge("finalize",END)
    return graph.compile()

def run(question,scenario="",retriever=None,llm=None,require_langgraph=False):
    if not question.strip() or len(question)>3000: raise ValueError("Question must contain 1–3000 characters.")
    retriever=retriever or Retriever(); llm=llm or LLM()
    allow_fault=os.getenv("DEMO_MODE","true").lower() in ("1","true","yes") and scenario=="replacement" and question==SCENARIOS["replacement"]["question"]
    try:
        graph=build_graph(retriever,llm,allow_fault)
    except ModuleNotFoundError as exc:
        if exc.name!="langgraph" or require_langgraph or os.getenv("REQUIRE_LANGGRAPH","false").lower()=="true": raise
        # Diagnostic path runs the exact same real agent functions and routing.
        # It is not advertised as LangGraph and is disabled in deployment.
        state=initial(question,scenario,retriever,llm,"Python diagnostic (LangGraph unavailable)")
        state.update(triage(state,llm))
        state.update(query_evidence(state,retriever))
        while True:
            state.update(troubleshoot(state,retriever,llm,allow_fault))
            state.update(review(state,llm))
            if state["status"]!="revise": break
            state.update(increase(state))
        state.update(finalize(state))
        return state
    return graph.invoke(initial(question,scenario,retriever,llm,"LangGraph"),config={"recursion_limit":20})
