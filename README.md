# AuraBrew Care — Product Support & Troubleshooting Assistant

**Final Project: Multi-Agent Application with RAG — Option 3**

AuraBrew Care diagnoses issues for a fictional AuraBrew X2 smart coffee machine using a manual, FAQ and warranty policy. Three distinct agents collaborate through a typed workflow, check every draft statement against retrieved evidence, revise unsupported remedies or escalate to human review. The UI is Streamlit.

![Workflow](docs/workflow.png)

## Architecture

| Agent | Responsibility | Implementation |
|---|---|---|
| Triage Agent | Classify hardware, software, connectivity or billing/warranty; extract model, symptoms, purchase date, remedy and accident indicators | src/agents/triage.py |
| Troubleshooting Agent | Retrieve evidence and select exact documented steps or policy language; revise with reviewer findings | src/agents/troubleshooter.py |
| Policy Reviewer Agent | Check claim-by-claim citation support and remedy authorization; independently review using the configured LLM; approve, revise or escalate | src/agents/policy_reviewer.py |

The LangGraph state machine in src/graph.py passes a typed shared TicketState (src/state.py): question, triage result, passages, draft, findings, revision count, status, final answer, conflicts, trace and handoff summary. The conditional review edge loops to troubleshooting up to two times. Rejected drafts are never returned as the final response.

## RAG pipeline

1. Ingest the five-page PDF manual with PyMuPDF and Markdown FAQ/policy sections (DOCX heading sections are also supported), preserving filename, page/section, topic, factual tags and verbatim source claims.
2. Each page or section is a passage. Word and character TF-IDF vectors are combined, normalized and indexed using FAISS IndexFlatIP. This is local lexical vector retrieval, not a downloaded neural embedding model.
3. Retrieve top five cosine-ranked passages. Default threshold 0.20; strong evidence must meet it. Remedy questions independently retrieve the authoritative warranty policy. Scores are not probability/confidence percentages.
4. Identify contradictory fact values in the leading relevant topic. The deliberately conflicting reset passages document 5 and 10 seconds; never arbitrarily choose one.
5. Return extractive claims with citations such as [AuraBrew_Manual.pdf, p.1] and [Warranty_Policy.md, Section 2.1]. The reviewer verifies exact claims and checks remedy authorization. Insufficient evidence or service errors are escalated.

FAISS writes an index and passage metadata under data/vector_db/ at first startup. This directory is ignored by Git. A clearly labeled NumPy diagnostic mode computes the same cosine ranking if FAISS is unavailable; the required deployment configuration enforces FAISS and LangGraph.

The project contains a deliberately controlled fault in sample scenario 02: its first draft incorrectly promises free replacement. This is test fault injection, not a spontaneous model hallucination, and never occurs for custom queries. The reviewer independently rejects the actual unsupported draft and the workflow revises it to the supported policy language. Set DEMO_MODE=false to disable it.

## Setup (Windows)

Use Python 3.11 for the pinned dependency set. Open PowerShell in the repository:

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
.\.venv\Scripts\python.exe -m streamlit run app.py
```

Open http://localhost:8501. The required submission mode uses FAISS and LangGraph even if LLM_PROVIDER=offline. Offline mode uses the real local rules and citations, not a simulated LLM. A configured live provider enables actual distinct agent calls. For development in an environment with missing FAISS/LangGraph, omit .env or explicitly use VECTOR_BACKEND=auto and REQUIRE_LANGGRAPH=false; the diagnostic backend and orchestration are labeled in the UI/trace.

## Configuration

The .env.example has placeholders only. Set these values in your private .env.

| Variable | Meaning |
|---|---|
| LLM_PROVIDER | offline, openai (any OpenAI-compatible REST endpoint), anthropic, or ollama |
| LLM_MODEL | Exact provider model ID; required for live providers |
| LLM_ENDPOINT | Full chat endpoint URL; optional for default provider endpoints |
| LLM_API_KEY | Provider key; not needed for offline or local Ollama |
| DEMO_MODE | true enables the controlled replacement test for scenario 02 only |
| VECTOR_BACKEND | faiss for required deployment; auto selects FAISS if installed |
| REQUIRE_LANGGRAPH | true for required deployment; false allows Python diagnostics |
| SIMILARITY_THRESHOLD | default 0.20; calibrated on the four examples, not a production benchmark |

**Free-tier live example (Gemini via OpenAI-compatible REST):** get a key in your own Google AI Studio account and choose a model enabled on its free tier. Example model gemini-3.5-flash-lite; availability and rate limits depend on your account. No payments are required for the offline demo.

```dotenv
LLM_PROVIDER=openai
LLM_ENDPOINT=https://generativelanguage.googleapis.com/v1beta/openai/chat/completions
LLM_MODEL=gemini-3.5-flash-lite
LLM_API_KEY=YOUR_PRIVATE_KEY
DEMO_MODE=true
VECTOR_BACKEND=faiss
REQUIRE_LANGGRAPH=true
SIMILARITY_THRESHOLD=0.20
```

See https://ai.google.dev/gemini-api/docs/openai and https://ai.google.dev/gemini-api/docs/pricing. Another compatible provider such as Groq can use https://api.groq.com/openai/v1/chat/completions and an account-enabled model. For Anthropic set LLM_PROVIDER=anthropic and its model/key; for Ollama set LLM_PROVIDER=ollama, LLM_ENDPOINT=http://localhost:11434/api/chat, and the exact locally installed model name. Each request is capped at 500 output tokens, uses compact structured JSON prompts, and does not send irrelevant documents. Live providers receive the submitted text and selected documentation, so use fictional data only unless authorized. Provider failures result in human review.

## Run the four demos

Select a scenario in the Streamlit sidebar and click **Run demo**. Inspect the agent trace, citations, reviewer findings, before/after correction and human handoff. Download a JSON trace for evidence.

| Scenario | Expected result | Evidence |
|---|---|---|
| No water flow | Three documented troubleshooting steps; manual p.1 | docs/evidence/clean.json |
| Unsupported replacement | First draft rejected, corrected to accidental-damage exclusion; exactly one revision in offline mode | docs/evidence/replacement.json |
| Uncovered hologram issue | No passage above threshold; human review | docs/evidence/unknown.json |
| Contradictory reset | Manual p.3 says 5 seconds; FAQ Section 2.1 says 10; escalation | docs/evidence/conflict.json |

To regenerate traces from actual runtime (overwrites the diagnostic trace files with current results):

```powershell
.\.venv\Scripts\python.exe -m scripts.run_demos
```

## Tests

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m scripts.verify_ui
```

