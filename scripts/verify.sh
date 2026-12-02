#!/usr/bin/env bash
set -euo pipefail
mkdir -p reports
python -m pip check
python -m clinical_rag.cli ingest
python -m pytest -q | tee reports/tests.txt
python -m clinical_rag.evaluate
python -m clinical_rag.cli walkthrough > reports/walkthrough.txt
python -m uvicorn clinical_rag.api:app --host 127.0.0.1 --port 8000 > reports/api.log 2>&1 &
api_pid=$!
trap 'kill "$api_pid" 2>/dev/null || true' EXIT
python - <<'PY'
import time
import httpx
for i in range(60):
    try:
        r=httpx.get('http://127.0.0.1:8000/health',timeout=2,trust_env=False)
        if r.status_code==200: break
    except httpx.TransportError: pass
    time.sleep(1)
else: raise RuntimeError('API startup failed')
r=httpx.post('http://127.0.0.1:8000/ask',json={'question':'What documents are required for Lumen patch?','mode':'hybrid','top_k':1},timeout=30,trust_env=False)
r.raise_for_status()
assert r.json()['status']=='supported'
from pathlib import Path
Path('reports/api-response.json').write_text(r.text+'\n')
print('Live Uvicorn /health and /ask: PASS')
PY
