import hashlib
import json
import os
import re
from pathlib import Path
from typing import Literal

import faiss
import numpy as np
from neo4j import GraphDatabase
from pydantic import BaseModel, Field
from sentence_transformers import SentenceTransformer

ROOT = Path(__file__).resolve().parents[1]
MODEL = 'sentence-transformers/all-MiniLM-L6-v2'
REVISION = 'c9745ed1d9f207416be6d2e6f8de32d1f16199bf'
NAMESPACE = 'clinical-graph-rag-v1'

# Deliberately labeled synthetic format only; NOT a general PHI detector.
IDENTIFIERS = re.compile(r'\b(Patient|MRN|DOB|Email|Phone|Member ID|Address):\s*[^;\n]+', re.I)
def redact(text: str) -> str:
    return IDENTIFIERS.sub(lambda m: m.group(1) + ': [REDACTED]', text)

class Chunk(BaseModel):
    source_id: str
    doc_id: str
    version: str
    section: str
    kind: str
    entity: str
    current: bool
    topic: str
    text: str

class Question(BaseModel):
    question: str = Field(min_length=3, max_length=500)
    mode: Literal['vector', 'hybrid'] = 'hybrid'
    top_k: int = Field(default=3, ge=1, le=10)

class Evidence(BaseModel):
    source_id: str
    excerpt: str
    current: bool
    kind: str
    version: str
    score: float
    route: str
    supports_answer: bool = False

class Response(BaseModel):
    question: str
    mode: str
    status: Literal['supported', 'insufficient_evidence']
    answer: str
    citations: list[str]
    evidence: list[Evidence]
    reason: str
    engine: str = 'deterministic-extractive'
    scope: str = 'Fictional document review only; no medical or authorization decisions.'

# Narrow supported grammar. Unknown questions abstain even when passages are
# similar. This does not pretend similarity is a general entailment test.
PATTERNS = [
 ('requirements', r'what (?:documents are required|attachments are required|paperwork is needed) for (.+)'),
 ('appeal', r'what (?:is needed for resubmission|documents are needed for resubmission) for (.+)'),
 ('attachments', r'what (?:attachments are recorded|documents are attached) for (.+)'),
 ('findings', r'what (?:findings are recorded|does the note record) for (.+)'),
]
def parse_question(question, aliases):
    q = question.strip().lower().rstrip('?.').strip()
    for topic, pattern in PATTERNS:
        m = re.fullmatch(pattern, q)
        if m and m.group(1) in aliases:
            return topic, aliases[m.group(1)], m.group(1)
    return None, None, None

def load_chunks(path=ROOT / 'data/documents.json'):
    result=[]
    for doc in json.loads(path.read_text()):
        for section in doc['sections']:
            clean=redact(section['text'])
            sid=f"{doc['doc_id']}:{doc['version']}:{section['key']}:{hashlib.sha256(clean.encode()).hexdigest()[:12]}"
            result.append(Chunk(source_id=sid, **{k:v for k,v in doc.items() if k!='sections'}, section=section['key'], topic=section['topic'], text=clean))
    if len({c.source_id for c in result}) != len(result):
        raise ValueError('Duplicate source IDs')
    return result

class Graph:
    def __init__(self):
        self.driver=GraphDatabase.driver(os.getenv('NEO4J_URI','bolt://localhost:7687'), auth=(os.getenv('NEO4J_USER','neo4j'),os.getenv('NEO4J_PASSWORD','portfolio-demo-only')))
        self.database=os.getenv('NEO4J_DATABASE','neo4j')
        self.driver.verify_connectivity()
    def query(self, cypher, **params):
        return self.driver.execute_query(cypher, parameters_={'ns':NAMESPACE,**params},database_=self.database).records
    def close(self):
        self.driver.close()
    def ingest(self,chunks,config):
        # Restricted namespace. Never deletes unrelated nodes.
        self.query('MATCH (n:DemoNode {ns:$ns}) DETACH DELETE n')
        rows=[c.model_dump() for c in chunks]
        self.query('UNWIND $rows AS row CREATE (c:DemoNode:Chunk) SET c = row, c.ns=$ns',rows=rows)
        aliases=[{'name':a,'entity':e} for a,e in config['aliases'].items()]
        self.query('UNWIND $rows AS row CREATE (a:DemoNode:Alias {ns:$ns, name:row.name, entity:row.entity})',rows=aliases)
        self.query('MATCH (a:Alias {ns:$ns}), (c:Chunk {ns:$ns}) WHERE a.entity=c.entity CREATE (a)-[:DENOTES]->(c)')
        keys={f'{c.doc_id}:{c.version}:{c.section}':c.source_id for c in chunks}
        for src,rel,dst in config['links']:
            if rel not in {'REPLACED_BY','RELATED'}: raise ValueError('Unknown relationship')
            self.query(f'MATCH (a:Chunk {{ns:$ns, source_id:$src}}), (b:Chunk {{ns:$ns, source_id:$dst}}) CREATE (a)-[:{rel}]->(b)',src=keys[src],dst=keys[dst])
    def expand(self,seeds,alias):
        rows=self.query("""
            MATCH (s:Chunk {ns:$ns}) WHERE s.source_id IN $seeds
            MATCH p=(s)-[:REPLACED_BY|RELATED*0..2]->(c:Chunk {ns:$ns})
            RETURN c.source_id AS id, 'seed:' + s.source_id + ':' +
              reduce(t='', r IN relationships(p) | t + type(r) + '/') AS route
            UNION
            MATCH (a:Alias {ns:$ns, name:$alias})-[:DENOTES]->(c:Chunk {ns:$ns})
            RETURN c.source_id AS id, 'alias:' + a.name + ':DENOTES' AS route
        """,seeds=seeds,alias=alias or '')
        routes={}
        for row in sorted(rows,key=lambda r:(r['id'],r['route'])):
            routes.setdefault(row['id'],[]).append(row['route'])
        return {sid:'; '.join(v) for sid,v in routes.items()}

