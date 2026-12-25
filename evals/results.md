# Evaluation results

Status: **in progress: 4 of 52** runs · updated 2026-12-25 12:36 UTC · generator: Groq gpt-oss-120b, quick depth · judge: `gemini/gemini-3.5-flash-lite`

Metrics (DECISIONS #98-103): citation coverage = share of report claims whose [n] markers all resolve to grounded evidence; faithfulness = judge's 1-5 per cited claim against the raw tool output, averaged; completeness = 1-5 computed from the judge's yes/partly/no per expected aspect; tool success = executed tool calls without error.

## By configuration

| Config | Runs | Citation coverage | Faithfulness (1-5) | Completeness (1-5) | Tool success | Tool calls / run | Latency p50 / p95 (s) | Cost / report | Tokens / report |
|---|---|---|---|---|---|---|---|---|---|
| sequential | 1 | 100 % | 3.71 | 3.00 | 100 % | 6.0 | 852 / 852 | $0.0214 | 54,997 |
| hierarchical | 3 | 67 % | 4.52 | 1.50 | 100 % | 5.7 | 794 / 851 | $0.0205 | 53,981 |

## By configuration and language

| Config | Runs | Citation coverage | Faithfulness (1-5) | Completeness (1-5) | Tool success | Tool calls / run | Latency p50 / p95 (s) | Cost / report | Tokens / report |
|---|---|---|---|---|---|---|---|---|---|
| sequential · en | 1 | 100 % | 3.71 | 3.00 | 100 % | 6.0 | 852 / 852 | $0.0214 | 54,997 |
| hierarchical · en | 3 | 67 % | 4.52 | 1.50 | 100 % | 5.7 | 794 / 851 | $0.0205 | 53,981 |

## Per question

| Question | Lang | sequential (cov / faith / compl) | hierarchical (cov / faith / compl) |
|---|---|---|---|
| q01 | en | - | 0 % / - / 1.0 |
| q02 | en | - | 100 % / 4.2 / 1.0 |
| q03 | en | - | 100 % / 4.9 / 2.5 |
| q10 | en | 100 % / 3.7 / 3.0 | - |
