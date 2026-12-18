import os
import pytest
from src.graph import run,SCENARIOS
from src.llm import LLM
from src.rag.retriever import Retriever
from src.rag.citations import citation
from src.agents.policy_reviewer import review

@pytest.fixture(scope="module")
def retriever(tmp_path_factory):
    return Retriever(cache=tmp_path_factory.mktemp("index"),backend="auto")
@pytest.fixture
def model(): return LLM(provider="offline")

def test_retrieval_citation(retriever):
    hits=retriever.search("No water flow coffee not dispensing")
    assert hits[0]["score"]>=retriever.threshold
    assert citation(hits[0])=="[AuraBrew_Manual.pdf, p.1]"

def test_clean_case(retriever,model):
    s=run(SCENARIOS["clean"]["question"],"clean",retriever,model)
    assert s["status"]=="answered"
    assert "[AuraBrew_Manual.pdf, p.1]" in s["final_answer"]
    assert all(f["verdict"]=="pass" for f in s["reviewer_findings"][0]["findings"])

def test_replacement_correction(retriever,model,monkeypatch):
    monkeypatch.setenv("DEMO_MODE","true")
    s=run(SCENARIOS["replacement"]["question"],"replacement",retriever,model)
    assert s["status"]=="answered" and s["revision_count"]==1
    assert [r["verdict"] for r in s["reviewer_findings"]]==["revise","approved"]
    assert "free replacement" in s["reviewer_findings"][0]["draft"][0]["text"]
    assert "excluded" in s["final_answer"]
    assert "[Warranty_Policy.md, Section 2.1]" in s["final_answer"]
    assert "qualify" not in s["final_answer"]

def test_empty_retrieval(retriever,model):
    assert retriever.search("zzzzqqqq") == []
    s=run("zzzzqqqq","",retriever,model)
    assert s["status"]=="escalated" and s["human_summary"]
    assert not s["draft_answer"]

def test_weak_retrieval(retriever,model):
    s=run(SCENARIOS["unknown"]["question"],"unknown",retriever,model)
    assert s["status"]=="escalated"
    assert max(p["score"] for p in s["retrieved_passages"])<retriever.threshold

def test_conflicting_documents(retriever,model):
    s=run(SCENARIOS["conflict"]["question"],"conflict",retriever,model)
    assert s["status"]=="escalated"
    assert set(s["conflicts"][0]["values"])=={"5","10"}
    assert "AuraBrew_Manual.pdf, p.3" in s["final_answer"] and "AuraBrew_FAQ.md, Section 2.1" in s["final_answer"]

def test_no_forced_fault_for_custom_question(retriever,model):
    s=run(SCENARIOS["replacement"]["question"],"",retriever,model)
    assert not any(t["output"].get("controlled_fault") for t in s["trace"])
    assert s["revision_count"]==0

def test_two_revision_limit(retriever,model,monkeypatch):
    from src import graph
    original=graph.troubleshoot
    def invalid_draft(state,r,llm,fault):
        result=original(state,r,llm,False)
        result["draft_answer"]=[{"text":"You qualify for free replacement.","source_id":"unknown"}]
        return result
    monkeypatch.setattr(graph,"troubleshoot",invalid_draft)
    s=run(SCENARIOS["replacement"]["question"],"replacement",retriever,model)
    assert s["revision_count"]==2
    assert s["status"]=="escalated"
    assert [r["verdict"] for r in s["reviewer_findings"]]==["revise","revise","escalate"]

def test_provider_failure(retriever,model,monkeypatch):
    def fail(*args,**kwargs): raise TimeoutError
    monkeypatch.setattr(model,"json",fail)
    s=run(SCENARIOS["clean"]["question"],"clean",retriever,model)
    assert s["status"]=="escalated"

def test_required_faiss(tmp_path):
    pytest.importorskip("faiss")
    r=Retriever(cache=tmp_path,backend="faiss")
    assert r.backend=="faiss" and (tmp_path/"index.faiss").is_file()
    assert citation(r.search("no water flow coffee not dispensing")[0])=="[AuraBrew_Manual.pdf, p.1]"

def test_required_langgraph(retriever,model):
    pytest.importorskip("langgraph")
    s=run(SCENARIOS["replacement"]["question"],"replacement",retriever,model,require_langgraph=True)
    assert s["orchestration"]=="LangGraph" and s["revision_count"]==1 and s["status"]=="answered"

def test_docx_section_metadata(tmp_path):
    import zipfile
    from src.rag.ingest import load_documents
    path=tmp_path/"Guide.docx"
    xml='<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body><w:p><w:pPr><w:pStyle w:val="Heading1"/></w:pPr><w:r><w:t>Cleaning</w:t></w:r></w:p><w:p><w:r><w:t>Wipe the exterior with a dry cloth.</w:t></w:r></w:p></w:body></w:document>'
    with zipfile.ZipFile(path,"w") as z: z.writestr("word/document.xml",xml)
    p=load_documents(tmp_path)[0]
    assert citation(p)=="[Guide.docx, Section 1: Cleaning]"
    assert p["claims"]==["Wipe the exterior with a dry cloth."]

def test_product_and_date(retriever,model):
    s=run("My AuraBrew X1 has no water flow. Purchased 15 January 2024.","",retriever,model)
    assert s["status"]=="escalated"
    assert s["triage_result"]["model"]=="AuraBrew X1"
    assert s["triage_result"]["purchase_date"]=="2024-01-15"
