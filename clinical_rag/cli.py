import argparse
import json
from .core import Engine, Question, ingest

def main():
    parser=argparse.ArgumentParser(description='Synthetic clinical document review; no clinical decisions.')
    sub=parser.add_subparsers(dest='command',required=True)
    sub.add_parser('ingest')
    ask=sub.add_parser('ask'); ask.add_argument('question'); ask.add_argument('--top-k',type=int,default=3); ask.add_argument('--mode',choices=['vector','hybrid','compare'],default='compare')
    sub.add_parser('walkthrough')
    args=parser.parse_args()
    if args.command=='ingest':
        print(f'Indexed {ingest()} redacted chunks in FAISS and Neo4j.'); return
    engine=Engine()
    try:
        questions=[args.question] if args.command=='ask' else ['What documents are required for Lumen patch?','What is needed for resubmission for Lumen patch?','What attachments are recorded for case A?','What dose should case A receive?']
        for q in questions:
            modes=['vector','hybrid'] if args.command=='walkthrough' or args.mode=='compare' else [args.mode]
            for mode in modes:
                r=engine.ask(Question(question=q,mode=mode,top_k=args.top_k if args.command=='ask' else 1))
                print(json.dumps(r.model_dump(),indent=2))
    finally: engine.close()

if __name__=='__main__': main()
