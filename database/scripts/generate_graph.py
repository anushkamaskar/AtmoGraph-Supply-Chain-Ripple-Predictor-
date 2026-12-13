"""Generate database/data/seed_graph.json (fictional companies, real port names)."""
import json
from pathlib import Path

PORTS = [('P_SHA','Port of Shanghai','CN'),('P_SZX','Port of Shenzhen','CN'),('P_SIN','Port of Singapore','SG'),
         ('P_RTM','Port of Rotterdam','NL'),('P_HAM','Port of Hamburg','DE'),('P_ANR','Port of Antwerp','BE'),
         ('P_LAX','Port of Los Angeles','US'),('P_NYC','Port of New York','US'),('P_DXB','Port of Dubai','AE'),
         ('P_BOM','Port of Mumbai','IN')]
SUPPLIERS = [('S01','Sinotech Components','CN','P_SHA'),('S02','Shenzhen Circuits Ltd','CN','P_SZX'),
             ('S03','EuroSemi GmbH','DE','P_HAM'),('S04','Nordic Display AB','SE','P_RTM'),
             ('S05','Pacific Chips Pte','SG','P_SIN'),('S06','Gulf Metals LLC','AE','P_DXB'),
             ('S07','Mumbai Plastics','IN','P_BOM'),('S08','Antwerp Chemicals','BE','P_ANR'),
             ('S09','Yangtze Batteries','CN','P_SHA'),('S10','Delta Sensors Co','CN','P_SZX'),
             ('S11','Rhine Alloys GmbH','DE','P_HAM'),('S12','Nordic Glass AB','SE','P_RTM')]
MANUFACTURERS = [('M01','AmeriTech Electronics','US','Consumer Electronics'),('M02','Atlantic Devices Inc','US','Consumer Electronics'),
                 ('M03','Pacific Gadgets Corp','US','Consumer Electronics'),('M04','AutoDrive Systems','US','Automotive'),
                 ('M05','Liberty Motors','US','Automotive'),('M06','MedTech Instruments','US','Healthcare'),
                 ('M07','HomeSmart Appliances','US','Home Appliances'),('M08','GridPower Equipment','US','Energy')]
ROUTES = [('P_SHA','P_LAX',14),('P_SZX','P_LAX',15),('P_SHA','P_SIN',7),('P_SZX','P_SIN',5),('P_SIN','P_DXB',9),
          ('P_SIN','P_RTM',25),('P_DXB','P_RTM',16),('P_BOM','P_DXB',5),('P_BOM','P_RTM',20),('P_RTM','P_NYC',11),
          ('P_HAM','P_NYC',12),('P_ANR','P_NYC',11),('P_RTM','P_HAM',1),('P_RTM','P_ANR',1)]
DELIVERS = [('P_LAX','M01'),('P_LAX','M03'),('P_LAX','M04'),('P_LAX','M07'),('P_NYC','M02'),('P_NYC','M04'),
            ('P_NYC','M05'),('P_NYC','M06'),('P_NYC','M08')]
SUPPLIES = [('S01','M01',5000,30),('S01','M03',3000,30),('S02','M01',2500,28),('S02','M03',3500,28),('S05','M01',2000,21),
            ('S05','M03',1500,21),('S09','M03',2200,30),('S09','M07',1000,30),('S10','M02',1200,28),('S03','M04',1200,21),
            ('S03','M06',900,21),('S04','M02',1500,18),('S12','M02',800,18),('S06','M05',1100,24),('S11','M05',1400,21),
            ('S07','M07',1300,26),('S08','M06',700,20),('S08','M08',900,20),('S11','M08',800,21),('S09','M02',1500,30)]

nodes = [dict(id=i, name=n, type='Port', country=c) for i, n, c in PORTS]
nodes += [dict(id=i, name=n, type='Supplier', country=c) for i, n, c, _ in SUPPLIERS]
nodes += [dict(id=i, name=n, type='Manufacturer', country=c, industry=ind) for i, n, c, ind in MANUFACTURERS]
edges = [dict(source=s, target=p, type='SHIPS_VIA', transit_days=2) for s, _, _, p in SUPPLIERS]
edges += [dict(source=a, target=b, type='ROUTE', transit_days=d) for a, b, d in ROUTES]
edges += [dict(source=p, target=m, type='DELIVERS_TO', transit_days=3) for p, m in DELIVERS]
edges += [dict(source=s, target=m, type='SUPPLIES', volume=v, lead_time_days=d) for s, m, v, d in SUPPLIES]
out = Path(__file__).resolve().parent.parent / 'data' / 'seed_graph.json'
out.write_text(json.dumps({'nodes': nodes, 'edges': edges}, indent=1), encoding='utf8')
print(f'{len(nodes)} nodes, {len(edges)} edges -> {out}')
