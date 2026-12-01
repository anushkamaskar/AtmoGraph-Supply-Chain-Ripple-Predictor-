# AtmoGraph: Database Layer (Neo4j)

Graph database for the Supply Chain Ripple Effect Predictor. All company names in the sample data are fictional.

## Setup
1. Install and start Neo4j (Desktop or Docker). Bolt URI: `bolt://localhost:7687`.
2. Copy `database/.env.example` to `database/.env` and set your password. Never commit `.env`.
3. Load the data:
   ```bash
   pip install neo4j python-dotenv
   python database/scripts/load_graph.py
   ```
   The scripts use `MERGE`, so re-running them will not create duplicates.

## Schema

### Nodes
| Label | Key properties |
|---|---|
| Supplier | id, name, country_code, capacity_units, lead_time_days, risk_score |
| Manufacturer | id, name, country_code, capacity_units, risk_score |
| Port | id, name, country_code, risk_score |
| Country | code, name |
| Industry | name |
| Disruption | id, type, description, severity, date (created by the NLP module) |

`risk_score` is a float from 0.0 to 1.0. The NLP module updates it and the GNN uses it as a feature.

### Relationships
| Pattern | Properties |
|---|---|
| (Supplier)-[:SUPPLIES]->(Manufacturer) | volume, lead_time_days |
| (Supplier)-[:SHIPS_VIA]->(Port) | |
| (Port)-[:ROUTE]->(Port) | transit_days |
| (Port)-[:DELIVERS_TO]->(Manufacturer) | |
| (Supplier / Manufacturer / Port)-[:LOCATED_IN]->(Country) | |
| (Manufacturer)-[:BELONGS_TO]->(Industry) | |

## For other modules
- **Backend (FastAPI):** connect with the Neo4j Python driver using `NEO4J_URI`, `NEO4J_USER`, `NEO4J_PASSWORD`.
- **NLP / ingestion:** match entities by `id` (or `code` for Country). Create `Disruption` nodes and update `risk_score` with `MERGE` and `SET`.

## Example query: ripple from a port disruption
```cypher
MATCH (:Port {id:'P_RTM'})-[:ROUTE*0..3]->(:Port)-[:DELIVERS_TO]->(m:Manufacturer)
RETURN DISTINCT m.name;
```

## Week 2: Risk updates and ripple effect

`database/scripts/risk_engine.py` records a disruption in the graph and spreads risk downstream.

- `Disruption` nodes are linked to the affected entity: `(:Disruption)-[:AFFECTS]->(entity)`
- The affected node's `risk_score` is raised to the disruption severity
- Risk ripples along `ROUTE`, `DELIVERS_TO`, `SUPPLIES`, `SHIPS_VIA` (up to 4 hops), losing 30% per hop

Run the demo from the `database` folder:
```bash
py scripts\demo_ripple.py --reset
py scripts\demo_ripple.py --text "Dockworkers strike at the Port of Rotterdam"
py scripts\demo_ripple.py --events data\sample_events.json
```

### Hand-off for the NLP module (Member 3)
Output one event per detected disruption and call `apply_disruption`:
```python
from risk_engine import get_driver, apply_disruption
with get_driver() as driver, driver.session() as session:
    apply_disruption(session, "P_RTM", "strike", 0.7, "Dockworkers strike at Rotterdam")
```
Or write a JSON list like `data/sample_events.json` (`entity_id`, `type`, `severity`, `description`).
