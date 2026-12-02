# Synthetic retrieval evaluation

15 hand-authored synthetic development examples; not a held-out benchmark, not production results. Hybrid uses curated entity/topic metadata, graph expansion, and current-version filtering. This comparison measures the full pipeline, not the isolated value of graph topology.

Hit@k = answerable questions with at least one labeled relevant current section in top k / all answerable questions. Unanswerable items excluded from retrieval denominator and scored separately.

| Mode | k | Hits | Hit rate | Correct abstentions |
|---|---:|---:|---:|---:|
| vector | 1 | 5/10 | 50% | 5/5 |
| hybrid | 1 | 10/10 | 100% | 5/5 |
| vector | 3 | 7/10 | 70% | 5/5 |
| hybrid | 3 | 10/10 | 100% | 5/5 |
