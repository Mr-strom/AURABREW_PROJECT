import os
from pathlib import Path
import json
import streamlit as st

st.set_page_config(page_title="AuraBrew Care",page_icon="☕",layout="wide",initial_sidebar_state="expanded")

# Streamlit Community Cloud secrets are supplied as top-level TOML entries.
for key in ("LLM_PROVIDER","LLM_MODEL","LLM_ENDPOINT","LLM_API_KEY","DEMO_MODE","VECTOR_BACKEND","REQUIRE_LANGGRAPH","SIMILARITY_THRESHOLD"):
    try:
        if key in st.secrets: os.environ[key]=str(st.secrets[key])
    except (FileNotFoundError,KeyError): pass

from src.graph import SCENARIOS,run
from src.llm import LLM
from src.rag.retriever import Retriever
from src.rag.citations import citation

st.markdown("""
<style>
.block-container {padding-top:2rem; padding-bottom:3rem; max-width:1450px}
[data-testid="stSidebar"] {background:#153B35;}
[data-testid="stSidebar"] h1,[data-testid="stSidebar"] h2,[data-testid="stSidebar"] h3,
[data-testid="stSidebar"] p,[data-testid="stSidebar"] label,[data-testid="stSidebar"] small,
[data-testid="stSidebar"] [data-testid="stMarkdownContainer"] {color:#F3F8F5;}
[data-testid="stSidebar"] input {color:#193c35}
[data-testid="stMetric"] {background:#fff;border:1px solid #dce6e0;border-radius:12px;padding:12px 16px;}
[data-testid="stMetricValue"] {font-size:25px;}
[data-testid="stVerticalBlockBorderWrapper"] {border-radius:12px;}
[data-testid="stChatMessage"] {border-radius:10px;}
div[data-testid="stExpander"] {border-radius:8px;}
.kicker {font-size:11px;letter-spacing:.17em;font-weight:700;color:#477268;text-transform:uppercase;}
.hero {background:linear-gradient(115deg,#164D43,#2B6B59);color:white;padding:26px 30px;border-radius:16px;margin-bottom:19px;}
.hero h1 {font-size:34px;line-height:1.15;margin:7px 0;color:white;}
.hero p {font-size:15px;color:#d6e8df;margin:0;max-width:680px;}
.hero .kicker {color:#b3e2cf;}
.badge {color:#18634e;background:#e3f0e9;padding:5px 10px;border-radius:6px;font-size:12px;font-weight:650;}
</style>
""",unsafe_allow_html=True)

@st.cache_resource
def get_retriever(backend,threshold):
    return Retriever(backend=backend)

try:
    r=get_retriever(os.getenv("VECTOR_BACKEND","auto"),os.getenv("SIMILARITY_THRESHOLD","0.20"))
    model=LLM()
except Exception as exc:
    st.error("Configuration or index initialization failed: "+str(exc));st.stop()

with st.sidebar:
    st.markdown("## ☕ AuraBrew Care")
    st.caption("AuraBrew X2 • support workspace")
    st.divider()
    st.markdown("### Demo scenarios")
    key=st.radio("Choose a scenario",list(SCENARIOS),format_func=lambda k:SCENARIOS[k]["label"],label_visibility="collapsed")
    st.caption(SCENARIOS[key]["question"])
    (demo,clear)=st.columns(2)
    use_demo=demo.button("Run demo",type="primary",use_container_width=True,key="run_demo")
    if clear.button("Clear",use_container_width=True,key="clear"):
        st.session_state.pop("result",None);st.session_state.pop("history",None);st.rerun()
    st.divider()
    st.markdown("### Environment")
    st.caption("Model: "+("Offline rules (no API)" if model.provider=="offline" else model.provider+" · "+model.model))
    st.caption("Index: "+r.backend)
    st.caption(f"{len(r.records)} indexed sections · θ {r.threshold:.2f}")
    st.caption("Fictional training product. Not an actual service or warranty.")

st.markdown('<div class="hero"><div class="kicker">PRODUCT SUPPORT & TROUBLESHOOTING</div><h1>How can we help with your AuraBrew?</h1><p>Ask a question about the X2. The triage, troubleshooting and policy-review agents work together to verify answers from approved documentation.</p></div>',unsafe_allow_html=True)
if r.backend!="faiss":
    st.warning("Diagnostic mode: FAISS is unavailable; real NumPy cosine retrieval is active. Install requirements for the required FAISS backend.")
