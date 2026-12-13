"""Graph storage: Neo4j (primary) with an in-memory fallback so the demo never dies."""
import json
import os
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / 'database' / '.env')
load_dotenv(ROOT / '.env')
SEED = ROOT / 'database' / 'data' / 'seed_graph.json'
FLOW = ('SHIPS_VIA', 'ROUTE', 'DELIVERS_TO', 'SUPPLIES')


class MemoryStore:
    name = 'memory'

    def __init__(self):
        self.reset()

    def reset(self):
        g = json.loads(SEED.read_text(encoding='utf8'))
        self.nodes = {n['id']: dict(n, risk=0.0) for n in g['nodes']}
        self.edges = g['edges']
        self.disruptions = []

    def graph(self):
        return {'nodes': list(self.nodes.values()), 'edges': self.edges}

    def set_risk(self, risks):
        for i, r in risks.items():
            self.nodes[i]['risk'] = round(max(self.nodes[i]['risk'], r), 3)

    def add_disruption(self, d):
        self.disruptions.append(d)

    def seed(self, reset=True):
        self.reset()


class Neo4jStore:
    name = 'neo4j'

    def __init__(self):
        from neo4j import GraphDatabase
        pw = os.getenv('NEO4J_PASSWORD')
        if not pw:
            raise RuntimeError('NEO4J_PASSWORD is not set (database/.env)')
        self.driver = GraphDatabase.driver(os.getenv('NEO4J_URI', 'bolt://localhost:7687'),
                                           auth=(os.getenv('NEO4J_USER', 'neo4j'), pw))
        self.driver.verify_connectivity()

    def _run(self, q, **p):
        with self.driver.session() as s:
            return [r.data() for r in s.run(q, **p)]

    def graph(self):
        nodes = self._run("MATCH (n) WHERE n:Supplier OR n:Manufacturer OR n:Port "
                          "RETURN n.id AS id, n.name AS name, labels(n)[0] AS type, n.country AS country, "
                          "n.industry AS industry, coalesce(n.risk_score, 0.0) AS risk ORDER BY id")
        edges = self._run("MATCH (a)-[r]->(b) WHERE type(r) IN $t "
                          "RETURN a.id AS source, b.id AS target, type(r) AS type, properties(r) AS props", t=list(FLOW))
        for e in edges:
            e.update(e.pop('props'))
        return {'nodes': nodes, 'edges': edges}

    def set_risk(self, risks):
        rows = [{'id': i, 'risk': round(r, 3)} for i, r in risks.items()]
        self._run("UNWIND $rows AS r MATCH (n {id: r.id}) "
                  "SET n.risk_score = CASE WHEN coalesce(n.risk_score, 0.0) < r.risk THEN r.risk ELSE n.risk_score END", rows=rows)

    def add_disruption(self, d):
        self._run("MATCH (e {id: $eid}) MERGE (d:Disruption {id: $id}) "
                  "SET d.type = $type, d.severity = $severity, d.description = $description, "
                  "d.duration_days = $duration, d.created = datetime() MERGE (d)-[:AFFECTS]->(e)",
                  eid=d['entity_id'], id=d['id'], type=d['type'], severity=d['severity'],
                  description=d['description'], duration=d['duration'])

    def reset(self):
        self._run("MATCH (n) WHERE n:Supplier OR n:Manufacturer OR n:Port SET n.risk_score = 0.0")
        self._run("MATCH (d:Disruption) DETACH DELETE d")

    def seed(self, reset=True):
        g = json.loads(SEED.read_text(encoding='utf8'))
        with self.driver.session() as s:
            if reset:
                s.run('MATCH (n) DETACH DELETE n').consume()
            for t in ('Supplier', 'Manufacturer', 'Port'):
                s.run(f'CREATE CONSTRAINT {t.lower()}_id IF NOT EXISTS FOR (n:{t}) REQUIRE n.id IS UNIQUE').consume()
                rows = [n for n in g['nodes'] if n['type'] == t]
                s.run(f'UNWIND $rows AS r MERGE (n:{t} {{id: r.id}}) '
                      'SET n.name = r.name, n.country = r.country, n.industry = r.industry, n.risk_score = 0.0', rows=rows).consume()
            for t in FLOW:
                rows = [{'source': e['source'], 'target': e['target'],
                         'props': {k: v for k, v in e.items() if k not in ('source', 'target', 'type')}}
                        for e in g['edges'] if e['type'] == t]
                s.run(f'UNWIND $rows AS r MATCH (a {{id: r.source}}), (b {{id: r.target}}) '
                      f'MERGE (a)-[x:{t}]->(b) SET x += r.props', rows=rows).consume()


def get_store():
    if os.getenv('ATMOGRAPH_STORE', '').lower() == 'memory':
        return MemoryStore()
    try:
        return Neo4jStore()
    except Exception as ex:
        print(f'[store] Neo4j unavailable ({ex}); using the in-memory fallback')
        return MemoryStore()
