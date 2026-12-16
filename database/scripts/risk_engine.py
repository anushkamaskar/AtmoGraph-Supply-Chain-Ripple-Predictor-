"""Risk engine: record a disruption in Neo4j and ripple its risk downstream.

Other modules (NLP, backend) can import apply_disruption() directly:
    from risk_engine import get_driver, apply_disruption
"""
import os
import re
import uuid
from pathlib import Path

from dotenv import load_dotenv
from neo4j import GraphDatabase

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")

DECAY = 0.7      # risk kept per hop downstream (0.7 -> 30% weaker each hop)
MAX_HOPS = 4

# keyword -> (disruption type, severity 0..1). Highest matching severity wins.
KEYWORDS = {
    "strike": ("strike", 0.7),
    "closure": ("closure", 0.8),
    "closed": ("closure", 0.8),
    "fire": ("fire", 0.8),
    "storm": ("storm", 0.6),
    "typhoon": ("storm", 0.7),
    "earthquake": ("earthquake", 0.9),
    "shortage": ("shortage", 0.5),
    "sanction": ("sanction", 0.6),
    "delay": ("delay", 0.4),
    "congestion": ("congestion", 0.4),
}


def get_driver():
    password = os.getenv("NEO4J_PASSWORD")
    if not password:
        raise SystemExit("NEO4J_PASSWORD is not set. Create database/.env from .env.example.")
    return GraphDatabase.driver(
        os.getenv("NEO4J_URI", "bolt://localhost:7687"),
        auth=(os.getenv("NEO4J_USER", "neo4j"), password),
    )


def classify(text):
    """Return (disruption_type, severity) from keywords in the text."""
    low = text.lower()
    hits = [v for k, v in KEYWORDS.items() if k in low]
    return max(hits, key=lambda v: v[1]) if hits else ("unknown", 0.5)


def load_entities(session):
    result = session.run(
        "MATCH (n) WHERE n:Port OR n:Supplier OR n:Manufacturer "
        "RETURN n.id AS id, n.name AS name, labels(n)[0] AS type"
    )
    return [dict(r) for r in result]


def _aliases(name, node_type):
    out = {name.lower()}
    if node_type == "Port" and name.lower().startswith("port of "):
        out.add(name[8:].lower())          # "Port of Rotterdam" -> "rotterdam"
    return out


def extract_entities(text, entities):
    """Find graph entities mentioned in the text (simple name matching)."""
    low = text.lower()
    found = []
    for e in entities:
        for alias in _aliases(e["name"], e["type"]):
            if re.search(r"\b" + re.escape(alias) + r"\b", low):
                found.append(e)
                break
    return found


def apply_disruption(session, entity_id, dtype, severity, description=""):
    """Create a Disruption node, mark the entity at risk, ripple risk downstream.

    Returns a list of dicts: the downstream nodes that were affected.
    """
    did = f"D_{uuid.uuid4().hex[:8]}"
    session.run(
        """
        MATCH (e {id: $eid}) WHERE e:Port OR e:Supplier OR e:Manufacturer
        MERGE (d:Disruption {id: $did})
        SET d.type = $dtype, d.description = $desc, d.severity = $sev, d.date = date()
        MERGE (d)-[:AFFECTS]->(e)
        SET e.risk_score = CASE WHEN coalesce(e.risk_score, 0.0) < $sev
                                THEN $sev ELSE e.risk_score END
        """,
        eid=entity_id, did=did, dtype=dtype, desc=description, sev=severity,
    ).consume()

    rows = session.run(
        f"""
        MATCH (src {{id: $eid}})
        MATCH path = (src)-[:ROUTE|DELIVERS_TO|SUPPLIES|SHIPS_VIA*1..{MAX_HOPS}]->(n)
        WHERE n:Port OR n:Supplier OR n:Manufacturer
        WITH n, min(length(path)) AS hops
        WITH n, hops, $sev * ($decay ^ hops) AS r
        SET n.risk_score = CASE WHEN coalesce(n.risk_score, 0.0) < r
                                THEN r ELSE n.risk_score END
        RETURN n.name AS name, labels(n)[0] AS type, hops,
               round(n.risk_score * 100) / 100 AS risk
        ORDER BY hops, name
        """,
        eid=entity_id, sev=severity, decay=DECAY,
    )
    return [dict(r) for r in rows]


def reset_risk(session):
    session.run(
        "MATCH (n) WHERE n:Port OR n:Supplier OR n:Manufacturer SET n.risk_score = 0.0"
    ).consume()
    session.run("MATCH (d:Disruption) DETACH DELETE d").consume()


def top_risks(session, limit=10):
    rows = session.run(
        "MATCH (n) WHERE (n:Port OR n:Supplier OR n:Manufacturer) AND n.risk_score > 0 "
        "RETURN n.name AS name, labels(n)[0] AS type, "
        "round(n.risk_score * 100) / 100 AS risk ORDER BY risk DESC, name LIMIT $limit",
        limit=limit,
    )
    return [dict(r) for r in rows]
