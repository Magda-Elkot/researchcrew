# ResearchCrew

A multi-agent research assistant that answers a research question in **English or Arabic** with a
cited Markdown report. Five [CrewAI](https://docs.crewai.com) agents plan, research, analyse,
write and review; every piece of evidence comes from a tool reached through the
**Model Context Protocol (MCP)**, including a custom MCP server, **docs-mcp**, that searches a
multilingual PDF library.

**Demo page:** https://magda-elkot.github.io/researchcrew/ (example reports, diagrams, eval results; no keys needed).
**Example output:** the same question answered in [English](examples/en-gcc-renewable-drivers.md)
and [Arabic](examples/ar-gcc-renewable-drivers.md), with the full JSON and how to trace a claim
to its quote in [examples/](examples/README.md).

Everything runs on free tiers: Groq for the LLM, Tavily for web search and a self-hosted
Langfuse for tracing. A typical "quick" report costs about $0.01–0.02 and takes 7–14 minutes on
Groq's free tier.

<!-- Demo GIF: record it, save it as docs/assets/demo.gif, then uncomment the next line.
![ResearchCrew demo: a question, live agent progress and the finished report](docs/assets/demo.gif)
-->

## The problem

LLMs write fluent answers with confident, invented sources. A research report is only useful if
every claim can be traced to a document or web page, and if it says so when the sources don't
answer the question. ResearchCrew makes that traceability a hard rule rather than a hope:

- the Researcher may only use evidence returned by an MCP tool during this run;
- **each quote is checked in Python against the raw tool output** (verbatim, with tolerance for
  quote marks, spacing, Arabic diacritics and small in-word typo fixes, but never for a changed
  number or an added negation), and anything that doesn't match is dropped;
- every report sentence carries a `[n]` citation that must resolve to kept evidence;
- a sub-question without evidence is reported as such, not filled from the model's memory.

## Architecture

```mermaid
flowchart LR
    user([User]) --> ui["Streamlit UI<br/>(RTL for Arabic)"]
    cli(["CLI: uv run researchcrew"]) --> pipeline
    ui -- "POST /research<br/>GET /research/{id}" --> api["FastAPI"]
    api -- "SSE progress events" --> ui
    api <--> jobs[("SQLite<br/>jobs + events")]
    api --> runner["Job runner<br/>(one job at a time)"]
    runner --> pipeline["Research pipeline<br/>(CrewAI agents)"]
    pipeline -- "LLM calls via LiteLLM" --> groq["Groq<br/>gpt-oss-120b"]

    subgraph mcp ["Tools, all through MCP"]
        docs["docs-mcp (ours, FastMCP)<br/>search_documents · get_document<br/>resource docs://list"]
        tavily["Tavily MCP<br/>(hosted web search)"]
        fs["Filesystem MCP<br/>(read-only, data/notes)"]
    end

    pipeline -- "streamable HTTP" --> docs
    pipeline -- "streamable HTTP" --> tavily
    pipeline -- "stdio" --> fs
    docs --> qdrant[("Qdrant<br/>bge-m3 vectors, 1024-d")]
    ingest["ingest CLI<br/>PDF → text → chunks"] --> qdrant

    pipeline -. "OpenTelemetry spans" .-> langfuse["Langfuse (self-hosted)<br/>traces · tokens · cost · eval scores"]
```

Each box on the left is its own container in `docker-compose.yml` (`frontend`, `api`, `docs-mcp`,
`qdrant`); Langfuse runs in a separate compose profile, started only when traces are wanted.

### One research run

```mermaid
flowchart TD
    q["Question (en or ar)"] --> lang["Detect language"]
    lang --> plan["Planner<br/>3–6 sub-questions (ResearchPlan)"]
    plan --> research["Researcher, once per sub-question<br/>MCP tools only, tool budget per sub-question"]
    research --> check{"Evidence check in Python<br/>quote really in a tool result?"}
    check -- "no" --> dropped["Dropped and logged<br/>(never reaches the report)"]
    check -- "yes: EvidenceItem" --> analyst["Analyst<br/>merge duplicates, resolve contradictions,<br/>findings with confidence"]
    analyst --> writer["Writer<br/>title, summary, sections, [n] citations"]
    writer --> review{"Reviewer + citation check<br/>every claim cited? question answered?"}
    review -- "issues (max 1 revision)" --> writer
    review -- "approved, or revision used" --> report["Report JSON + Markdown<br/>tokens, cost, latency, trace link"]
```

The pipeline around the crews is plain Python (`app/agents/pipeline.py`), so each decision is
visible and unit-tested; the agents themselves are CrewAI.

## Agent roles

| Agent | Job | Output (Pydantic v2) |
|---|---|---|
| **Planner** | Splits the question into 3–6 sub-questions, each asking for facts a document can state directly | `ResearchPlan` |
| **Researcher** | Answers one sub-question with MCP tools only: the PDF library first, the web when the library has nothing | `EvidenceItem` (claim, exact quote, source URL or doc_id) |
| **Analyst** | Removes duplicates, resolves contradictions, extracts findings with a confidence level | `Finding` |
| **Writer** | Writes the report in the question's language, every factual sentence with a `[n]` marker | `Report` |
| **Reviewer** | Checks that every claim is cited and the question is answered; can send the report back to the Writer once | `ReviewResult` |

Two process modes are supported: **sequential** (default) and **hierarchical** (a CrewAI manager
agent delegates the tasks), compared in the evaluation.

## How MCP is used

[MCP](https://modelcontextprotocol.io) is an open protocol that lets an AI application use tools
and data from separate servers through one standard interface. The agents never call an API
directly: they see MCP tools, connected through the `crewai-tools` MCP adapter
(`app/tools/mcp.py`). Three servers:

| Server | Type | Transport | What the agents get |
|---|---|---|---|
| **docs-mcp** (`mcp_servers/docs_mcp/`) | **Built for this project** with the official MCP Python SDK (FastMCP), own container | streamable HTTP | `search_documents(query, top_k)`: semantic search over the PDF library in Qdrant (BAAI/bge-m3, multilingual, so an Arabic question finds English passages); `get_document(doc_id)`: text and metadata; resource `docs://list`: the indexed documents |
| **Tavily** | Ready-made, hosted | streamable HTTP | `tavily_search` (web search) |
| **Filesystem** | Ready-made (`@modelcontextprotocol/server-filesystem`, pinned) | stdio | read-only access to `data/notes/` |

Guardrails around every tool: a per-sub-question budget and a run limit of 25 tool calls, one
retry on failure and then skip (the run continues), a 15-minute run deadline, and results
shortened to fit Groq's request limit. If a server can't start, the run continues without it.

docs-mcp works on its own with any MCP client, for example the MCP Inspector:

```bash
npx -y @modelcontextprotocol/inspector@2.13.0 --cli http://localhost:8001/mcp --transport http --method tools/list
```

PDF ingestion (`uv run ingest data/pdfs`) extracts text with PyMuPDF, checks Arabic text for
reversed or broken letters, splits it into ~800-token chunks with 100 tokens of overlap, embeds them
with bge-m3 and stores them in Qdrant, skipping unchanged files. The sample library (5 PDFs from
WHO EMRO, IRENA and UNESCO, English and Arabic) is listed in [data/SOURCES.md](data/SOURCES.md).

## Setup

**Requirements:** Docker with compose, [uv](https://docs.astral.sh/uv/), and free API keys for
[Groq](https://console.groq.com) and [Tavily](https://tavily.com). A
[Gemini](https://aistudio.google.com) key is needed only for the evaluation judge. About 6 GB of
disk for images and the embedding model (bge-m3, ~2.3 GB, downloaded on first use).

```bash
git clone https://github.com/Magda-Elkot/researchcrew.git
cd researchcrew
cp .env.example .env          # then fill in GROQ_API_KEY and TAVILY_API_KEY
uv sync --all-groups          # Python dependencies (for ingest, CLI, tests)

docker compose up -d qdrant   # the vector database
uv run ingest data/pdfs       # index the sample PDFs (first run downloads bge-m3)
docker compose up --build -d  # or: make up
```

Then open the UI at http://localhost:8501 (the API docs are at http://localhost:8000/docs). A
missing key stops the API at startup with a message naming the variable.

Other ways to run it:

```bash
# Command line: writes outputs/<id>.json and .md (needs Qdrant + docs-mcp running)
uv run researchcrew "What renewable energy targets have the GCC countries set?" --depth quick

# API directly
curl -X POST localhost:8000/research -H 'content-type: application/json' \
     -d '{"question": "ما هي أولويات منظمة الصحة العالمية في إقليم شرق المتوسط؟", "depth": "quick"}'
curl -N localhost:8000/research/<id>/events    # live progress (Server-Sent Events)
curl localhost:8000/research/<id>              # status, report, citations, tokens, cost, latency

# Tracing (optional): self-hosted Langfuse at http://localhost:3000
make langfuse-env && make langfuse-up
```

Every variable is documented in [.env.example](.env.example). To show the running system to
someone else through a temporary public link (with a daily run limit protecting your keys), see
[docs/deploy.md](docs/deploy.md). Development: `make check` runs lint
(ruff), type checks (mypy, strict) and the tests (pytest, all LLM and API calls mocked), as CI
does on every push.

## Observability

With Langfuse keys set, every run is one trace with spans for each crew, agent, LLM call and tool
call, including tokens, cost and latency, tagged with depth, model, process and app version. The
API returns the trace link with the result, and evaluation scores are attached to the traces.

![One research run in Langfuse: eval scores on the trace, crews, agents, LLM calls and tool spans with time and cost](docs/assets/langfuse-trace.png)

## Evaluation

`evals/` holds 26 research questions (15 English, 11 Arabic) on the indexed documents, each with
3–5 expected aspects checked by hand against the PDFs. `make eval` runs them for two
configurations, **sequential vs hierarchical**, and writes [evals/results.md](evals/results.md):

- **Citation coverage:** share of report claims whose `[n]` markers resolve to checked evidence (automatic)
- **Faithfulness (1–5):** an LLM judge checks each cited claim against the raw tool output
- **Completeness (1–5):** the judge checks each expected aspect (yes / partly / no)
- **Tool-call success rate, tool calls per run, latency p50/p95, cost and tokens per report**

The judge is a different model (Gemini 3.5 Flash-Lite) from the generator (gpt-oss-120b), to avoid
the model grading itself. The runner respects free-tier limits: it paces calls to Groq's 8K
tokens/minute, stops cleanly at the 200K tokens/day limit and resumes the next day.

> **Status: in progress (4 of 52 runs).** Groq's free tier allows about 4 reports a day, so the
> full run takes about two weeks; this table will be replaced with the final numbers.

| Config | Runs | Citation coverage | Faithfulness | Completeness | Tool success | Cost / report |
|---|---|---|---|---|---|---|
| sequential | 1 | 100 % | 3.71 | 3.00 | 100 % | $0.021 |
| hierarchical | 3 | 67 % | 4.52 | 1.50 | 100 % | $0.021 |

Findings so far, from the pilot runs and their traces:

- The evidence check works: in one pilot run, 4 of 7 quotes failed it. Three were invented
  (table cells joined with "…", totals worked out by the model); the fourth was a real sentence
  whose PDF typo the model had silently corrected, which led to the typo-tolerant match. A
  stricter prompt cut the failed quotes to 1 of 5 in a later run.
- Completeness is the weak spot in quick mode (2 tool calls per sub-question): reports are
  faithful but miss facts that are in the library.
- In hierarchical mode the Writer sometimes says "no evidence was found" for a sub-question that
  has evidence (3 of 6 such sections in the go/no-go runs); sequential mode didn't do this.

## Project structure

```
app/agents/          agents, tasks, the pipeline, evidence and citation checks, pacing
app/tools/           MCP connections, guarded tools (budgets, retries, events)
app/api/             FastAPI routes, SQLite job store, background runner, SSE
frontend/            Streamlit page and API client
mcp_servers/docs_mcp/  docs-mcp server, PDF extraction, chunking, embeddings, ingest
evals/               dataset, metrics, judge, runner, results.md
tests/               pytest (no real LLM or API calls)
docs/                plan and phase notes;  DECISIONS.md: every design decision and why
```

## Limitations

- **Free-tier limits:** Groq allows 200K tokens a day (about 4 quick reports) and 8K tokens a
  minute, so a report takes 7–14 minutes and jobs run one at a time.
- **Small library:** 5 PDFs on 3 topics (the AI-ethics document is a 2-page flyer). Answers outside
  them depend on web search.
- **Quick mode gathers few facts:** 3 sub-questions × 2 tool calls; `deep` allows more, at more
  tokens.
- **Charts and tables in PDFs:** extracted text puts labels and numbers side by side, so the model
  can pair them wrongly; the quote check can't catch a wrong pairing of real text, only the
  faithfulness judge does.
- **Citations show the document id**, not page numbers, and repeat a document once per evidence item.
- **Temporary storage:** jobs live in a SQLite file in a Docker volume; there are no user accounts
  (a deliberate non-goal), so a public tunnel must stay short-lived.
- **Cost numbers come from LiteLLM's price table**, which it downloads at startup; Langfuse shows
  the exact cost.
- **Licence:** PDF extraction uses PyMuPDF, which is AGPL-3.0; for a closed-source deployment,
  pypdf is the permissive alternative.

## Next steps

- Finish the evaluation and replace the results table with the final numbers.
- Give the hierarchical Writer the evidence items directly, then re-measure.
- Page numbers in citations, and one reference entry per document.
- More documents per topic, including Arabic energy sources.
- A demo GIF and a Langfuse trace screenshot for this README and the demo page.
