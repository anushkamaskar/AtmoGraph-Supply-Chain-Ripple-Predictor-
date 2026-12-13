"""Synthetic disruption simulator (numpy only). Used to train the GNN and as a fallback predictor."""
import numpy as np

FLOW = ('SHIPS_VIA', 'ROUTE', 'DELIVERS_TO', 'SUPPLIES')
TYPES = ['Supplier', 'Manufacturer', 'Port']
HORIZONS = (30, 60, 90)
MAX_DELAY, DECAY, MAX_HOPS = 60.0, 0.7, 4


def index(graph):
    ids = sorted(n['id'] for n in graph['nodes'])
    return ids, {i: k for k, i in enumerate(ids)}


def edge_index(graph, idx):
    es = [e for e in graph['edges'] if e['type'] in FLOW]
    return np.array([[idx[e['source']] for e in es], [idx[e['target']] for e in es]], dtype=np.int64)


def _days(e):
    return e.get('transit_days', e.get('lead_time_days', 2))


def reach(graph, idx, src):
    adj = {}
    for e in graph['edges']:
        if e['type'] in FLOW:
            adj.setdefault(idx[e['source']], []).append((idx[e['target']], _days(e)))
    hops, lag, queue = {src: 0}, {src: 0}, [src]
    for u in queue:
        if hops[u] >= MAX_HOPS:
            continue
        for v, d in adj.get(u, []):
            if v not in hops:
                hops[v], lag[v] = hops[u] + 1, lag[u] + d
                queue.append(v)
    return hops, lag


def simulate(graph, idx, src, severity, duration):
    """Delay in days per node at 30/60/90 days: severity * 0.7^hops, fading as the disruption ends."""
    hops, lag = reach(graph, idx, src)
    y = np.zeros((len(idx), len(HORIZONS)), dtype=np.float32)
    for v, h in hops.items():
        base = severity * DECAY ** h * MAX_DELAY
        for j, t in enumerate(HORIZONS):
            y[v, j] = base * max(0.0, 1 - t / (duration + lag[v]))
    return y


def features(graph, idx, src, severity, duration):
    kind = {n['id']: n['type'] for n in graph['nodes']}
    x = np.zeros((len(idx), 5), dtype=np.float32)
    for i, k in idx.items():
        x[k, TYPES.index(kind[i])] = 1
    x[src, 3] = severity
    x[:, 4] = duration / 120
    return x
