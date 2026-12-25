# Learning notes: ResearchCrew

Simple explanations of what we have built so far. Read them in order.

| # | File | What you learn | Time |
|---|---|---|---|
| 0 | [00-study-plan.md](00-study-plan.md) | **Start here:** 9 study sessions: what to read, which code holds the logic, hands-on commands, official docs | ~9 h total |
| 1 | [01-big-picture.md](01-big-picture.md) | What the project is and how the parts fit together | 5 min |
| 2 | [02-phase-1-foundation.md](02-phase-1-foundation.md) | Phase 1: tools, config, logging, data models, API, Docker, CI | 20 min |
| 3 | [03-phase-2-docs-mcp.md](03-phase-2-docs-mcp.md) | Phase 2: MCP server, PDF extraction, NFKC, Arabic fixes, chunking, embeddings, Qdrant, ingest, Docker | 30 min |
| 3b | [03b-phase-2b-hosting.md](03b-phase-2b-hosting.md) | Phase 2b: can it be hosted for free? One container, snapshot, cold start, ONNX test, free-only decision | 10 min |
| 4 | [04-glossary.md](04-glossary.md) | Short definitions of every new word | look up as needed |
| 5 | [05-commands.md](05-commands.md) | Every command we used, and what it does | look up as needed |
| 6 | [06-interview-questions.md](06-interview-questions.md) | 74 interview-style questions with answers, Phases 1–7 (with bonus questions) | 70 min |
| 7 | [07-free-live-demo-guide.md](07-free-live-demo-guide.md) | **How-to (optional, free):** a temporary public link to the demo with a Cloudflare quick tunnel | 15 min |

**Tip:** in VS Code, open a file and press `Ctrl+Shift+V` to see it formatted.

## Where we are (2026-12-25)

```
Phase 1  Foundation ............ DONE
Phase 2  docs-mcp server ....... DONE
Phase 2b hosting test .......... DONE (free tools only: static page + local live + optional tunnel)
Phase 3  CrewAI agents ......... DONE
Phase 4  API + frontend ........ DONE
Phase 5  Langfuse tracing ...... DONE
Phase 6  Evaluation ............ code DONE; full eval running nightly (4 of 52 runs)
Phase 7  Deployment + README ... DONE except the demo GIF (demo page: https://magda-elkot.github.io/researchcrew/)
```

Phases 3–7 have no long note of their own yet: their questions are in
[06-interview-questions.md](06-interview-questions.md), and the reasons behind each choice are in `DECISIONS.md`.

These notes are updated as we finish more steps.