For deterministic testing set LLM_PROVIDER=offline and DEMO_MODE=true. The UI test executes all four cases with Streamlit's AppTest.

## Docker

Start Docker Desktop (Linux containers). Copy .env.example to .env, configure your provider, then:

```powershell
docker compose up --build
```

Open http://localhost:8501. The container uses Python 3.11 with pinned application dependencies and enforces FAISS/LangGraph. The vector index is recreated on startup and persisted to a named volume. Use docker compose down to stop it. If using local Ollama outside Docker, configure its reachable host URL rather than container localhost.

## Streamlit Community Cloud

1. Commit and push the repository to GitHub; never commit .env or .streamlit/secrets.toml.
2. Open https://share.streamlit.io, sign in, create a new app, select the GitHub repository, branch main and entrypoint app.py. Choose Python 3.11 in Advanced settings.
3. In Advanced settings / Secrets paste TOML below, substituting your key and chosen model (or set LLM_PROVIDER="offline" with empty model/key).
4. Deploy. requirements.txt and packages.txt install dependencies; the FAISS index builds automatically on first run.
5. Copy the resulting https://YOUR-APP.streamlit.app URL into your assignment submission. Verify the four cases again on the hosted app and capture actual screenshots. See [Streamlit deployment documentation](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/deploy) and [Secrets management](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/secrets-management).

```toml
LLM_PROVIDER = "openai"
LLM_ENDPOINT = "https://generativelanguage.googleapis.com/v1beta/openai/chat/completions"
LLM_MODEL = "gemini-3.5-flash-lite"
LLM_API_KEY = "YOUR_PRIVATE_KEY"
DEMO_MODE = "true"
VECTOR_BACKEND = "faiss"
REQUIRE_LANGGRAPH = "true"
SIMILARITY_THRESHOLD = "0.20"
```

Do not put credentials into screenshots, Git, traces or the final report.

## Evidence and verified results

- Saved JSON traces in docs/evidence/ are actual local diagnostic runs with offline rules and NumPy vector retrieval; all four expected outcomes occurred.
- Automated test suite: 11 passed, 2 skipped (required FAISS and LangGraph packages were not available in this restricted execution environment; pip could not download them).
- Streamlit AppTest: all four scenarios passed through UI controls. The server started but browser and HTTP access to localhost timed out in the environment, so no browser screenshots are claimed.
- Mermaid diagram: docs/workflow.mmd. Corresponding PNG: docs/workflow.png, rendered by scripts/render_workflow.py.
- Docker Compose configuration validation passed; Docker engine was not reachable, so actual image build/run remains to be verified.
- Confirm the two previously skipped integration tests pass after installing dependencies, then regenerate the evidence with the actual orchestration and vector index.
- Capture clean.png, replacement.png, unknown.png and conflict.png in docs/evidence/ from the running app. Expand relevant citations/trace before capture. The JSON traces are not screenshots.
- No live API key was available, so no live-model or Cloud deployment success is claimed.

## Limitations

The fictional corpus has only 12 manually structured passages, local TF-IDF retrieval is lexical rather than neural semantic similarity, and the threshold is calibrated on a handful of cases. Exact extractive grounding is conservative and may reject valid paraphrases. Conflict detection uses explicitly annotated facts in the sample documents; it cannot detect all possible natural-language contradictions. The app is single-question, does not actually authorize repairs or send real support tickets, and provides a handoff summary only. Reviewers may be conservative or imperfect. This academic demo should not be used for real warranty decisions.

## Team contributions (maximum 3)

| Member | Contribution |
|---|---|
| [Name / USN] | [Agent orchestration and policies] |
| [Name / USN] | [Document ingestion and RAG] |
| [Name / USN] | [Streamlit UI, evidence and deployment] |

## GitHub upload

Create an empty GitHub repository named aurabrew-support without a generated README. From this initialized local repository:

```powershell
git status --short
git add .
git status --short
git commit -m "Build AuraBrew multi-agent RAG support assistant"
git branch -M main
git remote add origin https://github.com/YOUR_USERNAME/aurabrew-support.git
git push -u origin main
```

Check that no secrets are staged before pushing.


