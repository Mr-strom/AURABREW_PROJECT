import re
from datetime import date, datetime
from src.state import trace

CATEGORIES=("hardware","software","connectivity","billing/warranty")
REMEDY=r"\b(replacement|replace|refund|free repair|extended warranty|warranty|free of charge)\b"
DAMAGE=r"\b(dropped|drop|fell|cracked|impact|spill|spilled|accidental)\b"

def triage(state,llm):
    q=state["question"];low=q.lower()
    remedy=bool(re.search(REMEDY,low))
    damage=bool(re.search(DAMAGE,low))
    category="billing/warranty" if remedy else "connectivity" if re.search(r"wifi|wi-fi|bluetooth|pair|connect",low) else "software" if re.search(r"reset|firmware|app|software",low) else "hardware"
    m=re.search(r"\baurabrew\s*(x\d+)\b|\b(x\d+)\b",low)
    model="AuraBrew "+(m[1] or m[2]).upper() if m else "Not stated (workspace: AuraBrew X2)"
    d=re.search(r"\b\d{4}-\d{2}-\d{2}\b",q)
    purchase_date=None
    if d:
        try: purchase_date=date.fromisoformat(d[0]).isoformat()
        except ValueError: pass
    if not purchase_date:
        d=re.search(r"\b(?:\d{1,2} [A-Za-z]+ \d{4}|[A-Za-z]+ \d{1,2},? \d{4}|\d{1,2}/\d{1,2}/\d{4})\b",q)
        if d:
            for fmt in ("%d %B %Y","%B %d %Y","%B %d, %Y","%d/%m/%Y","%d %b %Y","%b %d, %Y"):
                try: purchase_date=datetime.strptime(d[0],fmt).date().isoformat();break
                except ValueError: pass
    result={"category":category,"model":model,"symptoms":q,"purchase_date":purchase_date,"remedy_requested":remedy,"accidental_damage":damage}
    try:
        out=llm.json("Triage Agent. Classify category from hardware, software, connectivity, billing/warranty. Extract model, symptoms and purchase_date (ISO or null) only from question. Keys: category, model, symptoms, purchase_date.",{"question":q})
        if out is not None:
            if out.get("category") not in CATEGORIES: raise ValueError("Invalid category")
            result["category"]=out["category"]
            if isinstance(out.get("symptoms"),str): result["symptoms"]=out["symptoms"][:500]
            # Policy gates and exact date/model remain grounded in the raw question.
        return {"triage_result":result,"evidence_issue":"The documentation is only for AuraBrew X2." if m and model!="AuraBrew X2" else state["evidence_issue"],"trace":trace(state,"Triage Agent",result)}
    except Exception as exc:
        reason="Triage provider failed; human review required ("+type(exc).__name__+")."
        return {"triage_result":result,"evidence_issue":reason,"trace":trace(state,"Triage Agent",{"error":reason,"classification":result})}

