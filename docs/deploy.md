# Deploying and showing ResearchCrew

ResearchCrew uses free tools only (no paid hosting, no card; DECISIONS #48–50). There are three
ways to run or show it:

| | What | Where it runs | Who can reach it |
|---|---|---|---|
| **A. Local stack** | The full system: UI, API, agents, docs-mcp, Qdrant (+ Langfuse) | Your machine, `docker compose` | Only you (all ports on `127.0.0.1`) |
| **B. Live demo** | The same stack, shown to someone else for a while | Your machine + a free Cloudflare quick tunnel | Anyone with the temporary link, until you stop it |
| **C. Static page** | Example reports, diagrams, eval results, screenshot, GIF | GitHub Pages (free) | Everyone, always (no API keys involved) |

C is the permanent public face of the project; B is for interviews and demos when someone should
try it live.

---

## A. Local stack

**Needs:** Docker with compose, [uv](https://docs.astral.sh/uv/), free API keys for
[Groq](https://console.groq.com) and [Tavily](https://tavily.com) (and
[Gemini](https://aistudio.google.com) only for the evaluation). About 6 GB of disk and 4 GB of RAM
(another 3–4 GB if Langfuse runs).

```bash
cp .env.example .env            # fill in GROQ_API_KEY and TAVILY_API_KEY
uv sync --all-groups
docker compose up -d qdrant
uv run ingest data/pdfs         # once, and after adding PDFs; downloads bge-m3 (~2.3 GB) the first time
make up                         # builds and starts qdrant, docs-mcp, api, frontend
```

| Service | Address | Check |
|---|---|---|
| UI (Streamlit) | http://localhost:8501 | the page opens |
| API (FastAPI) | http://localhost:8000/docs | `curl localhost:8000/health` → `{"status":"ok",...}` |
| docs-mcp | http://localhost:8001/mcp | `curl localhost:8001/health` |
| Qdrant | http://localhost:6333/dashboard | collection `documents` |
| Langfuse (optional) | http://localhost:3000 | `make langfuse-env` once, then `make langfuse-up` |

Every service has a healthcheck, so `docker compose ps` shows `(healthy)` for each. Our three
images (api, frontend, docs-mcp) run as a non-root user; Qdrant uses its official image, which
runs as root inside its container (published on `127.0.0.1` only). Ports can be changed in `.env` (`API_HOST_PORT`, `FRONTEND_HOST_PORT`,
`DOCS_MCP_HOST_PORT`, `QDRANT_HOST_PORT`, `LANGFUSE_HOST_PORT`) if one is already taken.

Stop with `make down` (the Qdrant index and the job database are kept in Docker volumes) and
`make langfuse-down`.

---

## B. Live demo through a Cloudflare quick tunnel

A quick tunnel gives the local UI a temporary public `https://…trycloudflare.com` address.
`cloudflared` opens an outgoing connection to Cloudflare, so no port is opened on your network and
your IP address stays hidden. It's free and needs no account. **Only the UI goes through the
tunnel**: the API, docs-mcp, Qdrant and Langfuse stay on `127.0.0.1`.

```
visitor's browser ──https──▶ random-words.trycloudflare.com ──tunnel──▶ your machine :8501 (UI) ──▶ api, docs-mcp, Qdrant
```

> ⚠️ **There is no login** (user accounts are a non-goal), so anyone with the link can start
> research runs, and every run uses **your** Groq and Tavily keys. The run limit below is what
> protects them. Share the link only with people you choose, and stop the tunnel when you're done.

### 1. Install `cloudflared` (once)

```bash
curl -L -o /tmp/cloudflared.deb https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-linux-amd64.deb
sudo dpkg -i /tmp/cloudflared.deb
cloudflared --version
```

### 2. Set the run limit

In `.env`:

```bash
MAX_RUNS_PER_DAY=4
```

The API then accepts at most 4 research runs per rolling 24 hours, from all visitors together
(DECISIONS #117). 4 is about what Groq's free tier allows in a day anyway (200K tokens, ~50K per
quick report). When the limit is reached, `POST /research` answers `429` with `Retry-After`, and
the UI shows the pre-generated English and Arabic reports from `examples/` instead of starting a
run. Jobs created in the last 24 hours count, including your own test runs.

Restart the API so it reads the new value:

```bash
docker compose up -d api
```

### 3. Pre-flight checklist

- [ ] `make up` is running and `docker compose ps` shows every service `(healthy)`.
- [ ] One test question through http://localhost:8501 finishes with a report (this also counts
      towards the limit).
- [ ] Langfuse: either stopped (`make langfuse-down`), or fine to receive the visitors' traces.
      It is never published through the tunnel.
- [ ] Documents: the UNESCO flyer has no confirmed licence (see [data/SOURCES.md](../data/SOURCES.md)).
      If it is in your local index, reports may quote it. To leave it out of a public demo, move
      the PDF out of `data/pdfs/` and run `uv run ingest data/pdfs --prune`.
- [ ] Not running an eval at the same time: both use the same Groq quota.

### 4. Open the tunnel

```bash
make ui-tunnel
```

This target **refuses to start** unless the running `api` container has `MAX_RUNS_PER_DAY` above
0, so the limit can't be forgotten. After a few seconds `cloudflared` prints the link:

```
Your quick Tunnel has been created! Visit it at:
https://some-random-words.trycloudflare.com
```

Open it in a private browser window to check, then share it. A run takes 7–14 minutes on the
free tier, and runs are processed one at a time (a second visitor's question waits in the queue).

### 5. Stop

- **Ctrl+C** in the tunnel terminal: the link stops working immediately (and is never reused).
- Set `MAX_RUNS_PER_DAY=0` again in `.env` if you don't want a limit for your own use, then
  `docker compose up -d api`.

### If something goes wrong

| You see | Meaning | Fix |
|---|---|---|
| `Refusing to open a public tunnel` | The running api has no limit | Step 2 (set it in `.env`, then `docker compose up -d api`) |
| `cloudflared: command not found` | Not installed | Step 1 |
| The link shows error 1033 or 530 | The tunnel isn't ready yet | Wait 10–20 seconds and reload |
| `Serve tunnel error ... no recent network activity`, repeating | The connection keeps dropping (seen with QUIC/UDP) | Check the command uses `--protocol http2` (`make ui-tunnel` does) |
| The link shows a Cloudflare 502 | The UI container isn't running | `docker compose ps`; `make up` |
| The page loads but "Could not reach the API" | The api container is down or restarting | `docker compose logs api` |
| The UI shows the example reports at once | The limit is used up | Wait for `Retry-After`, or raise `MAX_RUNS_PER_DAY` |
| A run fails with "daily token limit is reached" | Groq's own 200K/day is used up (e.g. by an eval) | Try again the next day |

Tested on 2026-12-25: through the public link the UI loads and Streamlit's WebSocket connects
(handshake `101`). Not yet tested: a full research run started through the link.

`make ui-tunnel` runs `cloudflared` with `--protocol http2` (TCP). The default protocol is QUIC
(UDP), and on the home Wi-Fi it was tested on, QUIC dropped every ~10 seconds with
`failed to accept QUIC stream: timeout: no recent network activity`, while HTTP/2 stayed up with
no errors. The warnings about `ping_group_range`, the ICMP proxy and the UDP receive buffer size
are harmless for this use and can be ignored.

### Optional: share only docs-mcp

To let someone try only the custom MCP server (searching public documents, no LLM and no API
keys involved), use the single-container demo from Phase 2b instead: `make demo-run` and
`make demo-tunnel`, described in
[learning/07-free-live-demo-guide.md](../learning/07-free-live-demo-guide.md).

---

## C. Static demo page

A single page with the example reports (English and Arabic, with the quote behind every citation),
the architecture diagrams, the eval summary and, once they exist, the Langfuse screenshot and the
demo GIF. It calls no API, so it needs no keys and stays online permanently.

**How it's made:** `scripts/build_site.py` fills `site/template.html` from the repo's own files:
the Mermaid diagrams in README.md, `examples/*.json`, the status line and first table of
`evals/results.md`, and `docs/assets/demo.gif` / `docs/assets/langfuse-trace.png` if present. All
text is HTML-escaped. The diagrams are drawn in the browser by Mermaid 11.17.2 (pinned, loaded
from the jsDelivr CDN; DECISIONS #118). `site/index.html` is generated, so it isn't committed.

**Preview locally:**

```bash
make site                                # writes site/index.html
python3 -m http.server -d site 8080      # then open http://localhost:8080 (Ctrl+C stops it)
```

**Publish (one-time setup):** on GitHub, open the repository's **Settings → Pages**, and under
**Build and deployment → Source** choose **GitHub Actions**. From then on,
`.github/workflows/pages.yml` rebuilds and publishes the page on every push to `main` (also
startable by hand from the Actions tab). The page is then at https://magda-elkot.github.io/researchcrew/.

To update it: change the template, the README diagrams, the examples or the results, and push.
New eval results appear after the next push that includes `evals/results.md`.
