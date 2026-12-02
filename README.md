<div align="center">

# Clinical Graph-RAG
### Source-grounded clinical document review with FAISS + Neo4j

Find relevant passages. Follow policy relationships. Inspect the evidence.

**Python · FastAPI · Pydantic · FAISS · Neo4j · Sentence Transformers**

[Quickstart](#quickstart) · [Demo](#see-the-difference) · [Architecture](#how-it-works) · [Evaluation](#measured-results) · [Reviewer walkthrough](LEON_WALKTHROUGH.md)

</div>

---

**Clinical Graph-RAG** is a runnable portfolio project that compares semantic search with graph-assisted retrieval across fictional clinical notes, prior authorization forms, and payer policy excerpts. It returns exact source excerpts, traceable citations, and an explicit `insufficient_evidence` result when it cannot support an answer.

> **Independent synthetic demo.** All documents, names, identifiers, products, and policies are fictional. This is not an employer's production system and contains no employer code, proprietary material, or real patient data. It supports document review only—not medical or authorization decisions.

## At a glance

| Capability | What you can inspect |
|---|---|
| Semantic retrieval | Local MiniLM embeddings and FAISS cosine search |
| Graph retrieval | Neo4j alias, policy-version, and related-section links |
| Evidence tracing | Stable source IDs, exact excerpts, version flags, and retrieval routes |
| Conservative answers | Current, matching excerpts or explicit abstention |
| Review interface | Side-by-side CLI output and interactive FastAPI documentation |
| Reproducibility | Fictional fixtures, labeled evaluation, dependency lock, and verification scripts |

**No paid API key. No external LLM calls.** Embeddings run locally on CPU; the answer layer is deterministic and extractive. Installation and the first model download require internet access.

**Recorded verification:** [24 tests passed](reports/tests.txt), with [live API checks completed](reports/verification.md). These are recorded local results, not a live CI status.

## See the difference

The demo makes two retrieval failures visible and shows how the hybrid path handles them.

| Question | Vector-only result | Hybrid result |
|---|---|---|
| “What documents are required for Lumen patch?” — top-1 | Finds the obsolete 2025 policy; the answer layer rejects it | Retrieves the current 2026 checklist, section R2 |
| “What attachments are required for LP-17?” — top-3 | Retrieves scope, resubmission, and form sections; misses checklist R2 | Retrieves R2 and quotes its required attachments |
| “What is the appeal deadline for Lumen patch?” | Insufficient evidence | Insufficient evidence |

Both modes apply the same answer gate. **Vector mode never treats an outdated policy as valid supporting evidence.** Hybrid retrieval changes which passages reach that gate.

After setup:

```bash
# Compare both retrieval modes
python -m clinical_rag.cli ask "What documents are required for Lumen patch?" --top-k 1

# Inspect a relevant passage missed by vector-only top-3
python -m clinical_rag.cli ask "What attachments are required for LP-17?" --top-k 3

# Confirm abstention when evidence is absent
python -m clinical_rag.cli ask "What is the appeal deadline for Lumen patch?"

# Run the complete guided comparison
python -m clinical_rag.cli walkthrough
```

For an immediate review without installation, read the [captured walkthrough](reports/walkthrough.txt), [sample API response](reports/api-response.json), or [reviewer guide](LEON_WALKTHROUGH.md).

## Quickstart

### 1. Get the project

Requirements: **Python 3.12**, **Java 21**, Git, Bash, curl, and tar. The native setup was verified on Linux. Windows users can follow it in WSL2; Windows/WSL and macOS were not separately tested.

```bash
git clone https://github.com/chekrireddy/clinical-graph-rag.git
cd clinical-graph-rag
```

### 2. Start Neo4j — terminal 1

```bash
bash scripts/neo4j-local.sh
```

Wait for **Started** and leave this terminal running. The script downloads Neo4j Community 5.26.0 into `.runtime/` and starts a local instance. Stop it with Ctrl+C.

### 3. Install and run — terminal 2

Open a second terminal in the cloned `clinical-graph-rag` directory:

```bash
python3 -m venv .venv
source .venv/bin/activate

python -m pip install torch==2.5.1 --index-url https://download.pytorch.org/whl/cpu
python -m pip install -r requirements.txt

python -m clinical_rag.cli ingest
python -m clinical_rag.cli walkthrough
```

Ingestion creates **11 redacted chunks**, the local FAISS index, and the Neo4j graph. Re-run ingestion after changing the fixtures.

The CPU wheel command above is intended for Linux/Windows. macOS requires the regular torch package instead. To reproduce the exact recorded Linux dependency versions, install the CPU wheel first, then use [requirements-lock.txt](requirements-lock.txt) instead of `requirements.txt`.

<details>
<summary><strong>Alternative: run Neo4j with Docker Compose</strong></summary>

Use this instead of the native Neo4j terminal:

```bash
docker compose up -d --wait
```

Then follow the Python installation and ingestion commands above. Stop with `docker compose down`; the named volume preserves the graph.

The [Compose configuration](compose.yaml) is provided, but was not executed in the build environment because Docker was unavailable. All recorded integration checks used native Neo4j.

</details>

<details>
<summary><strong>Connection settings and troubleshooting</strong></summary>

| Setting | Default |
|---|---|
| `NEO4J_URI` | `bolt://localhost:7687` |
| `NEO4J_USER` | `neo4j` |
| `NEO4J_PASSWORD` | `portfolio-demo-only` |
| `NEO4J_DATABASE` | `neo4j` |

Use the dedicated localhost demo instance. Ingestion replaces nodes in the `clinical-graph-rag-v1` namespace; do not point it at an existing production database.

| Symptom | Check |
|---|---|
| Neo4j connection error | Keep terminal 1 running and wait for `Started`; confirm port 7687 is free |
| Missing `artifacts/chunks.json` | Run `python -m clinical_rag.cli ingest` from the repository |
| Model download error | The initial run needs access to the public model download; later runs reuse the local cache |
| API port already in use | Stop the existing process on port 8000 or choose another Uvicorn port |
| A paraphrase returns insufficient evidence | Use one of the explicit supported question patterns below |

</details>

## How it works

```mermaid
flowchart TD
    D["Fictional document sections"] --> R["Redact identifiers and assign source IDs"]
    R --> V["MiniLM embeddings and FAISS"]
    R --> G["Neo4j aliases and relationships"]
    Q["Review question"] --> V
    V --> C["Vector candidates"]
    C --> H["Graph expansion and reranking"]
    G --> H
    C --> E["Current-version and evidence checks"]
    H --> E
    E --> O["Cited excerpts or insufficient evidence"]
```

### Ingest → retrieve → validate → quote

1. **Ingest:** one curated section becomes one chunk. Labeled synthetic identifiers are redacted before embedding, metadata persistence, or graph writes.
2. **Search:** pinned `all-MiniLM-L6-v2` produces normalized 384-dimensional embeddings. FAISS `IndexFlatIP` ranks passages by cosine similarity.
3. **Expand:** hybrid mode takes three vector seeds, follows directed version/section links up to two hops, and adds recognized alias neighbors.
4. **Rerank:** discard obsolete sections, prioritize a matching entity and topic, then order by semantic similarity.
5. **Answer:** quote only current excerpts that match the recognized question type and entity. Otherwise, return `insufficient_evidence`.

| Neo4j relationship | Purpose |
|---|---|
| `Alias → DENOTES → Chunk` | Connect a display name or code to its document sections |
| `Chunk → REPLACED_BY → Chunk` | Follow policy version lineage |
| `Chunk → RELATED → Chunk` | Reach a referenced checklist or resubmission section |

Graph links, aliases, section topics, and current-version flags are manually curated fixture metadata. Neo4j is required; the application does not silently substitute an in-memory graph.

**Stable citations:** source IDs use `document:version:section:sha256-prefix`. Reordering documents preserves IDs; changing the redacted evidence text changes them. Removed identifier values do not affect the digest.

## API and evidence inspection

Start FastAPI after ingestion:

```bash
python -m uvicorn clinical_rag.api:app --host 127.0.0.1 --port 8000
```

Open [interactive API documentation](http://127.0.0.1:8000/docs), or submit a request:

```bash
curl -s http://127.0.0.1:8000/ask \
  -H 'Content-Type: application/json' \
  -d '{"question":"What documents are required for Lumen patch?","mode":"hybrid","top_k":1}'
```

| Response field | Meaning |
|---|---|
| `status` | `supported` or `insufficient_evidence` |
| `answer` | Exact cited excerpts, or an insufficient-evidence message |
| `citations` | Source IDs supporting the answer |
| `evidence` | Retrieved excerpts, versions, current flags, scores, routes, and support flags |
| `reason` | Why the answer was supported or withheld |

`score` always means the original FAISS cosine similarity—not a fused graph score. A passage can appear in `evidence` without supporting the answer. See the [complete recorded response](reports/api-response.json).

## Supported questions

The deterministic answer layer has a deliberately narrow grammar. It is **not unrestricted question answering**. Capitalization and final punctuation are ignored.

| Document-review task | Accepted phrasing | Entities |
|---|---|---|
| Policy checklist | “What documents are required for …?”; “What attachments are required for …?”; “What paperwork is needed for …?” | Lumen patch, LP-17, Cedar sleeve |
| Resubmission checklist | “What is needed for resubmission for …?”; “What documents are needed for resubmission for …?” | Lumen patch, LP-17, Cedar sleeve |
| Form attachment status | “What attachments are recorded for …?”; “What documents are attached for …?” | case A, case B |
| Clinical-note contents | “What findings are recorded for …?”; “What does the note record for …?” | case A, case B |

Unknown entities, unsupported wording, missing fields, multi-part questions, and medical or authorization decision requests abstain. Legitimate paraphrases can also be rejected; semantic similarity alone is not treated as proof.

Case A intentionally records different document assertions: its note says an observation log was completed, while its form says that attachment is missing. The demo preserves those assertions without equating completion with attachment status or deciding eligibility.

## Measured results

Recorded on **10 answerable + 5 unanswerable synthetic questions**:

| Retrieval mode | Hit@1 | Hit@3 | Correct abstentions at each k |
|---|---:|---:|---:|
| Vector only | 5/10 · **50%** | 7/10 · **70%** | 5/5 |
| Hybrid | 10/10 · **100%** | 10/10 · **100%** | 5/5 |

**Hit@k** = answerable questions with at least one labeled relevant current section in the first k results ÷ all answerable questions. Unanswerable questions are scored separately. Evaluation labels are not supplied to the retriever.

> **Interpretation:** these are hand-authored development fixtures, not a held-out benchmark or production measurements. Hybrid benefits from curated metadata, alias matching, version filtering, and reranking as well as graph traversal. The comparison does not isolate the value of Neo4j alone.

Reproduce the results with Neo4j running and the virtual environment active:

```bash
python -m pytest -q
python -m clinical_rag.evaluate

# Full check: re-ingest, test, evaluate, capture demo, smoke-test live API
bash scripts/verify.sh
```

The full verification script requires port 8000 to be free and stops its temporary API server on exit.

| Evidence | Artifact |
|---|---|
| 24 passing tests and upstream warnings | [Test output](reports/tests.txt) |
| Metrics, every retrieved section, labels, model revision, dataset hash | [Evaluation JSON](reports/evaluation.json) |
| Compact metric summary | [Evaluation report](reports/evaluation.md) |
| Native setup and live API checks; platform limitations | [Verification record](reports/verification.md) |

Tests cover identifier redaction, stable source IDs, duplicate rejection, real Neo4j content, alias and version traversal, obsolete-policy rejection, missing evidence, case isolation, exact citations, and API input validation.

## Explore the code

| File or directory | Responsibility |
|---|---|
| [clinical_rag/core.py](clinical_rag/core.py) | Redaction, chunk IDs, embeddings, FAISS, Neo4j, retrieval, evidence gate |
| [clinical_rag/api.py](clinical_rag/api.py) | FastAPI lifecycle and typed request/response interface |
| [clinical_rag/cli.py](clinical_rag/cli.py) | Ingestion, questions, and comparison walkthrough |
| [clinical_rag/evaluate.py](clinical_rag/evaluate.py) | Reproducible retrieval and abstention evaluation |
| [data/](data/) | Fictional documents, graph metadata, labels, and provenance |
| [tests/test_review.py](tests/test_review.py) | Unit and real-database integration checks |
| [scripts/](scripts/) | Native Neo4j startup and full verification |
| [reports/](reports/) | Captured outputs from the verified run |

## Scope and next steps

This project demonstrates an inspectable retrieval workflow, not a production clinical platform.

- **Redaction:** handles only labeled synthetic fields ending at semicolons/newlines; it is not general PHI detection. No real-document upload endpoint is included.
- **Policy validity:** “current” is a curated snapshot flag, without effective-date, jurisdiction, payer, or historical query logic.
- **Ingestion:** single-user and not atomic across FAISS and Neo4j. Do not query during ingestion.
- **Deployment:** no authentication, multi-tenancy, clinical validation, or production monitoring. Keep the demo on localhost.
- **Evaluation next:** independently labeled holdout data, a metadata-filtered vector baseline, graph ablations, and latency measurements.
- **Optional LLM next:** paraphrase validated excerpts only after adding citation and entailment checks. The shipped version keeps evidence text exact.

---

Built by [Chekridhar Reddy](https://github.com/chekrireddy) as an independent synthetic portfolio project.

Implementation references: [Sentence Transformers](https://sbert.net/docs/package_reference/sentence_transformer/model.html) · [Neo4j Python driver](https://neo4j.com/docs/python-manual/current/) · [FAISS](https://github.com/facebookresearch/faiss)
