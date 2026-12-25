# Progress

## Current phase
**5 of 7 phases done (1–5, all committed, CI green). Phase 6 in progress: code, dataset and judge done; completeness check finished and tuning stopped (2026-12-22, #114–115). Hierarchical go/no-go passed (2026-12-25, #116): 3 of 3 valid reports, so hierarchical stays the second config. 4 of 52 runs done (sequential q10; hierarchical q01–q03). Next: the daily eval via cron (48 runs left). Phase 7 started 2026-12-25: README with two Mermaid diagrams, `examples/` (EN + AR reports), global daily run limit `MAX_RUNS_PER_DAY` (#117; 384 tests passing), `docs/deploy.md` + `make ui-tunnel` (refuses to open a tunnel unless the running api has a limit; tested 2026-12-25: UI and WebSocket work through the link over `--protocol http2`, QUIC kept dropping on this Wi-Fi; a full run through the link is still untested). Static demo page built (#118): `make site`, published by `.github/workflows/pages.yml`, live at https://magda-elkot.github.io/researchcrew/ since 2026-12-25; checked in headless Chrome, 393 tests passing. Langfuse screenshot added (`docs/assets/langfuse-trace.png`, taken with headless Chrome); it exposed dead trace links, fixed (#119; 394 tests passing). Still to do: demo GIF (needs a run with free Groq quota), final results table.**

## Done
- 2026-11-13: plan reviewed against SPEC.md. Docs updated: PLAN.md, all phase docs, and the new phase-2b spike. Decisions recorded in DECISIONS.md.
- 2026-11-13: Phase 1.
  - All dependency groups (`api`, `docs`, `frontend`, `dev`) resolved together in one `uv.lock` (204 packages). CPU-only torch.
  - crewai 1.15.41 forces mcp 1.x and pydantic <2.13 (DECISIONS #20–21).
  - `app/config.py` (Settings, `get_settings`, `require`), `app/log.py` (JSON + redaction), `app/schemas.py` (all SPEC contracts + API models).
  - Placeholder API (`/health`, `/metrics`, startup key check) and CLI stub (`uv run researchcrew`).
  - 55 tests passing; ruff and mypy (strict) clean.
  - Docker: multi-stage non-root api image (1.47 GB) + Qdrant v1.20.1; both healthy in compose.
  - Makefile, `.gitignore`, `.dockerignore`, `.env.example`, GitHub Actions CI (lint-test + docker build).
- 2026-11-13: Phase 2: docs-mcp (DECISIONS #27–38, measurements in DECISIONS).
  - `extract.py`: PyMuPDF, NFKC, scanned-PDF rejection, Arabic checks (presentation forms, reversed text), lam-alef fix, rejection of swapped-pair fonts. Found and handled on real WHO PDFs.
  - `chunking.py` (bge-m3 tokens, 800/100, page ranges), `embeddings.py` (bge-m3 CPU, thread cap), `store.py` (Qdrant, idempotent), `ingest.py` (`uv run ingest`, skips unchanged files).
  - `server.py`: FastMCP over streamable HTTP; tools `search_documents`, `get_document`; resource `docs://list`; `/health`.
  - 5 sample PDFs (WHO EMRO EN+AR, IRENA ×2, UNESCO flyer) → 230 chunks; `data/SOURCES.md`; topic notes in `data/notes/`.
  - 114 tests passing (fake embedder, in-memory Qdrant, real in-memory MCP client session); ruff + mypy strict clean.
  - Verified with MCP Inspector 2.13.0 (CLI): list tools/resources, both tools, the resource, a validation error.
  - Docker: `docs-mcp` image 1.73 GB, healthy in 12 s, non-root; model mounted from the host cache; CI builds both images.
  - Bruno: `docs_mcp_health.bru` added.
- 2026-11-13: review of Phases 1–2 (DECISIONS #39–41): ports bound to localhost (security), pipeline version in the ingest fingerprint, `--prune`, duplicate doc_id detection, `EMBEDDING_THREADS=0` = all cores; `get_document` now reads page ranges, capped (DECISIONS #42). 125 tests passing.

- 2026-11-13: Phase 2b local part (DECISIONS #43–46): single-container Space image (docs-mcp + Qdrant + bge-m3 + snapshot) passes every HF free-tier limit locally: 4.13 GB, cold start 9.1 s, RAM 1.15 GB, search median 103 ms on 2 CPUs, uid 1000. Your ONNX bge-m3 export was tested and not adopted (slower, different vectors). Review fixes: `*_token`/`*_secret` log redaction, entrypoint readiness check, model layer before code. 126 tests passing.

## Definition of done: Phase 2
- [x] `ingest` indexes data/pdfs (5 PDFs, 230 chunks; the broken 2019 WHO PDF is rejected by design).
- [x] Every docs-mcp tool (and the resource) has passing unit tests.
- [x] The server works with the MCP Inspector.

- 2026-11-15: hardware checked (i7-13650HX, 31 GB RAM, RTX 3050 Laptop 6 GB, no NVIDIA driver yet). An on-prem LLM plan (Ollama, vLLM benchmark, SearXNG; DECISIONS #52–59) was drafted, then reverted the same day because the NVIDIA driver couldn't be installed (see Known issues). Kept: self-hosted Langfuse, all tracing in Phase 5 (DECISIONS #60).

- 2026-11-15: Phase 3a done (DECISIONS #61–71).
  - Config: Tavily key, MCP client settings, tool-result size limits; `require()` rejects `.env.example` placeholders.
  - `app/tools/mcp.py`: server specs, `open_mcp_tools()` (skips a failing server, closes all on exit), `CompactTool` (required args only, hidden fixed args, shortened results). 154 tests passing; ruff + mypy clean.
  - `scripts/spike_mcp.py bench`: adapter vs native (docs search 75 vs 202 ms; filesystem 2 vs 827 ms) → MCPServerAdapter, connections per job.
  - `scripts/spike_mcp.py agent`: Llama 3.3 70B is gone from Groq → gpt-oss-120b. Found and fixed: strict tool schemas, null optional args, oversized results. Found for 3b: the model loops on tools without a budget and invents evidence when tools don't deliver.

- 2026-11-15: Phase 3b done (DECISIONS #72–82).
  - Plain-Python pipeline `run_research()`: Planner crew → main crew (one research task per sub-question with its own guarded tools → Analyst → Writer → Reviewer) → citation check → at most one revision.
  - `guarded.py` (budgets, deadline, retry once, events, recording), `evidence.py` (verbatim check incl. "…" quotes; labelled-text answers), `report.py` (citation check, Markdown with RTL), `language.py`, `usage.py`, `pacing.py` (token pacing + capped retry waits), `limits.py`.
  - CLI: `uv run researchcrew "question" [--depth] [--process]` → `outputs/<id>.json` + `.md`; exit codes 0/1/2.
  - api image: Node 24 + pinned filesystem MCP server (1.61 GB), verified in the container.
  - Real English run: completed, 7 evidence items, all sub-questions answered, 52K tokens, $0.012.
  - 255 tests passing; ruff + mypy strict clean.
- 2026-11-18: Phase 6 built (DECISIONS #101–105).
  - `evals/metrics.py` (citation coverage incl. Arabic sentence split, tool stats, percentiles), `evals/judge.py` (Gemini judge via LiteLLM: faithfulness vs raw tool output, completeness from per-aspect verdicts; pacing + backoff), `evals/run.py` (resumable per config/question, stops at Groq's daily limit, scores on Langfuse traces, dataset upload), `evals/report.py` (`evals/results.md`).
  - `evals/dataset.jsonl`: 26 questions (15 EN, 11 AR) on the 5 indexed PDFs, 3–5 expected aspects each, all checked against the documents.
  - `RunResult.tool_log` keeps raw tool outputs for the judge; `RecoveringLLM` recovers answers sent as fake tool calls.
  - `make eval`, `make eval-report`; mypy and CI cover `evals/`. 354 tests passing (also with the network off).
  - Daily automation `scripts/eval_daily.sh` (#109); transient provider failures are redone, not counted (#110).
  - Pilot q01: sequential completed (coverage 100 %, faithfulness 4.64, completeness 1.5); hierarchical failed on the fake-tool quirk, fixed afterwards (#104); a real re-run recovered a fake call and reached the Writer before Groq's daily limit stopped it cleanly (#108). Pacing now counts tool definitions and real usage (#106); one eval at a time (#107).
- 2026-11-18: Phase 5 done (DECISIONS #90–97).
  - Self-hosted Langfuse 4.80.0 in compose profile `observability` (web, worker, Postgres, ClickHouse, Redis, MinIO; pinned; only the UI published on 127.0.0.1:3000); `make langfuse-env` (random secrets + headless-init keys into `.env`), `make langfuse-up` / `langfuse-down`.
  - `app/observability.py`: tracing on only with Langfuse keys; CrewAI + LiteLLM instrumented; one root span per run with tags depth/model/process/version and the job id; `trace_id` on `RunResult`, in `GET /research/{id}` (+ `trace_url`) and on every log line inside a run.
  - uvicorn logs as JSON. Bug fixed: Docker images installed a stale build of our package after code-only changes (#96).
  - Real traced run: 45 observations (3 crews, 8 agent tasks, 18 LLM calls, 15 tool spans), tokens identical to ours, cost within 0.5 % (Langfuse knows Groq's cached-token price). The API container's spans reach Langfuse at `langfuse-web:3000` and are stored (re-checked after freeing disk space; the first API-run trace was lost to the full disk).
- 2026-11-16: Phase 4 done (DECISIONS #85–89).
  - `app/api/jobs.py`: SQLite job + event store (WAL, conditional status updates, final event saved with the result, timeout on read, restart cleanup).
  - `app/api/runner.py`: one job at a time in a worker thread; later jobs `queued`.
  - `app/api/routes.py`: `POST /research` (202), `GET /research/{id}` (+ `report_markdown`), `GET /research/{id}/events` (FastAPI built-in SSE, `Last-Event-ID` resume). Startup requires GROQ/TAVILY keys.
  - `app/agents/errors.py`: readable provider errors; LiteLLM/MCP INFO logs and CrewAI's checkpoint warning silenced.
  - `frontend/`: `client.py` (SSE parsing, reconnect) + `streamlit_app.py` (live feed, metrics, report, RTL via CSS, Markdown download).
  - Docker: frontend image (591 MB, non-root, healthcheck), compose service on 127.0.0.1:8501, `jobs_db` volume; CI builds it; `make api`, `make frontend`.
  - Real run through the API: 21 live SSE events, completed, 6 citations, 45.8K tokens, $0.0095, 340 s; the page rendered it (AppTest against the live API). Whole compose stack healthy.
  - Bugs found by the checks and fixed: the SSE parser waited for the whole stream; `frontend/app.py` shadowed the `app` package under Streamlit; local Streamlit listened on all interfaces.
  - 303 tests passing; ruff + mypy strict (now incl. `frontend`) clean.
- 2026-11-16: Phase 3 Arabic exit check (DECISIONS #84): completed on gpt-oss-120b; Arabic RTL report with citations, cross-lingual search into an English PDF, an honest "no evidence" for sq1; 53K tokens, $0.011, 428 s.

## Next
- 2026-11-20 decisions: Phase 7 made smaller (#111); hierarchical go/no-go on q01–q03 (#112); completeness prompt fix (#113, done in `app/agents/tasks.py` + test, not yet checked on a real run).
- **Step 1, completeness check (2026-11-20):** q01 re-run gave 1.5 again; query excerpt and 400-token chunks measured offline and rejected (#113). q01 turned out to be the hardest question for retrieval. Next: run 2 typical questions (q04, q10) sequential to see whether completeness is fine on average; then delete the pilot q01 results before the full run (prompts changed since).
  - 2026-11-20, q04 sequential: completed, citation coverage 91 %, faithfulness 4.2, **completeness 1.4** (aspects: no / partly / no / no / no), 42K tokens, $0.0099, 672 s, 5 tool calls, 1 revision, 3 evidence items dropped. So low completeness is **not** only a q01 problem: a typical question scores just as low. `evals/results.md` doesn't include q04 yet (run `make eval-report`).
  - 2026-12-22, q10 sequential, original prompt: coverage 100 %, faithfulness 4.0, completeness 2.5; 3 evidence items kept, 4 dropped. The Langfuse trace showed why: the dropped "quotes" were invented (table cells joined with "...", Morocco's 52 % turned into a 52 GW regional target) and one real sentence was dropped because the model fixed a PDF typo ("powe" -> "power").
  - Fixes: Researcher must quote one continuous passage and claim only what it states (#114); typo-tolerant match for long quotes, numbers and negations must match (#115; a "keep the longest real piece" variant was built, found to rescue only a table heading, and reverted). Tests now use LiteLLM's bundled price table (#114). 370 tests passing; ruff + mypy clean.
  - q10 re-runs: prompt fix only → kept 5 / dropped 3, faithfulness 5.0, completeness 2.0; prompt fix + typo match → kept 4 / dropped 1, faithfulness 3.71 (the Writer again stated "a 52 GW regional target" from Morocco's 52 %; the judge caught it), completeness 3.0; the typo match rescued nothing in that run (the model quoted the typo exactly). Runs: `evals/pilot/q10-sequential-*.json` and `evals/runs/sequential/q10.json`.
  - **Decision (your choice, 2026-12-22): stop tuning.** Completeness moved 2.5 → 2.0 → 3.0 over three near-identical q10 runs, so single runs can't show the effect of a change; the full eval measures it. Remaining weaknesses (few facts per sub-question in quick mode, the Analyst/Writer misreading numbers into claims) are findings for `evals/results.md`, not blockers.
- **Step 2, hierarchical go/no-go: done 2026-12-25, GO (#116).** `--config hierarchical --questions q01,q02,q03 --retry-failed`, 39 min, ~162K tokens, no daily-limit stop. All 3 produced a valid report:
  - q01: coverage 0 %, completeness 1.0, 58K tokens (every section says "no evidence", no citations, although sq1 and sq3 had evidence)
  - q02: coverage 100 %, faithfulness 4.17, completeness 1.0, 56K tokens
  - q03: coverage 100 %, faithfulness 4.86, completeness 2.5, 48K tokens
  - The 4 ERROR lines (12:24, q02) were Groq per-minute limits logged by `instructor` inside CrewAI; the pipeline's retry and pacing recovered, nothing failed.
  - **Finding:** in hierarchical mode the Writer wrote "No evidence was found" for 3 of the 6 sections that had evidence (q01 sq1+sq3, q03 sq1); sequential never did. Likely cause: the manager hands the Writer its own summary instead of the evidence items. Recorded as a finding, not fixed (tuning stopped, #114–115).
- **Step 3 (now):** the GitHub daily eval below runs by itself. Phase 7 continues in parallel (demo GIF, final results table).
- **Daily eval moved to GitHub Actions (2026-12-25, #120):** `.github/workflows/eval-daily.yml`, 01:07 UTC daily (03:07 in Cairo in winter). Set up (private repo `researchcrew-eval-runs`, deploy key, 3 API keys) and tested with limit 0: passed in 8 min (indexing 6 min 45 s), log saved to the private repo. The laptop cron line is removed. Not yet proven: a real research run on GitHub (first scheduled one: 2026-12-26). When all 52 runs are done: `gh workflow disable eval-daily.yml`.
- The eval then finishes by itself in ~2 weeks (48 runs left, ~4 per day). Check progress any time: `make eval-pull`, then `evals/results.md`.
- When all 52 runs are done: review `evals/results.md`, record the findings, commit; then Phase 7.
- Optional: Langfuse trace screenshot for the README; more sample PDFs (`data/SOURCES.md`).

## Known issues / risks
- The project folder moved (`Data1` → `Data2`): the `.venv` scripts still start with the old path, so `uv run pytest` fails with "Failed to spawn"; `uv run python -m pytest` works. Fix once: `uv sync --all-groups --reinstall`. The shell also still has `VIRTUAL_ENV` set to an old path (uv warns and ignores it): `deactivate` or a new terminal.
- LiteLLM downloads its price table on import: online it lists gpt-oss-120b at $0.33/$0.71 per M tokens (bundled: $0.15/$0.60), so the app's cost numbers depend on which table loaded; Langfuse shows the exact cost. Tests use the bundled table (#114).
- The Analyst/Writer can turn a number from one evidence item into a broader claim (q10: Morocco's 52 % → "a 52 GW regional target"); the evidence check can't catch that (the quote is real), only the faithfulness judge does.
- Faithfulness can't catch chart misreadings: PDF text puts chart labels and numbers side by side, so a wrong pairing still "appears in the source" (eval pilot q01, DECISIONS #105). Completeness against hand-written aspects catches them.
- The judge (Gemini 3.5 Flash-Lite) rejects `temperature`, so its scores can vary slightly between identical runs.
- The full eval takes 2–3 weeks on Groq's free tier (both configs share one 200K/day quota).
- Langfuse needs free disk space: when the disk was nearly full (2026-11-18, a container from another project), its MinIO refused writes and an API-run trace was lost (HTTP 500 on span upload). Fixed by freeing space; re-checked from the api container.
- Langfuse needs ~3–4 GB RAM while running (6 containers); start it only when you want traces (`make langfuse-up`). Without it, runs work the same; with keys set but Langfuse stopped, the API logs a warning and spans are dropped.
- Our cost numbers ignore Groq's cached-input discount (~0.5 % high); Langfuse shows the exact cost.
- CrewAI calls `load_dotenv()` when imported (`crewai/llm.py`): python-dotenv searches upward from CrewAI's own folder, so the project `.env` is loaded into the environment even when a command runs from another folder. Harmless (our settings read the same `.env`), but a "missing key" test only works without that file (found in the 2026-11-16 review).
- When the filesystem MCP server can't start (e.g. no `data/notes` in the working folder), it is skipped correctly, but only after the full `MCP_CONNECT_TIMEOUT` (30 s).
- gpt-oss on Groq sometimes answers a structured step (Writer `Report`) by calling a non-existent tool (`report`), like the `json` case (#75); CrewAI recovered in the run, but it costs one extra call.
- Jobs run one at a time: a second question waits until the first is done (~5–10 min each on the free tier).
- `make up` publishes the UI on 8501 and the API on 8000; if you run `make api`/`make frontend` locally at the same time, set `API_HOST_PORT`/`FRONTEND_HOST_PORT`/`DOCS_MCP_HOST_PORT` to other ports.
- gpt-oss-20b (tested as a second model, own 200K/day): Arabic path worked in one run (Arabic plan and queries, English chunks retrieved, first real web search), but the next run failed at the Planner: "Tool choice is required, but model did not call a tool" (structured output). gpt-oss-120b never failed there. If 20b becomes the Phase 6 comparison model, structured steps need one retry.
- **Groq free tier: 200K tokens/day = ~4 quick reports/day.** The daily window is rolling; spikes and diagnostics count too. Phase 6 needs a plan (spread over days, or a second model with its own quota).
- With 2 tool calls per sub-question (quick), the Researcher uses search_documents + get_document, so when the library has nothing it never reaches web search (Arabic run, sq1). Candidate fix in Phase 4/6: tell it to try the web when the search finds nothing, or drop get_document in quick mode.
- The References list repeats one document once per evidence item (no merging, no page numbers).
- docs-mcp run in a terminal must stay in the foreground: Ctrl+Z suspends it, and it keeps port 8001 but never answers (curl hangs). Use `fg` to resume, or Ctrl+C to stop.
- Reports cite only the PDF library so far: with "library first" the Researcher never needed web search in the real runs, and all citations came from one IRENA report. Citations show the doc_id, not page numbers yet.
- The Researcher sometimes returns an evidence block with an empty snippet (dropped); the raw answer is now logged to find the cause.
- `capped_retry_waits` patches a CrewAI internal (`crewai.llms.retry.get_retry_delay_seconds`); a test fails if CrewAI changes it.
- The filesystem MCP server needs Node >= 24 (the image has it); this machine has Node 22, which works through npx but is unsupported.
- Groq free tier for gpt-oss-120b: 8,000 tokens/min and 1,000 requests; one request may not exceed 8K tokens. A 5-agent run will be slow (minutes), and the eval will take many days (measured in Phase 3b).
- gpt-oss-120b keeps calling tools unless a budget stops it, and invents citations when tools return nothing useful (DECISIONS #69–70).
- The top search hits for "renewable energy jobs GCC" contain no jobs data: check eval questions against what the PDFs really cover.
- Hierarchical mode may be unreliable; the fallback is a two-model comparison.
- Self-hosted Langfuse needs ~4–6 GB RAM (6 containers); it lives in a compose profile and starts only when needed.
- `apt update` fails on `https://archive.ubuntu.com` with "certificate issuer unknown" (clock, certificate store or HTTPS interception on the network; not investigated, your choice). Effects: apt packages can't be installed or updated (the NVIDIA driver install failed), and the same network may break Docker image pulls, e.g. for Langfuse. Bruno's apt repo also refuses connections.
- HF Space: the docs-mcp spike fits locally; not yet verified on a real Space. The api + agents (Phase 3+) will add more RAM/CPU load.
- This machine's `docker build` is the legacy builder (no buildx plugin), so no BuildKit cache mounts outside compose.
- mcp is pinned below 2 because of crewai; revisit when crewai supports mcp 2.x.
- Starlette warns that `TestClient` with `httpx` is deprecated in favour of `httpx2`. Harmless for now; switching would add a library, so it needs approval.
- On this machine port 6333 is used by another Qdrant (`de-rs`), so the local `.env` sets `QDRANT_HOST_PORT=6335` and `QDRANT_URL=http://localhost:6335`.
- Sample data is thinner than planned (5 PDFs, not 10–15; AI ethics only a 2-page flyer; no Arabic energy document), because several publishers block scripted downloads.
- The UNESCO flyer has no licence statement, so it's git-ignored until confirmed.
- The WHO PDFs have no title metadata, so their title is the file name.
- Arabic numbers and punctuation can appear out of place inside RTL lines (PDF bidi order); search still works.
- The lam-alef fix covers only the safe "ال + alef-type" case. The WHO Arabic PDF also has mid-word reversed lam-alef (e.g. السالمة for السلامة); some Arabic queries lose recall ("patient safety" not in top 10). DECISIONS #47.
- VS Code shows "pydantic is not installed": select the project interpreter `.venv/bin/python`.
