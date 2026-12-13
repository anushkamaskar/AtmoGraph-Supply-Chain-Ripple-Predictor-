"""AtmoGraph API.  Run from the repo root:  py -m uvicorn backend.main:app --reload"""
import uuid

from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from ml.simulate import HORIZONS

from . import engine
from .predict import Predictor
from .store import get_store

app = FastAPI(title='AtmoGraph API', description='Supply Chain Ripple Effect Predictor')
app.add_middleware(CORSMiddleware, allow_origins=['*'], allow_methods=['*'], allow_headers=['*'])
store = get_store()
if store.name == 'neo4j' and not store.graph()['nodes']:
    store.seed()
predictor = Predictor()
STATE = {'pred': {}, 'events': []}
clients = set()


def snapshot():
    return {'graph': store.graph(), 'predictions': STATE['pred'], 'events': STATE['events'][-10:],
            'mode': {'store': store.name, 'model': predictor.mode, 'nlp': engine.NLP_MODE}}


async def broadcast():
    data, dead = snapshot(), []
    for ws in clients:
        try:
            await ws.send_json(data)
        except Exception:
            dead.append(ws)
    for ws in dead:
        clients.discard(ws)


@app.get('/')
def home():
    return {'message': 'Welcome to AtmoGraph', 'status': 'Running'}


@app.get('/health')
def health():
    return {'status': 'healthy', 'neo4j': 'connected' if store.name == 'neo4j' else 'unavailable (in-memory fallback)',
            'store': store.name, 'model': predictor.mode, 'nlp': engine.NLP_MODE}


@app.get('/api/graph')
def get_graph():
    return store.graph()


@app.get('/api/state')
def get_state():
    return snapshot()


@app.get('/api/ripple/{node_id}')
def get_ripple(node_id: str, severity: float = 0.7):
    g = store.graph()
    by_id = {n['id']: n for n in g['nodes']}
    if node_id not in by_id:
        raise HTTPException(404, f'Unknown node {node_id}')
    res = engine.ripple(g, node_id, severity)
    affected = [{'id': i, 'name': by_id[i]['name'], 'type': by_id[i]['type'], 'distance': r['hops'], 'risk': round(r['risk'], 2)}
                for i, r in sorted(res.items(), key=lambda kv: (kv[1]['hops'], kv[0])) if i != node_id]
    return {'source': node_id, 'total_affected': len(affected), 'affected': affected}


class News(BaseModel):
    text: str


@app.post('/api/news')
async def post_news(body: News):
    g = store.graph()
    ents = engine.extract_entities(body.text, g['nodes'])
    dtype, sev = engine.classify(body.text)
    dur = engine.DURATION.get(dtype, 30)
    if not ents:
        return {'matched': False, 'message': 'No known supply-chain entity found in this text.', 'disruption_type': dtype}
    risks, pred = {}, STATE['pred'] or {str(h): {} for h in HORIZONS}
    for e in ents:
        for i, r in engine.ripple(g, e['id'], sev).items():
            risks[i] = max(risks.get(i, 0), r['risk'])
        p = predictor.predict(g, e['id'], sev, dur)
        for h in HORIZONS:
            for i, v in p[h].items():
                pred[str(h)][i] = max(pred[str(h)].get(i, 0), v)
        store.add_disruption({'id': 'D_' + uuid.uuid4().hex[:8], 'entity_id': e['id'], 'type': dtype, 'severity': sev,
                              'description': body.text[:200], 'duration': dur})
    store.set_risk(risks)
    STATE['pred'] = pred
    sources = {e['id'] for e in ents}
    STATE['events'].append({'text': body.text, 'entities': [e['name'] for e in ents], 'type': dtype, 'severity': sev,
                            'affected': len([i for i in risks if i not in sources])})
    await broadcast()
    return {'matched': True, 'entities': ents, 'disruption_type': dtype, 'severity': sev, 'assumed_duration_days': dur,
            'total_affected': STATE['events'][-1]['affected'], 'state': snapshot()}


@app.post('/api/reset')
async def reset():
    store.reset()
    STATE['pred'], STATE['events'] = {}, []
    await broadcast()
    return {'status': 'reset'}


@app.websocket('/ws')
async def ws_endpoint(ws: WebSocket):
    await ws.accept()
    clients.add(ws)
    try:
        await ws.send_json(snapshot())
        while True:
            await ws.receive_text()
    except WebSocketDisconnect:
        clients.discard(ws)
