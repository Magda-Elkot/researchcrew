# Example reports

Two reports produced by the real system, unedited: the same research question in English and in
Arabic, both answered from the indexed PDF library. Each comes as the Markdown report and the full
JSON result (plan, evidence with exact quotes, findings, review, tokens, cost, latency).

| | English | Arabic |
|---|---|---|
| Question | *What is driving renewable energy deployment in the GCC countries?* | *ما الذي يدفع نشر الطاقة المتجددة في دول مجلس التعاون الخليجي؟* |
| Report | [en-gcc-renewable-drivers.md](en-gcc-renewable-drivers.md) | [ar-gcc-renewable-drivers.md](ar-gcc-renewable-drivers.md) |
| Full result | [en-gcc-renewable-drivers.json](en-gcc-renewable-drivers.json) | [ar-gcc-renewable-drivers.json](ar-gcc-renewable-drivers.json) |
| Generated | 2026-11-15 | 2026-11-16 |
| Citations | 7, every section answered | 4, one sub-question without evidence |
| Review | 1 revision requested by the Reviewer | approved first time |
| Tokens / cost / time | 52.4K / $0.012 / 12 min | 53.0K / $0.011 / 7 min |

Both: `quick` depth (3 sub-questions, 2 tool calls each), sequential process, Groq
`gpt-oss-120b`, 6 tool calls, 1 evidence item dropped by the quote check.

## What they show

- **Same language in, same language out.** The Arabic question gets an Arabic plan, Arabic
  sub-questions and an Arabic report, wrapped in `<div dir="rtl">` so it reads right to left;
  citation markers stay `[n]`.
- **Cross-lingual retrieval.** The library has no Arabic document on energy. bge-m3 maps the Arabic
  queries and the English IRENA report into the same vector space, so the Arabic report cites
  English passages.
- **No evidence, no claim.** In the Arabic run, the library search found nothing on government
  policies (sub-question 1). The report says so (*لم يتم العثور على أدلة…*) and lists `sq1` as
  unanswered instead of filling the gap from the model's memory.

## Tracing a claim to its source

Every `[n]` in a report points to a citation, which points to an evidence item in the JSON with
the exact quote the Researcher took from a tool result. For example, claim [4] of the English
report:

> Record‑breaking solar auction prices have made solar PV cost‑competitive with other energy
> technologies in the GCC [4].

`citations[3]` → `evidence_id: "sq2-e2"` → in `evidence`:

```json
{
  "id": "sq2-e2",
  "claim": "Record‑breaking solar auction prices have made solar PV cost‑competitive with other energy technologies in the GCC.",
  "snippet": "The enormous resource potential, especially for solar energy, coupled with a conducive climate for renewable energy investment, has already led to record‑breaking auction prices for solar photovoltaic (PV) and concentrated solar power, making solar PV cost‑competitive with all other energy technolog",
  "source_type": "doc",
  "source": "irena-renewable-energy-markets-gcc-2023-en"
}
```

Before the report was written, the pipeline checked in Python that this snippet appears in the
text docs-mcp returned for that document. The snippet ends mid-word because quotes are cut to
300 characters.

## Known weaknesses visible here

- The References list repeats the same document once per evidence item, and shows its id rather
  than page numbers.
- The reports are short: quick mode gathers only a few facts per sub-question.
- Both runs predate the later evidence changes (stricter quoting rules, typo-tolerant match;
  DECISIONS #114–115), so their reports may differ slightly from today's output.

Sources: IRENA, *Renewable energy markets: GCC 2023* (free use with attribution); see
[data/SOURCES.md](../data/SOURCES.md).
