# 6. Interview questions (with answers), all phases

Try to answer out loud first, then click to see the answer.

## Phase 1

<details><summary><b>1. What is the difference between <code>pyproject.toml</code> and <code>uv.lock</code>?</b></summary>

`pyproject.toml` lists what we need, with allowed ranges (`crewai>=1.15.41`).
`uv.lock` records the **exact** versions chosen for all 204 packages, so every install is identical
(your laptop, CI, Docker).
</details>

<details><summary><b>2. uv installed crewai 1.6.1 without any error. Why was that a problem, and how did you fix it?</b></summary>

uv went back to an old crewai to satisfy our `mcp>=2.3` and `pydantic>=2.14` requirements.
We spotted it with `uv tree --outdated`. Forcing `crewai>=1.15.41` showed the real conflict:
new crewai needs `mcp<2` and `pydantic<2.13`. We chose the newest crewai and accepted those limits,
and recorded the reason in DECISIONS #20.
</details>

<details><summary><b>3. Why are API keys optional when the code is imported, but checked at startup?</b></summary>

So tests, CI and `/health` work without secrets. But the real app still fails **fast** with a clear message
(`Missing required environment variable: GROQ_API_KEY`) when it starts, not later in the middle of a job.
</details>

<details><summary><b>4. How do logs hide API keys but still show token usage?</b></summary>

Two layers: (1) fields **named** like secrets (`*_api_key`, `password`, `authorization`) become `***`;
(2) every string is scrubbed of the **actual secret values** and of `?apiKey=` in URLs.
We don't hide by the word "token", so `prompt_tokens` stays visible for cost tracking.
</details>

<details><summary><b>5. Why is the metric labelled <code>/research/{id}</code> and not the real path?</b></summary>

Every different label value creates a new time series in Prometheus. Real ids would create endless series
(unbounded cardinality) and use more and more memory. The route template keeps the number fixed.
</details>

<details><summary><b>6. Why a multi-stage Dockerfile, and why copy <code>uv.lock</code> before the code?</b></summary>

Multi-stage: build tools stay in the builder stage; the final image only gets `.venv` and runs as a non-root user.
Copying the lock files first lets Docker **cache** the slow "install packages" layer.
Changing only our code doesn't reinstall everything.
</details>

<details><summary><b>7. Why do tests never call the real LLM?</b></summary>

Real calls are slow, cost money, need keys and network, and give different answers each time.
Mocks make tests fast, free, offline and repeatable.
</details>

**Bonus questions**

<details><summary><b>67. Why pydantic-settings for configuration?</b></summary>

All settings come from environment variables (or `.env`) into **one typed `Settings` class**. Values are converted and
validated at startup: a wrong type or an out-of-range number fails immediately (for example `max_runs_per_day` must be
≥ 0). No hard-coded keys, URLs or model names, and every variable is listed in `.env.example` with a placeholder and a
comment; a test checks that the two stay in sync.
</details>

<details><summary><b>68. Why structured JSON logs instead of normal text logs?</b></summary>

Each line is one JSON object with fixed fields (time, level, message, plus extras like `job_id` or `trace_id`). Machines
can **search and filter** it ("all errors for job X"), and log tools parse it without regexes. One shared logger, so
every module uses the same format, and `print()` is never used in app code.
</details>

<details><summary><b>69. What does your CI check, and why?</b></summary>

GitHub Actions runs on every push: **ruff** (lint and format), **mypy** (type checking) and **pytest** with mocked LLM
calls. `make check` runs the same steps locally, so problems show up before you push. Because tests need no keys or
network, CI is free and stable.
</details>

<details><summary><b>70. What's the difference between `/health` and `/metrics`?</b></summary>

**`/health`** answers "is the service up?" with a quick 200: Docker healthchecks and `depends_on` use it to start
services in the right order and restart broken ones. **`/metrics`** exposes counters and timings (requests and latency
per route) in **Prometheus** format, for dashboards and alerts over time. One is a yes/no check; the other is data to
measure.
</details>

## Phase 2

<details><summary><b>8. What is the difference between an MCP tool and an MCP resource?</b></summary>

A **tool** is an action the model chooses to call with arguments (`search_documents(query, top_k)`).
A **resource** is read-only data the client fetches by URI (`docs://list`). Tool = verb, resource = noun.
</details>

<details><summary><b>9. What is NFKC and why do we need it for Arabic PDFs?</b></summary>

