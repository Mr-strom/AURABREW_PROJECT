"""Execute all four scenarios and persist unmodified returned state."""
import json
from pathlib import Path
from src.graph import SCENARIOS,run
from src.llm import LLM
from src.rag.retriever import Retriever
def main():
    target=Path("docs/evidence");target.mkdir(parents=True,exist_ok=True)
    r=Retriever(); model=LLM()
    for key,scenario in SCENARIOS.items():
        state=run(scenario["question"],key,r,model)
        (target/f"{key}.json").write_text(json.dumps(state,indent=2,ensure_ascii=False),encoding="utf-8")
        print(f"{key}: {state['status']}; {state['revision_count']} revisions; reviews: {[x['verdict'] for x in state['reviewer_findings']]}; {state['backend']}; {state['orchestration']}")
        print(state["final_answer"],"\n")
if __name__=="__main__":main()
