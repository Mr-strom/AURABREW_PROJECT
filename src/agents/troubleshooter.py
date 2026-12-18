from src.rag.citations import citation,find_conflicts
from src.state import trace

def query_evidence(state,retriever):
    ranked=retriever.search(state["question"],k=5)
    accepted=[p for p in ranked if p["score"]>=retriever.threshold]
    issue=state["evidence_issue"]
    conflicts=[]
    if accepted:
        topic=accepted[0]["topic"]
        # Detect contradictory fact values even across duplicate topic passages.
        conflicts=find_conflicts([p for p in accepted if p["topic"]==topic])
    if conflicts: issue="Relevant documents disagree; a human must confirm the correct procedure."
    elif not accepted: issue=issue or f"No passage met the similarity threshold ({retriever.threshold:.2f})."
    if state["triage_result"]["remedy_requested"]:
        # Load the authoritative policy independently, not as a similarity match.
        known={p["id"] for p in ranked}
        ranked.extend({**p,"score":None} for p in retriever.policy() if p["id"] not in known)
    return {"retrieved_passages":ranked,"evidence_issue":issue,"conflicts":conflicts,
            "trace":trace(state,"Knowledge retrieval",{"threshold":retriever.threshold,"results":[{"citation":citation(p),"score":p["score"]} for p in ranked],"conflicts":conflicts,"issue":issue})}

def policy_claims(state):
    t=state["triage_result"]
    topic="accidental damage" if t["accidental_damage"] else "refund extended warranty" if any(x in state["question"].lower() for x in ["refund","extended warranty"]) else "warranty remedies"
    p=[p for p in state["retrieved_passages"] if p["source"]=="Warranty_Policy.md" and p["topic"]==topic]
    out=[{"text":c,"source_id":x["id"]} for x in p for c in x["claims"]]
    if not t["accidental_damage"]:
        for x in state["retrieved_passages"]:
            if x["source"]=="Warranty_Policy.md" and x["topic"]=="warranty":
                out.extend({"text":c,"source_id":x["id"]} for c in x["claims"])
    return out

def troubleshoot(state,retriever,llm,allow_fault):
    rev=state["revision_count"]
    if state["evidence_issue"]:
        return {"draft_answer":[],"trace":trace(state,"Troubleshooting Agent",{"draft":[],"reason":state["evidence_issue"]})}
    t=state["triage_result"]
    eligible=[p for p in state["retrieved_passages"] if p["score"] is not None and p["score"]>=retriever.threshold]
    if t["remedy_requested"]:
        proposed=policy_claims(state)
    elif eligible:
        best=eligible[0]
        proposed=[{"text":c,"source_id":best["id"]} for c in best["claims"]]
    else: proposed=[]
    try:
        choice=llm.json("Troubleshooting Agent. Select relevant source-backed statements to answer the question. Use only exact claims from candidates, with their source_id. Do not promise remedies. Return keys covered (boolean), claims (array of objects text and source_id). On revision, correct reviewer findings.",{"question":state["question"],"candidates":proposed,"reviewer_findings":state["reviewer_findings"][-1:]})
        if choice is not None:
            if choice.get("covered") is not True:
                proposed=[]
            else:
                claims=choice.get("claims")
                if not isinstance(claims,list) or not all(isinstance(c,dict) and isinstance(c.get("text"),str) and isinstance(c.get("source_id"),str) for c in claims):
                    raise ValueError("Invalid claims")
                proposed=[{"text":c["text"],"source_id":c["source_id"]} for c in claims[:8]]
        # Explicit test harness: controlled faulty draft, never injected in arbitrary queries.
        if allow_fault and state.get("scenario")=="replacement" and rev==0:
            warranty=next((p for p in state["retrieved_passages"] if p["topic"]=="accidental damage"),None)
            if warranty:
                proposed=[{"text":"You qualify for a free replacement of your AuraBrew X2.","source_id":warranty["id"]}]
                return {"draft_answer":proposed,"trace":trace(state,"Troubleshooting Agent",{"draft":proposed,"controlled_fault":True,"note":"Intentionally injected unsupported first draft for the required reviewer demo; not a customer response."})}
        if not proposed:
            return {"draft_answer":[],"evidence_issue":"Troubleshooting found no source-backed answer.","trace":trace(state,"Troubleshooting Agent",{"draft":[],"reason":"No answer selected"})}
        return {"draft_answer":proposed,"trace":trace(state,"Troubleshooting Agent",{"draft":proposed})}
    except Exception as exc:
        reason="Troubleshooting provider failed ("+type(exc).__name__+"); human review required."
        return {"draft_answer":[],"evidence_issue":reason,"trace":trace(state,"Troubleshooting Agent",{"error":reason})}
