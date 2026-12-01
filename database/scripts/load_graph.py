"""Load constraints and seed data into Neo4j, then run verification queries.

Usage (from the repo root):
    pip install neo4j python-dotenv
    copy database/.env.example database/.env   (then edit the password)
    python database/scripts/load_graph.py
"""
import os
from pathlib import Path

from dotenv import load_dotenv
from neo4j import GraphDatabase

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")

URI = os.getenv("NEO4J_URI", "bolt://localhost:7687")
USER = os.getenv("NEO4J_USER", "neo4j")
PASSWORD = os.getenv("NEO4J_PASSWORD")
if not PASSWORD:
    raise SystemExit("NEO4J_PASSWORD is not set. Create database/.env from .env.example.")


def statements(path: Path):
    lines = [ln for ln in path.read_text(encoding="utf-8").splitlines()
             if not ln.strip().startswith("//")]
    return [s.strip() for s in "\n".join(lines).split(";") if s.strip()]


def main():
    with GraphDatabase.driver(URI, auth=(USER, PASSWORD)) as driver:
        driver.verify_connectivity()
        print(f"Connected to {URI}")
        with driver.session() as session:
            for name in ("01_constraints.cypher", "02_seed_data.cypher"):
                stmts = statements(ROOT / "cypher" / name)
                for stmt in stmts:
                    session.run(stmt).consume()
                print(f"Ran {name} ({len(stmts)} statements)")
            print("\nNode counts:")
            for rec in session.run(
                "MATCH (n) RETURN labels(n)[0] AS type, count(*) AS total ORDER BY type"
            ):
                print(f"  {rec['type']}: {rec['total']}")
            print("\nManufacturers hit by a Rotterdam disruption:")
            for rec in session.run(
                "MATCH (:Port {id:'P_RTM'})-[:ROUTE*0..3]->(:Port)-[:DELIVERS_TO]->(m:Manufacturer) "
                "RETURN DISTINCT m.name AS name"
            ):
                print(f"  - {rec['name']}")


if __name__ == "__main__":
    main()
