"""Ripple analysis + NLP entity extraction (spaCy NER when available, name matching always)."""
import re

DECAY, MAX_HOPS = 0.7, 4
FLOW = ('SHIPS_VIA', 'ROUTE', 'DELIVERS_TO', 'SUPPLIES')
KEYWORDS = {'strike': ('strike', .7), 'closure': ('closure', .8), 'closed': ('closure', .8), 'shutdown': ('closure', .8),
            'fire': ('fire', .8), 'storm': ('storm', .6), 'typhoon': ('typhoon', .7), 'earthquake': ('earthquake', .9),
            'shortage': ('shortage', .5), 'sanction': ('sanction', .6), 'delay': ('delay', .4), 'congestion': ('congestion', .4),
            'blockade': ('closure', .8), 'flood': ('storm', .7)}
DURATION = {'strike': 21, 'closure': 45, 'fire': 40, 'storm': 14, 'typhoon': 20, 'earthquake': 90, 'shortage': 60,
            'sanction': 120, 'delay': 10, 'congestion': 14, 'unknown': 30}   # assumed durations in days
REGIONS = {'europe': ['P_RTM', 'P_HAM', 'P_ANR'], 'china': ['P_SHA', 'P_SZX'], 'asia': ['P_SHA', 'P_SZX', 'P_SIN', 'P_BOM'],
           'middle east': ['P_DXB'], 'india': ['P_BOM'], 'singapore': ['P_SIN']}

try:
    import spacy
    _nlp = spacy.load('en_core_web_sm')
except Exception:
    _nlp = None
NLP_MODE = 'spaCy NER + name matching' if _nlp else 'name matching (spaCy model not installed)'


def classify(text):
    low = text.lower()
    hits = [v for k, v in KEYWORDS.items() if k in low]
    return max(hits, key=lambda v: v[1]) if hits else ('unknown', 0.5)


def _aliases(node):
    name = node['name'].lower()
    out = {name}
    if name.startswith('port of '):
        out.add(name[8:])
    return out


def extract_entities(text, nodes):
    low = text.lower()
    spacy_ents = {e.text.lower() for e in _nlp(text).ents if e.label_ in ('ORG', 'GPE', 'LOC', 'FAC')} if _nlp else set()
    found = []
    for n in nodes:
        for a in _aliases(n):
            if re.search(r'\b' + re.escape(a) + r'\b', low):
                via = 'spaCy' if any(a in c or c in a for c in spacy_ents) else 'name match'
                found.append({'id': n['id'], 'name': n['name'], 'type': n['type'], 'via': via})
                break
    if not found:
        by_id = {n['id']: n for n in nodes}
        for region, ids in REGIONS.items():
            if region in low:
                found += [{'id': i, 'name': by_id[i]['name'], 'type': 'Port', 'via': f'region: {region}'} for i in ids if i in by_id]
    return found


def ripple(graph, source, severity, decay=DECAY, max_hops=MAX_HOPS):
    """Downstream BFS. Returns {node_id: {'hops': h, 'risk': severity * decay**h}}."""
    adj = {}
    for e in graph['edges']:
        if e['type'] in FLOW:
            adj.setdefault(e['source'], []).append(e['target'])
    hops, queue = {source: 0}, [source]
    for u in queue:
        if hops[u] >= max_hops:
            continue
        for v in adj.get(u, []):
            if v not in hops:
                hops[v] = hops[u] + 1
                queue.append(v)
    return {i: {'hops': h, 'risk': severity * decay ** h} for i, h in hops.items()}
