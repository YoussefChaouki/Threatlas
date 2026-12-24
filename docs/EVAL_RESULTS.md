# Mirador Evaluation Results

_Generated 2026-12-24T20:22:49+00:00 — mode: live LLM (gpt-6-luna), mean of 3 run(s)._

Multi-agent Mirador vs. a single-prompt baseline across 5 benchmark architectures. Coverage = fraction of the expected OWASP LLM Top 10 categories / threat surfaces found.

| Architecture | Mirador OWASP% | Baseline OWASP% | Δ OWASP | Mirador Surface% | Baseline Surface% | Δ Surface |
|---|---|---|---|---|---|---|
| `rag_basic` | 66.7 | 100.0 | -33.3 | 100.0 | 100.0 | +0.0 |
| `rag_enterprise` | 77.8 | 100.0 | -22.2 | 55.6 | 33.3 | +22.2 |
| `autonomous_agent` | 66.7 | 100.0 | -33.3 | 66.7 | 66.7 | +0.0 |
| `llm_api_service` | 88.9 | 100.0 | -11.1 | 44.4 | 33.3 | +11.1 |
| `ml_pipeline` | 66.7 | 77.8 | -11.1 | 77.8 | 44.4 | +33.3 |
| **Mean** | **73.3** | **95.6** | **-22.2** | **68.9** | **55.6** | **+13.3** |

## Checked by hand

The automatic surface score matches words, and errs both ways: "public S3 model
artifacts" counts as model extraction, while "LLM Inference and RAG Resource
Exhaustion" does not count as denial of service. The 30 answers were therefore
read again and scored on meaning.

| Architecture | Mirador | Baseline, strict | Baseline, lenient |
|---|---|---|---|
| `rag_basic` | 100.0 | 100.0 | 100.0 |
| `rag_enterprise` | 77.8 | 100.0 | 100.0 |
| `autonomous_agent` | 100.0 | 100.0 | 100.0 |
| `llm_api_service` | 88.9 | 55.6 | 100.0 |
| `ml_pipeline` | 55.6 | 22.2 | 77.8 |
| **Mean** | **84.4** | **75.6** | **95.6** |

Strict refuses an answer that names a component without saying what goes wrong
("S3 log storage"); lenient accepts it. Mirador falls between the two, so this
benchmark shows no advantage in the number of threats found.

## Limits

- arXiv refused 197 searches: the last 9 of 15 Mirador analyses ran almost
  without papers. The client called it nine times faster than allowed (fixed since).
- Only recall is scored. The baseline named all ten categories in every RAG run
  (7.4 on average, against 4.3 for Mirador) and nothing penalises it.
- Three expected threats per target: one hit or miss moves a cell by 33 points.
- The hand check was done by one reader who knew which system wrote each answer.
- The relevance of the evidence, the severity and the mitigations is not scored.

---

## Superseded — June 2026

_Generated 2026-06-11T23:38:42+00:00 — mode: live LLM._

> Do not quote these figures. They rest on one run, on the name matching
> described above, and on a baseline prompt that was not given the OWASP list.

Multi-agent Mirador vs. a single-prompt baseline across 5 benchmark architectures. Coverage = fraction of the expected OWASP LLM Top 10 categories / threat surfaces found.

| Architecture | Mirador OWASP% | Baseline OWASP% | Δ OWASP | Mirador Surface% | Baseline Surface% | Δ Surface |
|---|---|---|---|---|---|---|
| `rag_basic` | 100.0% | 100.0% |  +0.0 | 100.0% |   0.0% | +100.0 |
| `rag_enterprise` |  66.7% |  66.7% |  +0.0 |  66.7% |   0.0% | +66.7 |
| `autonomous_agent` |  66.7% | 100.0% | -33.3 | 100.0% |   0.0% | +100.0 |
| `llm_api_service` | 100.0% | 100.0% |  +0.0 | 100.0% |  66.7% | +33.3 |
| `ml_pipeline` |  66.7% | 100.0% | -33.3 |  33.3% |  66.7% | -33.3 |

### Aggregate

| Metric | Mirador | Baseline | Delta |
|---|---|---|---|
| Mean OWASP coverage |  80.0% |  93.3% | -13.3 |
| Mean surface coverage |  80.0% |  26.7% | +53.3 |
