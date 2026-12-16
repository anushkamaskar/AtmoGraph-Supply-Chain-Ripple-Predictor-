// Countries
UNWIND [
  {code:'CN', name:'China'}, {code:'DE', name:'Germany'}, {code:'NL', name:'Netherlands'},
  {code:'SE', name:'Sweden'}, {code:'US', name:'United States'}, {code:'SG', name:'Singapore'}
] AS c
MERGE (n:Country {code:c.code}) SET n.name = c.name;

// Industries
UNWIND ['Consumer Electronics', 'Automotive'] AS i
MERGE (:Industry {name:i});

// Ports
UNWIND [
  {id:'P_RTM', name:'Port of Rotterdam', cc:'NL'}, {id:'P_HAM', name:'Port of Hamburg', cc:'DE'},
  {id:'P_SHA', name:'Port of Shanghai', cc:'CN'}, {id:'P_SIN', name:'Port of Singapore', cc:'SG'},
  {id:'P_LAX', name:'Port of Los Angeles', cc:'US'}, {id:'P_NYC', name:'Port of New York', cc:'US'}
] AS p
MERGE (n:Port {id:p.id}) SET n.name = p.name, n.country_code = p.cc, n.risk_score = 0.0
WITH n, p MATCH (c:Country {code:p.cc}) MERGE (n)-[:LOCATED_IN]->(c);

// Suppliers
UNWIND [
  {id:'S001', name:'Sinotech Components', cc:'CN', cap:8000, lead:30},
  {id:'S002', name:'EuroSemi GmbH', cc:'DE', cap:5000, lead:21},
  {id:'S003', name:'Nordic Display AB', cc:'SE', cap:3000, lead:18},
  {id:'S004', name:'Shenzhen Circuits Ltd', cc:'CN', cap:6000, lead:28}
] AS s
MERGE (n:Supplier {id:s.id})
SET n.name = s.name, n.country_code = s.cc, n.capacity_units = s.cap, n.lead_time_days = s.lead, n.risk_score = 0.0
WITH n, s MATCH (c:Country {code:s.cc}) MERGE (n)-[:LOCATED_IN]->(c);

// Manufacturers
UNWIND [
  {id:'M001', name:'AmeriTech Electronics', cc:'US', cap:10000, ind:'Consumer Electronics'},
  {id:'M002', name:'Atlantic Devices Inc', cc:'US', cap:7000, ind:'Consumer Electronics'},
  {id:'M003', name:'AutoDrive Systems', cc:'US', cap:5000, ind:'Automotive'}
] AS m
MERGE (n:Manufacturer {id:m.id})
SET n.name = m.name, n.country_code = m.cc, n.capacity_units = m.cap, n.risk_score = 0.0
WITH n, m
MATCH (c:Country {code:m.cc}) MERGE (n)-[:LOCATED_IN]->(c)
WITH n, m MATCH (i:Industry {name:m.ind}) MERGE (n)-[:BELONGS_TO]->(i);

// SUPPLIES
UNWIND [
  {s:'S001', m:'M001', vol:5000, lead:30}, {s:'S002', m:'M001', vol:2000, lead:21},
  {s:'S003', m:'M002', vol:1500, lead:18}, {s:'S004', m:'M002', vol:3000, lead:28},
  {s:'S002', m:'M003', vol:1200, lead:21}, {s:'S001', m:'M003', vol:2500, lead:30}
] AS r
MATCH (a:Supplier {id:r.s}), (b:Manufacturer {id:r.m})
MERGE (a)-[x:SUPPLIES]->(b) SET x.volume = r.vol, x.lead_time_days = r.lead;

// SHIPS_VIA (supplier -> origin port)
UNWIND [
  {s:'S001', p:'P_SHA'}, {s:'S002', p:'P_HAM'}, {s:'S003', p:'P_RTM'}, {s:'S004', p:'P_SHA'}
] AS r
MATCH (a:Supplier {id:r.s}), (p:Port {id:r.p}) MERGE (a)-[:SHIPS_VIA]->(p);

// ROUTE (port -> port)
UNWIND [
  {a:'P_SHA', b:'P_LAX', d:14}, {a:'P_SHA', b:'P_SIN', d:7}, {a:'P_SIN', b:'P_RTM', d:25},
  {a:'P_HAM', b:'P_NYC', d:12}, {a:'P_RTM', b:'P_NYC', d:11}, {a:'P_HAM', b:'P_RTM', d:1}
] AS r
MATCH (a:Port {id:r.a}), (b:Port {id:r.b})
MERGE (a)-[x:ROUTE]->(b) SET x.transit_days = r.d;

// DELIVERS_TO (destination port -> manufacturer)
UNWIND [
  {p:'P_LAX', m:'M001'}, {p:'P_LAX', m:'M003'}, {p:'P_NYC', m:'M002'}, {p:'P_NYC', m:'M001'}
] AS r
MATCH (p:Port {id:r.p}), (m:Manufacturer {id:r.m}) MERGE (p)-[:DELIVERS_TO]->(m);
