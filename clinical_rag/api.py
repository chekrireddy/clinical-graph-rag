from contextlib import asynccontextmanager
from fastapi import FastAPI, Request
from .core import Engine, Question, Response

@asynccontextmanager
async def lifespan(app):
    app.state.engine=Engine()
    yield
    app.state.engine.close()

app=FastAPI(title='Clinical Document Review with Hybrid Graph-RAG',description='Independent synthetic portfolio demo. No medical or authorization decisions.',lifespan=lifespan)

@app.get('/health')
def health(): return {'status':'ok','synthetic_only':True}

@app.post('/ask',response_model=Response)
def ask(body:Question,request:Request):
    return request.app.state.engine.ask(body)
