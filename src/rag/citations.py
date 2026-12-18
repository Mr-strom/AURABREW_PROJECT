from .ingest import Passage

def citation(p: Passage) -> str:
    return f"[{p['source']}, {p['location']}]"

def exact_supported(claim: str, passage: Passage) -> bool:
    normalize=lambda s:" ".join(s.strip().split()).casefold()
    return any(normalize(claim)==normalize(c) for c in passage["claims"])

def find_conflicts(passages: list[dict]) -> list[dict]:
    by_fact={}
    for p in passages:
        for key,value in p["facts"].items():
            by_fact.setdefault((p["topic"],key),{}).setdefault(value,[]).append(citation(p))
    return [{"topic":topic,"fact":key,"values":values} for (topic,key),values in by_fact.items() if len(values)>1]
