MATCH (n) RETURN labels(n)[0] AS type, count(*) AS total ORDER BY type;
MATCH (:Port {id:'P_RTM'})-[:ROUTE*0..3]->(:Port)-[:DELIVERS_TO]->(m:Manufacturer) RETURN DISTINCT m.name AS affected_manufacturer;
