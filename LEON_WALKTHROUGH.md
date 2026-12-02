# Reviewer walkthrough

After the README setup, run:

```bash
python -m clinical_rag.cli walkthrough
```

For the clearest top-3 evidence comparison:

```bash
python -m clinical_rag.cli ask "What attachments are required for LP-17?" --top-k 3
```

Observed vector-only sections:
1. Current policy scope
2. Current resubmission section A4
3. Case A form attachment status

None is the policy's required-document checklist R2, so vector mode abstains.
Hybrid retrieves R2, containing the signed encounter summary and seven-day
observation log, and quotes it with a stable source ID.

For the obsolete-policy case:

```bash
python -m clinical_rag.cli ask "What documents are required for Lumen patch?" --top-k 1
```

Vector retrieves the 2025 policy, flagged current=false, but refuses to use it
as supporting evidence. Hybrid retrieves the 2026 R2 checklist. Inspect route
to see alias neighbors and REPLACED_BY/RELATED paths.

For missing evidence:

```bash
python -m clinical_rag.cli ask "What is the appeal deadline for Lumen patch?"
```

Both modes report insufficient evidence. The corpus provides no deadline.

## How I would explain it

“I used FAISS for semantic similarity and Neo4j for explicit connections between
aliases, versions, and related sections. The demo shows why a plausible match can
still be the wrong evidence. The graph helps recover the relevant current
section; the answer layer then quotes it and exposes its source. When the
documents don't support a question, it abstains. This is my independent
synthetic portfolio recreation, not my employer's system.”

The fixture evaluation is a development demonstration, not evidence of general
or production performance. See reports/evaluation.json for every result.
