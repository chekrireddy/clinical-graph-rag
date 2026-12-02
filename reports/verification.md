# Verification record

Completed December 2, 2026.

## Environment

- Linux x86_64, Python 3.12 (exact patch in evaluation.json)
- Java 21, Neo4j Community 5.26.0, real local Bolt connection
- Fresh project virtual environment installed using README commands
- CPU torch 2.5.1, MiniLM at the pinned revision; no paid API
- Exact installed packages in requirements-lock.txt

## Executed successfully

1. Native Neo4j download/start through scripts/neo4j-local.sh.
2. Dependency installation and pip check: no broken requirements.
3. CLI ingestion: 11 redacted chunks indexed in FAISS and Neo4j.
4. pytest: **24 passed**, 4 upstream deprecation warnings, 8.70 seconds.
5. Labeled evaluation: vector Hit@1 5/10, Hit@3 7/10; hybrid 10/10 for both.
6. Both modes correctly abstained for all 5 unanswerable evaluation items.
7. CLI walkthrough: both modes, current/obsolete policy evidence, and missing evidence.
8. Live Uvicorn startup; GET /health returned 200.
9. Live POST /ask returned 200 with a supported, cited hybrid answer.
10. API input validation also tested with invalid lengths, modes and k.

Tests cover redaction, stable/change-sensitive source IDs, duplicate rejection,
real graph contents, alias traversal, two-hop version/related-section traversal,
obsolete policy rejection, missing evidence, case isolation, exact citations,
and API validation.

The first live smoke check encountered the build environment's SOCKS proxy.
The local-only check now explicitly ignores proxy environment variables.
The complete verification script was rerun successfully after that change.

## Verification limits

Docker is unavailable in the build environment, so compose.yaml was not run.
Native Neo4j, not an in-memory mock, was used for all integration tests.
macOS and Windows/WSL were not tested. No deployed service or repository was
published. No LLM, clinical validity, production accuracy, latency, or scalability
claim has been tested.

Four warnings originate in upstream Starlette/AnyIO and FAISS SWIG bindings;
they are preserved in tests.txt rather than hidden.

All retrieval metrics are from the synthetic development fixtures. They do not
represent employer or production results.
