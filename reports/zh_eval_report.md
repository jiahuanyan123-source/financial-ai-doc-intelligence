# Financial RAG Eval Report

Retriever: `source-prior`

This deterministic baseline scores whether retrieval returns the expected source lines.
It is a citation-control test, not an LLM quality claim.

## Summary

- Cases: 6
- Top-k: 2
- Answerable cases: 4
- No-answer cases: 2 (correctly empty: 1)
- Recall, term coverage and source hit use answerable cases only. Terms must occur in target-source lines.
- Average line recall@k: 87.50%
- Average expected-term coverage@k: 87.50%
- Average source document hit@k: 100.00%
- Average distractor leak rate@k: 16.67%
- Pass rate: 66.67%

## Cases

### a_liquidity: PASS

Question: 甲公司现金余额和短期债务分别是多少？

- Expected lines: 4, 5
- Line recall@k: 100.00%
- Expected-term coverage@k: 100.00%
- Source document hit@k: 100.00%
- Distractor leak rate@k: 0.00%

| Rank | Source | Line | Score | Text |
| ---: | --- | ---: | ---: | --- |
| 1 | zh/issuer_a.md | 4 | 0.38 | 甲公司现金余额为 3 亿元。 |
| 2 | zh/issuer_a.md | 5 | 0.31 | 甲公司短期债务为 5 亿元。 |

### b_liquidity: FAIL

Question: 乙公司现金余额和短期债务分别是多少？

- Expected lines: 4, 5
- Line recall@k: 50.00%
- Expected-term coverage@k: 50.00%
- Source document hit@k: 100.00%
- Distractor leak rate@k: 50.00%

| Rank | Source | Line | Score | Text |
| ---: | --- | ---: | ---: | --- |
| 1 | zh/issuer_b.md | 4 | 0.38 | 乙公司现金余额为 8 亿元。 |
| 2 | zh/issuer_a.md | 4 | 0.31 | 甲公司现金余额为 3 亿元。 |

### a_guarantee: PASS

Question: 甲公司的对外担保给了谁？

- Expected lines: 7
- Line recall@k: 100.00%
- Expected-term coverage@k: 100.00%
- Source document hit@k: 100.00%
- Distractor leak rate@k: 0.00%

| Rank | Source | Line | Score | Text |
| ---: | --- | ---: | ---: | --- |
| 1 | zh/issuer_a.md | 7 | 0.50 | 甲公司为子公司提供对外担保，余额为 1 亿元。 |
| 2 | zh/issuer_a.md | 1 | 0.20 | # 虚构甲公司（合成示例） |

### b_grant: PASS

Question: 乙公司本期收到多少政府补助？

- Expected lines: 7
- Line recall@k: 100.00%
- Expected-term coverage@k: 100.00%
- Source document hit@k: 100.00%
- Distractor leak rate@k: 0.00%

| Rank | Source | Line | Score | Text |
| ---: | --- | ---: | ---: | --- |
| 1 | zh/issuer_b.md | 7 | 0.75 | 乙公司本期收到政府补助 600 万元。 |
| 2 | zh/issuer_b.md | 1 | 0.17 | # 虚构乙公司（合成示例） |

### missing_both: PASS

Question: 审计机构名称是什么？

- Expected lines: none; expect no retrieved evidence
- Line recall@k: n/a
- Expected-term coverage@k: n/a
- Source document hit@k: n/a
- Distractor leak rate@k: 0.00%

| Rank | Source | Line | Score | Text |
| ---: | --- | ---: | ---: | --- |

### missing_target_only: FAIL

Question: 甲公司本期收到多少政府补助？

- Expected lines: none; expect no retrieved evidence
- Line recall@k: n/a
- Expected-term coverage@k: n/a
- Source document hit@k: n/a
- Distractor leak rate@k: 50.00%

| Rank | Source | Line | Score | Text |
| ---: | --- | ---: | ---: | --- |
| 1 | zh/issuer_b.md | 7 | 0.67 | 乙公司本期收到政府补助 600 万元。 |
| 2 | zh/issuer_a.md | 1 | 0.17 | # 虚构甲公司（合成示例） |

## Limitations

- This v0 uses token overlap with one-line neighbor expansion, not embeddings.
- The sample documents are synthetic and public-safe.
- Passing this eval does not prove answer quality; it only checks retrieval of expected evidence lines.
