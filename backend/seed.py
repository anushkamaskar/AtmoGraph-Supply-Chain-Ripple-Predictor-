"""Load database/data/seed_graph.json into Neo4j (wipes existing nodes).  Run: py -m backend.seed"""
from .store import Neo4jStore

if __name__ == '__main__':
    st = Neo4jStore()
    st.seed(reset=True)
    g = st.graph()
    print(f"Loaded {len(g['nodes'])} nodes and {len(g['edges'])} relationships into Neo4j")