def encoder():
    return SentenceTransformer(MODEL, revision=REVISION, device='cpu')

def ingest():
    chunks=load_chunks()
    config=json.loads((ROOT/'data/graph.json').read_text())
    model=encoder()
    vectors=np.asarray(model.encode([c.text for c in chunks],normalize_embeddings=True),dtype='float32')
    index=faiss.IndexFlatIP(vectors.shape[1]); index.add(vectors)
    graph=Graph()
    try: graph.ingest(chunks,config)
    finally: graph.close()
    out=ROOT/'artifacts'; out.mkdir(exist_ok=True)
    faiss.write_index(index,str(out/'chunks.faiss'))
    (out/'chunks.json').write_text(json.dumps([c.model_dump() for c in chunks],indent=2))
    (out/'manifest.json').write_text(json.dumps({'model':MODEL,'revision':REVISION,'chunks':len(chunks),'namespace':NAMESPACE},indent=2))
    return len(chunks)

class Engine:
    def __init__(self):
        out=ROOT/'artifacts'
        self.chunks=[Chunk.model_validate(x) for x in json.loads((out/'chunks.json').read_text())]
        self.by_id={c.source_id:c for c in self.chunks}
        self.index=faiss.read_index(str(out/'chunks.faiss'))
        self.model=encoder()
        self.aliases=json.loads((ROOT/'data/graph.json').read_text())['aliases']
        self.graph=Graph()  # No mock fallback.
    def close(self): self.graph.close()
    def retrieve(self,question,mode,k):
        q=redact(question)
        vec=np.asarray(self.model.encode([q],normalize_embeddings=True),dtype='float32')
        scores,ids=self.index.search(vec,len(self.chunks))
        ranked=[(self.chunks[int(i)],float(s)) for i,s in zip(ids[0],scores[0]) if i>=0]
        if mode=='vector': return [(c,s,'FAISS cosine') for c,s in ranked[:k]]
        topic,entity,alias=parse_question(q,self.aliases)
        routes=self.graph.expand([c.source_id for c,s in ranked[:3]],alias)
        candidates=[(c,s,routes[c.source_id]) for c,s in ranked if c.source_id in routes and c.current]
        # Curated entity/topic match first, then semantic score; no fake fused score.
        candidates.sort(key=lambda x:(x[0].entity==entity and x[0].topic==topic,x[1],x[0].source_id),reverse=True)
        return candidates[:k]
    def ask(self,request):
        q=redact(request.question)
        topic,entity,_=parse_question(q,self.aliases)
        hits=self.retrieve(q,request.mode,request.top_k)
        evidence=[]; supported=[]
        for c,score,route in hits:
            valid=bool(topic and c.current and c.topic==topic and c.entity==entity)
            evidence.append(Evidence(source_id=c.source_id,excerpt=c.text,current=c.current,kind=c.kind,version=c.version,score=round(score,6),route=route,supports_answer=valid))
            if valid: supported.append(c)
        if supported:
            answer='\n\n'.join(f'[{c.source_id}] {c.text}' for c in supported)
            reason='Exact excerpts from current sections matching the supported question type and entity.'
        else:
            answer='Insufficient evidence in the retrieved documents.'
            reason='Unsupported question type or unknown entity; this demo does not infer answers.' if topic is None else 'No current section for this entity and question type was retrieved.'
        return Response(question=q,mode=request.mode,status='supported' if supported else 'insufficient_evidence',answer=answer,citations=[c.source_id for c in supported],evidence=evidence,reason=reason)
