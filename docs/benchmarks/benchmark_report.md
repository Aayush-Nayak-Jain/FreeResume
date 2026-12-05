# AI Resume Intelligence Platform — Benchmark Report (Phase 11)

> Synthetic labeled benchmark (15 resume/JD pairs, zero third-party PII) per Section 10.3.

## Summary by Provider

| Provider | Precision@K | Recall@K | Ranking Consistency | Fact Preservation | Hallucination Rate | Usable Parse Rate |
|---|---|---|---|---|---|---|
| `nlp_deterministic` | 100.00% (K=6) | 100.00% | 100.00% | 100.00% | 0.00% | 100.00% |

## Provider Detail: `nlp_deterministic`

- **Mean Score by Tier:** Strong = `77.82`, Medium = `54.76`, Weak = `37.77`
- **Parsing Quality:** Section Accuracy = `100.00%`, Skill Precision = `96.15%`, Skill Recall = `100.00%`

| ID | Target Role | Expected Tier | Composite Score | Req Coverage % | Grounded |
|---|---|---|---|---|---|
| BM-01 | Senior Python Backend Engineer | Strong | 87.2 | 100.0% | Yes |
| BM-02 | Full-Stack Next.js Developer | Strong | 76.6 | 75.0% | Yes |
| BM-03 | Machine Learning Engineer (NLP/LLM) | Medium | 59.5 | 40.0% | Yes |
| BM-04 | Senior DevOps / SRE Engineer | Medium | 48.9 | 20.0% | Yes |
| BM-05 | Senior Go Microservices Architect | Weak | 37.2 | 0.0% | Yes |
| BM-06 | iOS Mobile Developer (Swift) | Weak | 37.4 | 0.0% | Yes |
| BM-07 | Data Analyst (SQL / Tableau) | Strong | 76.2 | 75.0% | Yes |
| BM-08 | Cybersecurity Analyst (SOC/SIEM) | Medium | 52.7 | 25.0% | Yes |
| BM-09 | Frontend React Engineer | Strong | 75.1 | 75.0% | Yes |
| BM-10 | Embedded C++ Systems Engineer | Weak | 37.1 | 0.0% | Yes |
| BM-11 | Cloud Database Administrator (PostgreSQL) | Strong | 76.1 | 75.0% | Yes |
| BM-12 | Android Developer (Kotlin) | Medium | 53.8 | 25.0% | Yes |
| BM-13 | Senior QA Automation Engineer | Strong | 75.7 | 75.0% | Yes |
| BM-14 | Staff Distributed Systems Engineer | Medium | 58.9 | 50.0% | Yes |
| BM-15 | Product Manager (Technical) | Weak | 39.4 | 0.0% | Yes |