if model.provider=="offline":
    st.info("Offline demonstration: local rules and extractive document answers. Configure a real LLM provider to enable model-assisted agents.")

if use_demo:
    prompt=SCENARIOS[key]["question"]; scenario=key
else:
    prompt=None; scenario=""
left,right=st.columns([1.18,1],gap="large")
with left:
    st.subheader("Ask the assistant")
    with st.form("question_form",clear_on_submit=True):
        question=st.text_area("Describe the issue",placeholder="Example: My AuraBrew X2 is not dispensing coffee…",height=110,max_chars=3000)
        submitted=st.form_submit_button("Analyze issue",type="primary",use_container_width=True)
    if submitted: prompt=question; scenario=""
    if prompt is not None:
        try:
            with st.spinner("Running triage, retrieval and policy review…"):
                result=run(prompt,scenario,r,model)
            st.session_state["result"]=result
        except Exception as exc:
            st.error("Workflow failed: "+str(exc))
    result=st.session_state.get("result")
    if result:
        with st.chat_message("user"):
            st.markdown(result["question"])
        if result["status"]=="escalated":
            st.error("Human review requested")
        else:
            st.success("Source-backed response approved")
        with st.chat_message("assistant"):
            st.markdown(result["final_answer"])
        if result["human_summary"]:
            with st.expander("Human handoff summary",expanded=True):
                st.json(result["human_summary"],expanded=False)
        reviews=result["reviewer_findings"]
        st.subheader("Reviewer findings")
        for review in reviews:
            with st.container(border=True):
                verdict=review["verdict"]
                st.markdown(f"**Review {review['revision']+1} · {verdict.upper()}**")
                for f in review["findings"]:
                    if f["claim"]: st.markdown(f"> {f['claim']}")
                    if f["verdict"]=="flag": st.error(f["reason"])
                    elif f["verdict"]=="escalate": st.warning(f["reason"])
                    else: st.caption(f["reason"])
                    if f.get("citation"): st.caption(f["citation"])
        if result["revision_count"]:
            with st.container(border=True):
                st.markdown("**Before → after correction**")
                st.caption("Original draft (not delivered to customer)")
                st.markdown("\n\n".join("- "+c["text"] for c in reviews[0]["draft"]))
                st.caption("Corrected response")
                st.markdown(result["final_answer"])
    else:
        with st.container(border=True):
            st.markdown("**Start with a question or sample scenario**")
            st.caption("The approved response and any policy corrections appear here.")

with right:
    st.subheader("Agent trace")
    if result:
        metrics=st.columns(3)
        metrics[0].metric("Agent steps",len(result["trace"]))
        metrics[1].metric("Revisions",result["revision_count"])
        metrics[2].metric("Sources",len(result["retrieved_passages"]))
        st.caption(result["orchestration"]+" · "+result["backend"])
        for i,item in enumerate(result["trace"],1):
            with st.expander(f"{i:02d} · {item['agent']}",expanded=False):
                if item["output"].get("controlled_fault"): st.warning("Controlled faulty draft for demo")
                st.json(item["output"],expanded=False)
        st.subheader("Citations & retrieved evidence")
        for p in result["retrieved_passages"]:
            score="Policy lookup" if p["score"] is None else f"Cosine {p['score']:.3f}"
            with st.expander(citation(p)+" · "+score,expanded=False):
                st.caption(p["topic"])
                st.markdown(p["text"])
                if p["facts"]: st.json(p["facts"])
        st.download_button("Download complete JSON trace",data=json.dumps(result,indent=2,ensure_ascii=False),file_name="aurabrew_trace.json",mime="application/json",use_container_width=True)
    else:
        with st.container(border=True):
            st.markdown("**Waiting for a request**")
            st.caption("Triage → Retrieval → Troubleshooting → Policy reviewer → Answer or human escalation")
    st.divider()
    st.subheader("Knowledge library")
    for file in sorted((Path(__file__).parent/"data/sample_docs").iterdir()):
        if file.suffix.lower() in (".pdf",".md",".docx"):
            st.download_button("↓ "+file.name,file.read_bytes(),file_name=file.name,mime="application/pdf" if file.suffix==".pdf" else "application/vnd.openxmlformats-officedocument.wordprocessingml.document" if file.suffix==".docx" else "text/markdown",key=file.name,use_container_width=True)

