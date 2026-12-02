# Clinical Document Review with Hybrid Graph-RAG

An independent portfolio recreation by Chekridhar demonstrating evidence retrieval from **fictional** clinical notes, prior authorization forms, and payer policy excerpts.

**This is not an employer's production system.** It contains no employer code, internal architecture, proprietary documents, company branding, or real patient data. All names, identifiers, products, requirements, and policies are invented. It supports document review only; it never makes medical or authorization decisions. Demo measurements are unrelated to resume or production impact.

## Five-minute review for Leon

1. Run the walkthrough below.
2. Compare **“What documents are required for Lumen patch?”** at top-1. Semantic search favors the old policy. Both modes refuse to use obsolete evidence for an answer; hybrid recovers the current checklist.
3. Ask **“What is needed for resubmission for Lumen patch?”** Inspect the alias and related-section routes.
4. Ask **“What dose should case A receive?”** Both modes abstain.
5. Inspect `reports/evaluation.md`, the per-question `reports/evaluation.json`, and `tests/test_review.py`.

No paid API key or LLM is required. MiniLM embeddings run on CPU; answers are exact source excerpts. The first run downloads a public model. No external LLM integration is included.

## Quickstart — verified native path

Use Python **3.12**, Java **21**, Bash, curl, and tar. On Windows, use WSL2. Installation and the initial model download need internet access.

Terminal 1 — start the dedicated local Neo4j Community database:

```bash
cd clinical-graph-rag
bash scripts/neo4j-local.sh
```

Wait for **Started**. The script downloads Neo4j 5.26.0 into `.runtime/` and runs it in the foreground on localhost. Keep it running. Stop with Ctrl+C. Use a dedicated instance; ingestion replaces only nodes in the `clinical-graph-rag-v1` namespace.

Terminal 2 — install, ingest, and compare:

```bash
cd clinical-graph-rag
python3 -m venv .venv
source .venv/bin/activate
python -m pip install torch==2.5.1 --index-url https://download.pytorch.org/whl/cpu
python -m pip install -r requirements.txt
python -m clinical_rag.cli ingest
python -m clinical_rag.cli walkthrough
python -m clinical_rag.cli ask "What documents are required for Lumen patch?" --top-k 1
```

`ask` defaults to comparing both modes. Select one explicitly:

```bash
python -m clinical_rag.cli ask "What findings are recorded for case A?" --mode hybrid --top-k 3
```

The CPU wheel command targets Linux/Windows. macOS users can install regular torch 2.5.1; macOS was not verified. `requirements-lock.txt` captures the exact Linux environment. For exact recreation, install the CPU wheel first, then that lock file instead of `requirements.txt`.

### Docker alternative

If Docker Compose is available, use this **instead of** the native Neo4j terminal:

```bash
docker compose up -d --wait
```

Then run the same Python commands. Stop with `docker compose down`. The volume preserves the graph. **Compose was not executed in the build environment** because Docker was unavailable; all integration checks used native Neo4j.

Default credentials: `neo4j` / `portfolio-demo-only`, for this localhost-only synthetic demo. Optional settings: `NEO4J_URI`, `NEO4J_USER`, `NEO4J_PASSWORD`, `NEO4J_DATABASE`. Do not point it at an existing production database.

## Review API

```bash
python -m uvicorn clinical_rag.api:app --host 127.0.0.1 --port 8000
```

Open http://127.0.0.1:8000/docs for the interactive FastAPI screen, or:

```bash
curl -s http://127.0.0.1:8000/ask \
  -H 'Content-Type: application/json' \
  -d '{"question":"What documents are required for Lumen patch?","mode":"hybrid","top_k":1}'
```

The Pydantic response contains `status`, `answer`, `citations`, and `evidence`. Evidence includes exact excerpts, stable source IDs, versions, current/obsolete flags, cosine similarities, graph routes, and whether each excerpt supports the answer. A retrieved passage is not automatically supporting evidence. `score` is the original FAISS cosine similarity, **not** a fused graph score.

## Supported questions and abstention

This is a narrow deterministic evidence-only mode, not unrestricted question answering. Case and final punctuation are ignored.

| Question pattern | Example entity |
|---|---|
| What documents are required for …? | Lumen patch, LP-17, Cedar sleeve |
| What attachments are required for …? | LP-17 |
| What paperwork is needed for …? | Lumen patch |
| What is needed for resubmission for …? | Lumen patch |
| What documents are needed for resubmission for …? | Cedar sleeve |
| What attachments are recorded for …? | case A, case B |
| What documents are attached for …? | case A |
| What findings are recorded for …? | case A, case B |
| What does the note record for …? | case B |

Unknown entities, unsupported wording, missing entity/field combinations, multi-part questions, doses, absent deadlines, and decision requests return `insufficient_evidence`. This grammar avoids pretending similarity proves an answer. It can reject legitimate paraphrases: an explicit demo limitation.

