// Manual demo queries for Neo4j Browser (Week 2)

// 1. Mark a disruption at Rotterdam
MATCH (p:Port {id:'P_RTM'})
MERGE (d:Disruption {id:'D_DEMO'})
SET d.type='strike', d.severity=0.7, d.description='Port strike', d.date=date()
MERGE (d)-[:AFFECTS]->(p)
SET p.risk_score = 0.7;

// 2. Ripple: everything downstream of Rotterdam with decayed risk
MATCH (src:Port {id:'P_RTM'})
MATCH path = (src)-[:ROUTE|DELIVERS_TO|SUPPLIES|SHIPS_VIA*1..4]->(n)
WHERE n:Port OR n:Supplier OR n:Manufacturer
WITH n, min(length(path)) AS hops
RETURN n.name AS name, labels(n)[0] AS type, hops, round(0.7 * (0.7 ^ hops) * 100) / 100 AS risk
ORDER BY hops;

// 3. Highest-risk nodes
MATCH (n) WHERE n.risk_score > 0
RETURN n.name, labels(n)[0] AS type, n.risk_score ORDER BY n.risk_score DESC;

// 4. Show disruptions and what they affect
MATCH (d:Disruption)-[:AFFECTS]->(e) RETURN d, e;

// 5. Reset
MATCH (n) WHERE n:Port OR n:Supplier OR n:Manufacturer SET n.risk_score = 0.0;
MATCH (d:Disruption) DETACH DELETE d;