A Unicode normalisation that converts look-alike variants into plain characters (K = compatibility)
and combines character pieces (C = composed). Some PDFs store Arabic **shape** characters
(presentation forms, `U+FB50–U+FEFF`) instead of real letters. They look the same but don't match in search.
NFKC maps them back to the real letters.
</details>

<details><summary><b>10. How do you detect Arabic text that was extracted backwards?</b></summary>

Normal Arabic has many words **starting** with "ال". Reversed text makes them **end** with "لا".
If those clearly outnumber the "ال" words (at least 3, and more than double), we flag the text as reversed
and reverse the Arabic lines.
</details>

<details><summary><b>11. Why don't we support scanned PDFs?</b></summary>

They only contain images, with no text layer. Reading them needs OCR, which is out of scope (DECISIONS #16).
We detect "almost no text" and raise a clear error instead of indexing empty content.
</details>

<details><summary><b>12. Why do we check Arabic quality on the raw text, before NFKC?</b></summary>

NFKC removes the presentation forms. If we measured after it, we could never see whether a PDF had that problem.
</details>

<details><summary><b>13. How did you test PDF extraction without storing PDFs or using the internet?</b></summary>

The tests **create** small PDFs with PyMuPDF at runtime (English text, empty "scanned" pages) and read them back.
The Arabic cases are tested with text strings (normal, reversed, presentation forms).
</details>

## Phase 2 (continued)

<details><summary><b>14. Why do we count chunk size in tokens and use overlap?</b></summary>

The model reads and limits **tokens**, and Arabic and English use very different characters per token.
Overlap (100 tokens) repeats the end of one chunk at the start of the next, so an idea cut at the border
is still complete in one chunk.
</details>

<details><summary><b>15. How is ingest idempotent, and how does it skip unchanged files?</b></summary>

Point ids are computed from `doc_id + chunk number` (uuid5), and a document's old points are deleted
before new ones are saved, so there are never duplicates. A fingerprint (SHA-256 of the file + model +
chunk settings) is stored. If it matches next time, the file is skipped (re-running took 1.1 s).
</details>

<details><summary><b>16. Tell me about a real bug you found with real data.</b></summary>

The WHO Arabic PDFs extracted "الإقليم" as "اإلقليم" (the font stores the lam-alef ligature in the wrong
order). Unit tests passed; only real PDFs showed it. Two alef-type letters never follow each other in Arabic,
so we fix that pattern safely (1,122 fixes in one report). Another PDF had many different swapped pairs
("يف" instead of "في" 2,207 times), which can't be fixed safely, so we detect it and reject the file.
</details>

<details><summary><b>17. How did you reduce CPU usage?</b></summary>

Measured first: ingest used 13 cores. We capped torch to 4 threads (`EMBEDDING_THREADS`): only 16% slower,
because the model is limited by memory speed more than by cores. And we skip unchanged files entirely.
</details>

<details><summary><b>18. How do you test an MCP server without the real model or a database server?</b></summary>

A fake embedder (word hashing), Qdrant's in-memory mode, and a **real MCP client session** connected
to the server in memory. That checks tool schemas, validation errors and the resource exactly as a real
client sees them. Then a manual check with the MCP Inspector against the real server.
</details>

<details><summary><b>19. Why isn't the model inside the Docker image?</b></summary>

It's 2.3 GB. Baking it in makes every image build and push huge. Mounting it as a volume keeps the image
at 1.73 GB, and the same downloaded model is reused (on your laptop, from the existing Hugging Face cache,
with `HF_HUB_OFFLINE=1` so the container never downloads).
</details>

<details><summary><b>20. Your tests all passed. What did the pre-push review still find?</b></summary>

Security (Qdrant without a password was reachable from the Wi-Fi → ports bound to 127.0.0.1), behaviour over time
(code fixes never reached already-indexed PDFs → pipeline version in the fingerprint; renamed files left duplicates
→ `--prune`), and real limits (`get_document` could return ~90,000 tokens vs Groq's ~12,000/min → page ranges with a cap).
</details>

**Bonus questions**

<details><summary><b>63. Why does docs-mcp use streamable HTTP and not stdio?</b></summary>

**stdio** means the client starts the server as a child process: fine for one local client (like the filesystem server).
**Streamable HTTP** lets docs-mcp run as **its own container**, shared by the API, the CLI, the evals and the MCP
Inspector, and the embedding model is loaded only once. It's the current MCP network transport (replacing the older
HTTP+SSE one).
</details>

<details><summary><b>64. Why bge-m3 with dense vectors and cosine distance?</b></summary>

bge-m3 is **multilingual**: one model for Arabic and English, and cross-lingual search works. It can also produce sparse
and multi-vector outputs; dense only (1024 dimensions) keeps the index simple, as the spec decides. **Cosine** compares
the direction of vectors, not their length, which is the standard for this kind of sentence embedding.
</details>

<details><summary><b>65. What does FastMCP do for you?</b></summary>

It's the official Python SDK's high-level server. A decorated function with **type hints and a docstring** becomes an
MCP tool: the JSON schema, argument validation and the description the model sees are generated from them. You write
normal Python; the protocol details are handled for you.
</details>

<details><summary><b>66. Why Qdrant and not just a NumPy array or FAISS?</b></summary>

Qdrant is a real vector **database**: it stores vectors **with metadata** (doc id, page, text), keeps data across
restarts, filters, and deletes or replaces one document's points (needed for idempotent ingest). Its **in-memory mode**
makes tests easy. With a NumPy array or FAISS you'd build all of that by hand.
</details>

## Phase 2b

<details><summary><b>21. How do you run a vector database and an MCP server on a host that allows one port and no disk?</b></summary>

Put both in one container: Qdrant listens only on 127.0.0.1 and docs-mcp on the one public port (7860). There is no persistent
disk, so the index ships as a Qdrant **snapshot** inside the image and is restored at every start (2 s). The model is baked in too,
so the container never downloads anything. Measured with HF's limits: cold start 9.1 s, RAM 1.15 GB, search ~100 ms.
</details>

<details><summary><b>22. Someone says "use ONNX, it's faster". What did you do?</b></summary>

Measured on 24 real chunks: the available ONNX export was 37% slower (its weights were stored as graph inputs, blocking
optimisations) and produced different vectors (cosine ~0.6 with the indexed ones, because of different pooling).
So we kept PyTorch and noted a correct export as an optional later optimisation.
</details>

<details><summary><b>23. Why does the order of steps in a Dockerfile matter?</b></summary>

Docker caches each step and rebuilds everything after the first changed one. Put slow, rarely-changing steps (dependencies,
a 2.3 GB model download) before often-changing ones (your code), or every code change repeats the slow steps.
</details>

<details><summary><b>24. Your planned free host turned out to be paid. What did you do?</b></summary>

The spike found it early: creating the Hugging Face Docker Space returned `402 Payment Required` (PRO needed). Cloud Run
works with the same container but needs a card. With a "free tools only" rule, we split the demo: a free static page
(example reports, results, GIF) is the public face, the live system runs locally with docker compose, and for live demos a
free Cloudflare quick tunnel gives a temporary public link. The reason: the model alone needs ~1.2 GB RAM, more than free
no-card hosts give (~512 MB).
</details>

**Bonus questions**

<details><summary><b>71. Containers usually run one process. How do you run two reliably in one?</b></summary>

`entrypoint.sh` starts **Qdrant in the background**, then polls its `/readyz` endpoint for up to 120 s. If Qdrant exits
or never becomes ready, it prints Qdrant's last log lines and **exits with an error**, so the host sees a failed start
instead of a half-working container. Only then does it start docs-mcp in the foreground. It's a deliberate trade-off for
a host with one port and no disk; with docker compose, each service gets its own container.
</details>

<details><summary><b>72. What is a cold start, and why did you measure it?</b></summary>

Free hosts put an idle container to sleep. The **first request after that** waits for the whole container to start
(Qdrant, snapshot restore, loading the model): 9.1 s measured. It decides whether a demo feels broken ("nothing
happens") or just slow, and whether a visitor needs a "waking up" message.
</details>

<details><summary><b>73. Why ship a Qdrant snapshot instead of running ingest when the container starts?</b></summary>

Ingest means **re-embedding every PDF** with bge-m3 at each start: minutes of CPU on a small free machine. The snapshot
holds the already-computed vectors (230 chunks, 14 MB), restores in about 2 s, and gives **exactly the same index**
that was tested locally. `prepare.sh` creates it from the local Qdrant and deletes the temporary server-side copy.
</details>

<details><summary><b>74. How did you check the demo container really works as an MCP server?</b></summary>

`deploy/demo/smoke_test.py` connects as a **real MCP client** over streamable HTTP (to `localhost:7860/mcp` or the public
tunnel URL), runs English **and Arabic** searches and times them. That tests the whole path a real client uses:
transport, tool schemas, Qdrant and the model. A private endpoint's token is read from an environment variable and
never printed.
</details>

## Phase 3: agents and MCP tools

<details><summary><b>25. How do your CrewAI agents use MCP tools, and why the crewai-tools adapter instead of CrewAI's built-in MCP support?</b></summary>

`MCPServerAdapter` (crewai-tools) opens a session to each MCP server and turns its tools into CrewAI tools. We measured both
ways (DECISIONS #61): with an open session a docs-mcp search took **75 ms** vs **202 ms** when the built-in way opened a new
connection per call, and the filesystem server took **2 ms** vs **827 ms** (the built-in way started `npx` on every call).
Connections are opened **once per job** (#62): ~1 s per job, no sharing between threads, and a restarted server is simply
picked up by the next job.
</details>

<details><summary><b>26. The model invented sources. How did you stop invented evidence from reaching the report?</b></summary>

In the spike the model cited a Reuters URL although no web search had run, and figures that appeared in no tool result (#70).
So the code doesn't trust the model: every evidence **snippet must appear in a real recorded tool result** (verbatim, pieces
in order, later with a small typo tolerance). Anything else is dropped and logged. If a sub-question ends with no evidence,
the report says so instead of inventing. It's a rule enforced in Python, not a prompt instruction the model may ignore.
</details>

<details><summary><b>27. Why plain-Python orchestration around the crews instead of one big crew or a CrewAI Flow?</b></summary>

Some steps must be **deterministic checks between agents**: the evidence check after the Researcher, the citation check
after the Writer, and at most one revision loop (#72). In plain Python they're ordinary functions: easy to read, test and
log. The main crew's `process` comes from one factory, so switching to hierarchical for Phase 6 was a one-line change.
</details>

<details><summary><b>28. You're on a free tier with 8K tokens per minute. How do you keep a run from failing on rate limits?</b></summary>

- **Client-side pacing** (#79–80): a hook before every LLM call estimates its tokens and waits until it fits the
  60-second window (90 % of the budget).
- **Small prompts**: `CompactTool` shows the model only required arguments and trims tool results (#68), because the whole
  history is resent on every call.
- **Capped retry waits** (#81, #83): when Groq says "try again in 10 min" because the *daily* limit is reached, we fail with
  a clear message instead of hanging.
- **Fixed run sizes** (#73): quick = 3 sub-questions × 2 tool calls, ≈ 50K tokens.
</details>

<details><summary><b>29. The Researcher answers in labelled plain text, not JSON. Why?</b></summary>

With tools **and** a JSON schema in the prompt, gpt-oss on Groq sometimes "answered" by calling a tool named `json` that
doesn't exist; Groq rejected the request and the whole crew failed (#75). Labelled blocks (`source:`, `claim:`, `snippet:`)
are easy for the model and easy to parse; JSON is still accepted. Lesson: choose output formats the model handles
reliably, and validate in code (Pydantic) afterwards.
</details>

**Bonus questions**

<details><summary><b>60. CrewAI reported 198K tokens for a run that could only have used about 40K. What happened?</b></summary>

CrewAI sums each agent's *cumulative* LLM usage. One LLM object was shared by 4 agents and 3 crews, so the same calls
were counted many times. Groq's 8K/min limit made the number impossible: at most about 40K in that 293-second run.
The fix: read usage **once per run from the LLM itself** (`get_token_usage_summary()`, #77). Lesson: sanity-check
metrics against physical limits.
</details>

<details><summary><b>61. Does Arabic research work when most of your documents are English?</b></summary>

Yes. bge-m3 is **multilingual**: an Arabic query and an English passage with the same meaning land close together in
vector space. In the Arabic exit check (#84), Arabic queries found evidence in an **English** IRENA PDF, and the report
was written in Arabic, right to left, with `[n]` citations and an Arabic references heading.
</details>

<details><summary><b>62. Why did you switch from Llama 3.3 70B to gpt-oss-120b?</b></summary>

Groq retired Llama 3.3 70B (`model_not_found`). Of the models left on the free tier, gpt-oss-120b was the only one
whose **tool calls worked**; Qwen produced a malformed tool call (#67). The judge stayed a different model family
(Gemini) to avoid self-grading bias.
</details>

## Phase 4: API, SSE and frontend

<details><summary><b>30. Why Server-Sent Events for live progress instead of WebSockets or polling?</b></summary>

Progress only flows **one way** (server → browser). SSE is plain HTTP, works through proxies, and the browser reconnects by
itself. With `id: <seq>` on each event, a reconnecting client sends `Last-Event-ID` and continues where it stopped (#85).
WebSockets add two-way complexity we don't need; client polling adds delay and wasted requests.
A keep-alive ping every 15 s stops proxies and tunnels from closing the connection while an agent is "thinking".
</details>

<details><summary><b>31. Where do jobs and progress events live, and why not Redis/Celery?</b></summary>

In **SQLite** (spec: no Redis/Celery in v1): a `jobs` table and an `events` table with an autoincrement `seq`, in WAL mode
so readers don't block the writer. A background thread runs the crew and writes events; the SSE endpoint reads new events
every 0.5 s. One machine and one job at a time don't need a message broker. Redis is the upgrade path for several API
servers.
</details>

<details><summary><b>32. Why does the API run only one research job at a time?</b></summary>

All runs share Groq's 8K tokens/min, and the token pacer is per process (#86). Two parallel runs would only slow each other
down or both hit 429s. So a `ThreadPoolExecutor` with one worker runs jobs in order; later jobs wait as `queued`.
Why a thread and not `async`: CrewAI runs blocking code; in a thread it stays off the event loop, so GET and SSE requests
are still answered while a run is going.
</details>

<details><summary><b>33. How do you make sure a job can't end up both "completed" and "failed" (or stuck "running")?</b></summary>

Endings are **conditional updates**: `... WHERE status = 'running'`, saved in the **same transaction** as the final
`job_completed`/`job_failed` event (#87). Whichever happens first (the run finishing, or the timeout) wins; the other
changes nothing. The timeout (15 min + grace) is checked when a job is read, so even a crashed worker can't leave a job
"running" forever. Known provider errors (daily limit, rate limit, rejected key, timeout) become one readable sentence
saying what to do (#88); the full error stays in the log.
</details>

<details><summary><b>34. How does the frontend show Arabic reports correctly, and safely?</b></summary>

The report is Markdown, rendered with `st.markdown` **with raw HTML escaped**, so a model can't inject HTML or scripts
(#89). Arabic reports go in a container whose CSS class sets `direction: rtl` and right-aligned lists; citations stay as
`[n]`. The direction comes from the report's `language` field, not from guessing per paragraph. The frontend only talks
to the API over HTTP and never runs agents itself: a thin client.
</details>

**Bonus questions**

<details><summary><b>50. What happens if the browser tab closes in the middle of a run?</b></summary>

Nothing bad: the job runs on the server, not in the browser. Its events are stored in SQLite, so reopening the job
replays the progress from the first event and continues live.
</details>

<details><summary><b>51. How would you scale this to many users?</b></summary>

Postgres or Redis for jobs and events, a worker queue with several workers, several API replicas behind a load
balancer, a paid LLM tier with one shared rate limiter, and authentication with per-user limits (accounts are a v1
non-goal).
</details>

<details><summary><b>52. Why return a job id instead of waiting for the report in the POST request?</b></summary>

A run takes 7–14 minutes, longer than HTTP clients, proxies and tunnels wait. Returning a job id at once and
streaming progress over SSE is the standard pattern for long tasks; `GET /research/{id}` gives the result later.
</details>

## Phase 5: Langfuse tracing

<details><summary><b>35. What does one trace of a research run look like, and how do CrewAI and the LLM calls get into it?</b></summary>

One run = one trace: `traced_run` opens a root span, and every span created inside it joins the same trace (OpenTelemetry
keeps the "current span" in context). OpenInference's `CrewAIInstrumentor` adds spans per crew, agent task and tool call;
`LiteLLMInstrumentor` adds one per LLM call, with tokens. The exit check (#97) had the root + **45 observations** (3 crews,
8 agent tasks, 18 LLM calls, tool spans). Tags on every span: `depth:`, `model:`, `process:`, `version:`, plus the job id.
</details>

<details><summary><b>36. Why OpenTelemetry/OpenInference instead of Langfuse decorators everywhere?</b></summary>

OpenTelemetry is the vendor-neutral standard; OpenInference adds conventions for LLM apps (prompt, tokens, tool call).
The instrumentors understand CrewAI and LiteLLM, so there are no manual spans in the code, and the backend could be swapped
(Phoenix, Jaeger) without touching app code. Costs: less control over span names, and dependence on the instrumentors
keeping up with CrewAI (a CrewAI tool event didn't always fire, so our own progress events don't rely on it, #71).
</details>

<details><summary><b>37. Tracing is a side concern. How do you make sure it can never break a run?</b></summary>

Without both Langfuse keys `setup_tracing` does nothing (not even the imports). With keys, an `auth_check` only **warns**
if Langfuse is down; the run continues untraced. Setup happens once per process, behind a lock. `flush_tracing()` at the
end of the CLI and evals sends the last batch before a short-lived process exits. A log filter adds `trace_id` to every log
line during a run, so logs and traces can be joined.
</details>

<details><summary><b>38. Why self-host Langfuse, and what does it take?</b></summary>

Free, no usage caps, prompts and documents stay on your machine (#60). It's six services (#90): web (UI + API), worker,
Postgres (users, projects), **ClickHouse** (an analytics database for the huge trace tables), Redis (queues), MinIO
(S3-compatible storage). They run in a separate compose **profile**, so the main stack stays light. `make langfuse-env`
generates the secrets without printing them. Trade-off: you operate it yourself, and upgrades can change things (Langfuse 4
broke the short `/trace/<id>` link, #119).
</details>

<details><summary><b>39. How do the evals connect to the traces?</b></summary>

The 26 questions are uploaded as a **Langfuse dataset**, and after each eval run the scores (`citation_coverage`,
`faithfulness`, `completeness`, `tool_success_rate`) are attached to that run's trace with `create_score` (#103). Sort
traces by score, open the worst one, and see which agent, tool call or LLM output went wrong. Honest limit: runs aren't
formally linked to dataset items as "dataset runs" (an SDK limit).
</details>

**Bonus questions**

<details><summary><b>53. Trace vs span vs observation: what's the difference?</b></summary>

A **trace** is one request end to end. **Spans** are timed steps inside it, nested as a tree (crew → agent task →
LLM call). Langfuse calls each node an **observation** and types it: span, generation (an LLM call, with tokens and
cost) or event.
</details>

<details><summary><b>54. What would you alert on in production?</b></summary>

Error-level traces, p95 latency, cost per run, tool failure rate, provider 429s, and a drop in eval scores on a fixed
set of questions after a prompt or model change.
</details>

## Phase 6: evaluation

<details><summary><b>40. How do you measure whether a research report is any good?</b></summary>

- **Citation coverage** (automatic): share of claims with a valid `[n]` citation. It proves a source is *attached*, not
  that it *supports* the claim.
- **Faithfulness 1–5** (LLM judge): each claim checked against its cited evidence.
- **Completeness 1–5** (LLM judge): every sub-question answered; computed from per-aspect verdicts (#102).
- **Operational**: tool success rate, tool calls per run, latency p50/p95, tokens and cost.

Each metric alone can be gamed (fully cited but unfaithful), so they're read together.
</details>

<details><summary><b>41. Why is the judge a different model, and what are the limits of LLM-as-judge?</b></summary>

Generator: Groq gpt-oss-120b; judge: `gemini/gemini-3.5-flash-lite` (#98, #101). A model tends to rate its own output
kindly (self-preference bias). Limits: the judge can be inconsistent, depends on its prompt, and only sees the evidence,
not the truth. Mitigations: claim-by-claim judging against the cited snippet, a fixed rubric, deterministic metrics next to
the judge, spot-checks. Next step: a few human-labelled reports to measure judge agreement.
</details>

<details><summary><b>42. With free-tier limits, how did you make a 52-run eval actually finish?</b></summary>

~4 quick reports fit in Groq's 200K tokens/day, so 26 questions × 2 configs ≈ 2 weeks. The runner **paces** calls (counting
tool definitions too, then correcting with real usage, #106), is **resumable** (one file per finished run; it stops at the
daily limit with exit code 3 and continues the next day), allows **one eval at a time** (a lock; exit code 4, #107), and
runs nightly from **cron** (`make eval-daily`, #109).
</details>

<details><summary><b>43. Completeness scores were low. How did you find the cause, and what did you change?</b></summary>

The traces showed the Researcher producing **stitched or paraphrased "quotes"**, which the verbatim check rightly dropped, so
sub-questions ended with no evidence. Fixes: the prompt asks for one continuous copied passage (no totals or conclusions),
and a **typo-tolerant match** accepts real quotes with tiny differences (≥ 40 chars, ~95 % similar, ≤ 2 edits) but
**numbers must match exactly** and a **negation change is never accepted**. A "keep the longest real piece" idea was tried
and reverted: on real data it rescued a useless table heading. Then tuning was stopped, because each round costs a day of
quota (#114–115).
</details>

<details><summary><b>44. You compare sequential and hierarchical processes. How did you decide it was worth running, and what did you see?</b></summary>

Sequential = fixed order of agents; hierarchical = a manager agent delegates (more flexible, more tokens, less
predictable). Before spending ~2 weeks of quota, a **go/no-go pilot** on q01–q03 checked hierarchical produces valid
reports: **3 of 3**, so GO (#116). Finding: the hierarchical Writer wrote "no evidence" for 3 of 6 sections that did have
evidence: handoffs through the manager lose context, and results vary much more (q01: 0 % coverage; q02–q03: 100 %). With
26 questions per config, the result shows a direction, not a statistically strong conclusion.
</details>

**Bonus questions**

<details><summary><b>55. Why must numbers match exactly in the typo-tolerant quote match?</b></summary>

In a research claim a changed number *is* a different claim: 176 MW vs 1,760 MW is one character apart. Small typos in
words are tolerated; digits and negations are not, because they change the meaning.
</details>

<details><summary><b>56. Why do the tests set `LITELLM_LOCAL_MODEL_COST_MAP=True`?</b></summary>

LiteLLM downloads its model price table from the internet when imported. When that table changed (gpt-oss-120b went
from $0.15/$0.60 to $0.33/$0.71 per M tokens), the cost tests broke. The setting makes LiteLLM use its bundled table:
tests stay repeatable and offline.
</details>

<details><summary><b>57. How would you run this eval faster with a budget?</b></summary>

A paid tier (higher token limits), runs in parallel with one shared rate limiter, a cache for judge verdicts and web
search results, and a smaller fixed "smoke" set for every change with the full set only before releases.
</details>

<details><summary><b>79. The model sometimes "answers" by calling a tool that doesn't exist. How does `RecoveringLLM` handle that?</b></summary>

gpt-oss sometimes answers a structured step by calling a tool that wasn't offered (`json`, `report`). Groq rejects it with
`tool_use_failed`, but the error contains the attempted call, and its arguments often hold a valid answer (in the
hierarchical pilot: a complete `FindingSet`). `RecoveringLLM` returns those arguments as the answer, and CrewAI then
**validates them against the task's Pydantic output model**, so nothing unchecked gets through. Calls to *offered* tools
and every other error are re-raised. It fixed the Writer in sequential runs and the Analyst in hierarchical runs (#104).
</details>

<details><summary><b>80. How is completeness calculated, and why not just ask the judge for a 1–5 score?</b></summary>

The judge answers **yes / partly / no** for each expected aspect of the question, and completeness is computed:
`1 + 4 × (yes + ½ partly) / number of aspects`. All covered = 5, nothing = 1. In the first real test the judge marked 2 of
3 aspects covered and still gave an overall 2: narrow yes/no questions are more reliable than one overall number. The
judge's own overall score is still stored as `judge_score` for comparison (#102).
</details>

<details><summary><b>81. Why does the eval runner use different exit codes?</b></summary>

So scripts and cron can tell *why* it stopped without reading logs: **0** = all runs done, **3** = stopped at Groq's
daily limit (normal: continue tomorrow), **4** = another eval is already running, anything else = a real error. The daily
script calls the runner directly, not through `make`, because make turns every failure into exit code 2 and the reason
would be lost (#109).
</details>

## Phase 7: deployment and demo

<details><summary><b>45. Your live demo has no login. How do you stop strangers from using up your API keys?</b></summary>

A **global** `MAX_RUNS_PER_DAY` over a **rolling 24 hours** (#117): without accounts you can't reliably tell users apart.
When it's reached, the API returns **429** with **`Retry-After`** (when the oldest counted run turns 24 h old), and the UI
shows pre-generated example reports instead. The check is race-safe: `BEGIN IMMEDIATE` takes SQLite's write lock before
counting (tested with 8 threads at once). `make ui-tunnel` refuses to start without a limit, and only the UI goes through
the tunnel.
</details>

<details><summary><b>46. Why a static page plus a Cloudflare quick tunnel instead of cloud hosting?</b></summary>

Free tools only, no card (#48–50). The **static page** (GitHub Pages) is always online and makes no API calls: diagrams,
example reports, results, screenshot. The **quick tunnel** gives a temporary live demo from your own machine: `cloudflared`
opens an *outgoing* connection, so no router port is opened and your IP stays hidden; the random link dies when you stop
it. Trade-off: the live demo only works while your laptop runs it.
</details>

<details><summary><b>47. The tunnel kept dropping on your network. How did you debug it?</b></summary>

The log repeated `failed to accept QUIC stream: timeout: no recent network activity` every ~10 s. cloudflared uses **QUIC
over UDP** by default, and home Wi-Fi/routers often drop UDP. Its pre-check said TCP works, so `--protocol http2` (TCP)
fixed it: one connection, no errors. Verified with HTTP 200, a **WebSocket handshake (101) through the tunnel** (Streamlit
draws the page over a WebSocket), and a real-time screenshot. A quick headless screenshot was blank even *locally*, which
showed the screenshot method was the problem, not the tunnel.
</details>

<details><summary><b>48. How is the static page built and kept in sync with the project?</b></summary>

`scripts/build_site.py` builds `site/index.html` from files already in the repo (README diagrams, `examples/*.json`,
`evals/results.md`, `docs/assets/`), so nothing is copied by hand. The output is git-ignored; **GitHub Actions** builds and
deploys it on every push to `main` (Pages must be set to "Source: GitHub Actions" once). All text is escaped, Arabic gets
`dir="rtl"`, unknown placeholders raise an error, and Mermaid (pinned version, from a CDN) runs with
`securityLevel: "strict"` (#118).
</details>

<details><summary><b>49. Your API's trace links stopped working. What happened, and what's the lesson?</b></summary>

Langfuse 4 answers the short `/trace/<id>` link with "Trace not found"; the link must name the project:
`/project/<id>/traces/<trace_id>` (#119). It was found by **using the output** while taking the README screenshot, not by
tests: the tests checked the format the code was written for. Lesson: unit tests prove the code matches your assumptions;
an end-to-end check against the real service catches wrong assumptions (the same happened with LiteLLM's online price
table changing).
</details>

**Bonus questions**

<details><summary><b>58. Why SQLite and not Redis for the daily run limit?</b></summary>

The spec keeps v1 on SQLite, there is one API process, and the jobs are already in SQLite: counting the last 24 hours
of jobs is one query. `BEGIN IMMEDIATE` makes count-and-insert atomic. Redis would be the choice with several API
servers.
</details>

<details><summary><b>59. Why does `Retry-After` point to when the *oldest* counted run expires?</b></summary>

The window is rolling: a slot opens only when a counted run becomes 24 hours old. With a limit of 4, the answer is the
creation time of the 4th-newest job + 24 h, so the client is told the earliest moment a new run will be accepted.
</details>

<details><summary><b>75. When the run limit is reached, why does the UI show example reports instead of just an error?</b></summary>

A visitor who hits a 429 would otherwise see nothing of what the system does. The UI catches the limit, says when to
try again, and shows real reports the system produced earlier, in tabs ("English example" / "Arabic example", the
Arabic one right to left). They're loaded from `examples/*.json` through the same `Report` model and Markdown renderer
as live reports, English first, and a broken file is skipped instead of breaking the page. Graceful degradation: the
demo still demonstrates something when the expensive part is unavailable.
</details>

<details><summary><b>76. What does loading Mermaid from a CDN cost you?</b></summary>

Gains: no Node build step, no bundled JavaScript in the repo, and the diagrams stay as text in the README (one source for
GitHub and the page). Costs: the page depends on jsDelivr being reachable, a third-party script runs on your page, and
the diagrams appear a moment after the page loads. Mitigations: an **exact pinned version** (11.17.2, not "latest"),
`securityLevel: "strict"`, and if the CDN fails the reader still sees the diagram's source text (#118).
</details>

<details><summary><b>77. Your Docker build failed with an npm `ETIMEDOUT`. How did you find the cause?</b></summary>

The api image installs the filesystem MCP server with npm, and that step kept timing out. Instead of guessing, the same
`npm install` was repeated in a container on the bridge network, on the host network, and on the host itself: it failed
and succeeded **at random in all three**. So it wasn't Docker's network setup but a flaky connection to the registry.
The fix was simply to retry: Docker's build cache keeps the finished layers, so each retry only repeats the failing
step, and the third attempt passed. No Dockerfile change, no workaround committed.
</details>

<details><summary><b>78. How did you make sure screenshots and demo assets don't leak private data?</b></summary>

Everything in `docs/assets/` ends up on a public page, and published files can be cached even after deletion. So every
image was **looked at before committing**: the Langfuse screenshot was cropped and checked for emails and keys, and a
screenshot that turned out to show a private form was not used at all. The same rule covers the GIF: its frames are
checked before it's added.
</details>
