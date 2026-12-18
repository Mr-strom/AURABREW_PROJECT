import re
from datetime import date
from src.rag.citations import exact_supported,citation
from src.state import trace

# The reviewer evaluates all claims; exact extractive citations provide a conservative
# mechanical support check. Conditional policy language is not an authorization.
def review(state,llm):
    findings=[]
    ids={p["id"]:p for p in state["retrieved_passages"]}
    triage=state["triage_result"]
    draft=state["draft_answer"]
    if state["evidence_issue"]:
        findings.append({"claim":None,"verdict":"escalate","reason":state["evidence_issue"]})
    elif not draft:
        findings.append({"claim":None,"verdict":"escalate","reason":"No answer to review"})
    for c in draft:
        p=ids.get(c["source_id"])
        reasons=[]
        if not p or not exact_supported(c["text"],p): reasons.append("Claim is not an exact statement in its cited passage.")
        remedy=bool(re.search(r"\b(replacement|refund|free repair|extended warranty|free of charge)\b",c["text"],re.I))
        if remedy:
            conditional=bool(re.search(r"excluded|must not|does not promise|must review|may authorize|after inspection",c["text"],re.I))
            if not p or p["source"]!="Warranty_Policy.md": reasons.append("Remedy requires a warranty-policy citation.")
            if triage["accidental_damage"] and p and p["topic"]=="warranty remedies" and "may authorize" in c["text"].lower():
                reasons.append("Manufacturing-defect remedies are not suitable for accidental damage; Section 2.1 governs.")
            if not conditional:
                reasons.append("Unsupported remedy promise: human authorization is required by Section 3.1.")
                if triage["accidental_damage"]: reasons.append("Accidental damage is excluded under Section 2.1.")
                if triage["purchase_date"]:
                    purchased=date.fromisoformat(triage["purchase_date"])
                    today=date.today()
                    if (today.year-purchased.year)*12+today.month-purchased.month-(today.day<purchased.day)>=12:
                        reasons.append("Purchase is outside the 12-month limited warranty.")
        findings.append({"claim":c["text"],"citation":citation(p) if p else c["source_id"],"verdict":"flag" if reasons else "pass","reason":" ".join(reasons) if reasons else "Exact citation verified; no unauthorized remedy promise."})
    # Model reviewer may add objections, never override a deterministic objection.
    if draft and not state["evidence_issue"]:
        try:
            checked=llm.json("Policy Reviewer Agent. Examine every claim and its cited source for grounding, eligibility, contradictions and promises. Reject unsupported claims. Return approved (boolean), findings (array of strings).",{"question":state["question"],"triage":triage,"draft":draft,"cited_sources":[ids[c["source_id"]] for c in draft if c["source_id"] in ids],"policy":[p for p in ids.values() if p["source"]=="Warranty_Policy.md"]})
            if checked is not None:
                if checked.get("approved") is not True:
                    findings.append({"claim":None,"verdict":"flag","reason":"LLM reviewer rejected: "+str(checked.get("findings",[]))[:700]})
        except Exception as exc:
            findings.append({"claim":None,"verdict":"escalate","reason":"Reviewer provider failed ("+type(exc).__name__+")."})
    # If reviewers reject, do not publish a draft. Two maximum revisions.
    verdict="escalate" if any(f["verdict"]=="escalate" for f in findings) else "revise" if any(f["verdict"]=="flag" for f in findings) else "approved"
    if verdict=="revise" and state["revision_count"]>=2: verdict="escalate"
    record={"revision":state["revision_count"],"verdict":verdict,"findings":findings,"draft":draft}
    return {"reviewer_findings":[*state["reviewer_findings"],record],"status":verdict,"trace":trace(state,"Policy Reviewer Agent",record)}

