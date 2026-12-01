
from fastapi import FastAPI, HTTPException
from backend.database import driver

app = FastAPI(
    title="AtmoGraph API",
    description="Supply Chain Ripple Effect Predictor",
    version="1.0.0"
)

@app.get("/")
def home():
    return {
        "message": "Welcome to AtmoGraph",
        "status": "Running"
    }

@app.get("/health")
def health_check():
    try:
        driver.verify_connectivity()
        return {"status": "healthy", "neo4j": "connected"}
    except Exception as e:
        raise HTTPException(status_code=503, detail=str(e))

@app.get("/api/graph")
def get_graph():
    try:
        records, _, _ = driver.execute_query(
            "MATCH (a)-[r]->(b) RETURN a, r, b"
        )

        nodes = {}
        edges = []

        for record in records:
            a = record["a"]
            b = record["b"]
            r = record["r"]

            for node in [a, b]:
                props = dict(node)
                node_id = props.get("id", node.element_id)

                nodes[node_id] = {
                    "id": node_id,
                    "name": props.get("name", "Unknown"),
                    "type": next(iter(node.labels), "Unknown")
                }

            edges.append({
                "source": dict(a).get("id", a.element_id),
                "target": dict(b).get("id", b.element_id),
                "relationship": r.type
            })

        return {
            "nodes": list(nodes.values()),
            "edges": edges
        }

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
