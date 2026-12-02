# Synthetic fixture provenance

Every document and evaluation label was newly authored for this portfolio demo.
The products “Lumen patch / LP-17” and “Cedar sleeve,” all policy requirements,
names and identifiers are fictional. No clinical recommendations are encoded.

Each document has an immutable document key, version, kind, entity, current flag,
and named sections. Each section supplies a manually curated topic and text.
Ingestion redacts labeled identifier values and creates one chunk per section.

The graph fixture defines exact lowercase aliases and directed links. These are
curated relationships, not an LLM extraction output. The current flag represents
the fixed demo snapshot, not a date-aware policy engine.

Evaluation labels refer to document:version:section keys so a reviewer can inspect
them without decoding content hashes. Retrieval never reads evaluation.json.

Case A has a deliberate document discrepancy: the clinical note records a
completed observation log, while the authorization form lists that attachment as
missing. Completion and attachment status are not equated; no adjudication occurs.
