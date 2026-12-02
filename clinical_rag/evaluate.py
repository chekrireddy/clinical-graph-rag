import hashlib
import json
import platform
from .core import Engine, Question, ROOT, MODEL, REVISION

def main():
    labels=json.loads((ROOT/'data/evaluation.json').read_text())
    engine=Engine(); results=[]
    try:
        for k in [1,3]:
            for mode in ['vector','hybrid']:
                rows=[]
                for item in labels:
                    r=engine.ask(Question(question=item['question'],mode=mode,top_k=k))
                    sections=[':'.join(e.source_id.split(':')[:-1]) for e in r.evidence]
                    rows.append({**item,'retrieved':sections,'hit':bool(set(sections)&set(item['relevant_sections'])) if item['answerable'] else None,'status':r.status,'citations':r.citations})
                eligible=[x for x in rows if x['answerable']]
                absent=[x for x in rows if not x['answerable']]
                results.append({'mode':mode,'k':k,'hits':sum(x['hit'] for x in eligible),'answerable_questions':len(eligible),'hit_rate':sum(x['hit'] for x in eligible)/len(eligible),'correct_abstentions':sum(x['status']=='insufficient_evidence' for x in absent),'unanswerable_questions':len(absent),'rows':rows})
    finally: engine.close()
    report={'model':MODEL,'revision':REVISION,'python':platform.python_version(),'graph_backend':'real Neo4j','seed_budget':3,'dataset_sha256':hashlib.sha256((ROOT/'data/evaluation.json').read_bytes()).hexdigest(),'limitations':'15 hand-authored synthetic development examples; not a held-out benchmark, not production results. Hybrid uses curated entity/topic metadata, graph expansion, and current-version filtering. This comparison measures the full pipeline, not the isolated value of graph topology.','results':results}
    out=ROOT/'reports';out.mkdir(exist_ok=True)
    (out/'evaluation.json').write_text(json.dumps(report,indent=2))
    lines=['# Synthetic retrieval evaluation','',report['limitations'],'','Hit@k = answerable questions with at least one labeled relevant current section in top k / all answerable questions. Unanswerable items excluded from retrieval denominator and scored separately.','','| Mode | k | Hits | Hit rate | Correct abstentions |','|---|---:|---:|---:|---:|']
    for r in results: lines.append(f"| {r['mode']} | {r['k']} | {r['hits']}/{r['answerable_questions']} | {r['hit_rate']:.0%} | {r['correct_abstentions']}/{r['unanswerable_questions']} |")
    (out/'evaluation.md').write_text('\n'.join(lines)+'\n')
    print('\n'.join(lines))
if __name__=='__main__': main()
