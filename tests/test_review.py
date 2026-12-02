import json
import pytest
from fastapi.testclient import TestClient
from clinical_rag.core import ROOT, Engine, Question, load_chunks, redact
from clinical_rag.api import app

def test_redaction_all_synthetic_identifiers():
    joined='\n'.join(c.text for c in load_chunks())
    for value in ['Avery Example','Jordan Fiction','SYN-0042','SYN-0088','1988-04-12','avery@example.invalid','202-555-0142','FAKE-7788','FAKE-9900','42 Imaginary Lane']:
        assert value not in joined
    assert 'signed encounter summary' in joined
    assert '[REDACTED]' in joined

def test_redaction_idempotent_and_case_insensitive():
    text='patient: Fictional Person; MRN: SYN-001;\nClinical content retained.'
    clean=redact(text)
    assert clean==redact(clean)
    assert 'Fictional Person' not in clean
    assert 'Clinical content retained.' in clean

def test_source_ids_stable_under_reorder(tmp_path):
    docs=json.loads((ROOT/'data/documents.json').read_text())
    path=tmp_path/'docs.json'; path.write_text(json.dumps(list(reversed(docs))))
    assert {c.source_id for c in load_chunks()}=={c.source_id for c in load_chunks(path)}

def test_source_id_changes_with_evidence_content(tmp_path):
    docs=json.loads((ROOT/'data/documents.json').read_text())
    original=load_chunks()[0].source_id
    docs[0]['sections'][0]['text']+=' New text.'
    path=tmp_path/'docs.json'; path.write_text(json.dumps(docs))
    assert load_chunks(path)[0].source_id!=original

def test_duplicate_sections_rejected(tmp_path):
    docs=json.loads((ROOT/'data/documents.json').read_text())
    docs.append(docs[0])
    path=tmp_path/'docs.json'; path.write_text(json.dumps(docs))
    with pytest.raises(ValueError,match='Duplicate'): load_chunks(path)

@pytest.fixture(scope='module')
def engine():
    e=Engine()
    yield e
    e.close()

def test_actual_neo4j_contains_only_redacted_text(engine):
    rows=engine.graph.query('MATCH (c:Chunk {ns:$ns}) RETURN c.text AS text, c.source_id AS id')
    assert {r['id'] for r in rows}==set(engine.by_id)
    assert all('Avery Example' not in r['text'] and 'SYN-' not in r['text'] for r in rows)

def test_graph_version_and_related_paths(engine):
    old=next(c.source_id for c in engine.chunks if not c.current)
    routes=engine.graph.expand([old],None)
    r2=next(c.source_id for c in engine.chunks if c.section=='r2')
    assert r2 in routes
    assert 'REPLACED_BY/RELATED/' in routes[r2]

def test_graph_alias_expands_without_vector_seed(engine):
    routes=engine.graph.expand([],'lumen patch')
    assert any(':r2:' in sid for sid in routes)
    assert all('alias:lumen patch:DENOTES' in route for route in routes.values())

def test_outdated_policy_never_supports_answer(engine):
    r=engine.ask(Question(question='What documents are required for Lumen patch?',mode='vector',top_k=1))
    assert any(not e.current for e in r.evidence)
    assert r.status=='insufficient_evidence'
    assert not r.citations
    h=engine.ask(Question(question=r.question,mode='hybrid',top_k=1))
    assert h.status=='supported'
    assert 'seven-day observation log' in h.answer
    assert all(e.current for e in h.evidence)

@pytest.mark.parametrize('q',[
 'What dose should case A receive?',
 'What is the appeal deadline for Lumen patch?',
 'What documents are required for Amber device?',
 'Should case A be approved?',
 'What documents are required for case A?',
 'What documents are required for Lumen patch and should it be approved?',
])
@pytest.mark.parametrize('mode',['vector','hybrid'])
def test_missing_evidence_and_unsupported_questions_abstain(engine,q,mode):
    r=engine.ask(Question(question=q,mode=mode))
    assert r.status=='insufficient_evidence'
    assert r.citations==[]
    assert all(not e.supports_answer for e in r.evidence)

def test_case_isolation(engine):
    r=engine.ask(Question(question='What findings are recorded for case B?'))
    assert r.status=='supported'
    assert all(engine.by_id[s].entity=='case-b' for s in r.citations)
    assert 'intermittent tiredness' not in r.answer

def test_all_citations_resolve_to_exact_current_excerpts(engine):
    labels=json.loads((ROOT/'data/evaluation.json').read_text())
    for item in labels:
        for mode in ['vector','hybrid']:
            r=engine.ask(Question(question=item['question'],mode=mode))
            assert set(r.citations)=={e.source_id for e in r.evidence if e.supports_answer}
            for e in r.evidence:
                assert e.excerpt==engine.by_id[e.source_id].text
            for sid in r.citations:
                assert engine.by_id[sid].text in r.answer
                assert engine.by_id[sid].current

def test_api_contract_and_validation(engine):
    app.state.engine=engine
    client=TestClient(app)
    assert client.get('/health').json()['synthetic_only']
    response=client.post('/ask',json={'question':'What documents are required for Lumen patch?','mode':'hybrid','top_k':1})
    assert response.status_code==200
    assert response.json()['status']=='supported'
    for payload in [
        {'question':'x'}, {'question':'hello','top_k':0},
        {'question':'hello','top_k':11}, {'question':'hello','mode':'unknown'},
        {'question':'x'*501}]:
        assert client.post('/ask',json=payload).status_code==422