For a supported field, the answer contains only exact current excerpts matching that entity and field. Case A deliberately has a note saying a log was completed and a form saying the attachment is missing. These are different assertions; the demo quotes them without reconciling the discrepancy or inferring eligibility.

## Architecture

```mermaid
flowchart TD
    D["Fictional sections"] --> R["Redact and assign source IDs"]
    R --> F["MiniLM and FAISS"]
    R --> G["Neo4j relationships"]
    Q["Review question"] --> F
    F --> V["Vector candidates"]
    V --> H["Graph expansion and reranking"]
    G --> H
    V --> A["Evidence gate and exact excerpts"]
    H --> A
    A --> O["Pydantic response via CLI or FastAPI"]
```

- **Ingestion:** one curated section per chunk, with no overlap. Synthetic identifiers are redacted before embeddings, metadata, and Neo4j writes.
- **Source IDs:** `document:version:section:sha256-prefix`. Reordering documents preserves IDs; changing redacted content changes them. Removed identifiers do not affect the digest.
- **Semantic retrieval:** pinned `all-MiniLM-L6-v2`, normalized 384-dimensional vectors, FAISS `IndexFlatIP` for cosine similarity.
- **Graph:** `Alias -DENOTES-> Chunk`, `Chunk -REPLACED_BY-> Chunk`, and `Chunk -RELATED-> Chunk`. Aliases, links, version flags, and topics are human-curated fixture metadata.
- **Hybrid:** expand three vector seeds through directed version/section links up to two hops; union with recognized alias neighbors; discard obsolete sections; rank matching entity/topic first and cosine similarity second. Return at most k. Routes expose the traversed relationships.
- **Answers:** both modes apply the same current-version/entity/topic gate. Vector mode exposes obsolete results for comparison but never uses them as valid answers.
- **Persistence:** `artifacts/chunks.faiss`, redacted JSON, manifest, and Neo4j. Re-ingest after fixture changes. Neo4j is real and required; there is no mock graph fallback.

## Evaluation and verification

```bash
python -m pytest -q
python -m clinical_rag.evaluate
# Re-ingest, test, evaluate, capture walkthrough, and smoke-test live API:
bash scripts/verify.sh
```

The verification script requires an active venv, running Neo4j, and port 8000 free. It stops its temporary API server.

The labels contain **10 answerable and 5 unanswerable questions**. Hit@k is the fraction of answerable questions with at least one labeled relevant current section among the first k results. Unanswerable questions are excluded and scored for abstention. Labels are not fed into retrieval.

| Mode | Hit@1 | Hit@3 | Unsupported questions correctly abstained |
|---|---:|---:|---:|
| Vector only | 5/10 (50%) | 7/10 (70%) | 5/5 |
| Hybrid | 10/10 (100%) | 10/10 (100%) | 5/5 |

**These are hand-authored development fixtures, not a held-out benchmark.** Hybrid benefits from curated metadata, exact alias matching, current filtering, and reranking as well as graph traversal. This does not isolate Neo4j's contribution or establish a production improvement. Do not use these percentages as resume impact.

Actual outputs:
- `reports/evaluation.md` and `reports/evaluation.json`: summary, per-question results, model revision, dataset hash.
- `reports/tests.txt`: actual pytest results.
- `reports/verification.md`: environment and verified scope.
- `reports/walkthrough.txt` and `reports/api-response.json`: captured outputs.

## Limits and next steps

- Redaction only handles labeled synthetic fields ending at semicolons/newlines. It is not general PHI detection. There is no real-document upload endpoint.
- “Current” is a curated snapshot flag; no effective-date, payer, jurisdiction, or historical logic is implemented.
- Links/topics are manually authored. Larger deployments need validated entity linking and provenance.
- Ingestion is single-user and not atomic across FAISS and Neo4j; do not query during ingestion.
- No authentication, multi-tenancy, clinical validation, or production monitoring is included. Keep it on localhost.
- A scientific retrieval study would add an independently labeled holdout, metadata-filtered vector baseline, ablations, and latency measurements.
- An optional future LLM could paraphrase validated excerpts but would need citation/entailment evaluation. The shipped demo keeps source text exact.

## Explanation for Leon

> I built this independent synthetic demo to show the retrieval approach. FAISS finds passages with similar meaning, but similarity alone does not establish whether a policy is current or how an alias connects to a related section. Neo4j makes those relationships explicit, so the hybrid path can retrieve current evidence and show how it was found. Both paths quote the source and abstain when retrieved documents do not support the question. These are portfolio results, not production-system measurements.

## Implementation references

- [Sentence Transformers](https://sbert.net/docs/package_reference/sentence_transformer/model.html)
- [Neo4j Python driver](https://neo4j.com/docs/python-manual/current/)
- [FAISS](https://github.com/facebookresearch/faiss)

Nothing is published automatically. No existing repositories are accessed or changed.
