# AtmoGraph: setup and run (Windows PowerShell, from the repo root)

## 1. Python environment (use Python 3.12)
```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1      # if blocked: Set-ExecutionPolicy -Scope Process Bypass
pip install -r requirements.txt
```

## 2. Load the graph into Neo4j (Neo4j must be Running; database\.env must hold your password)
```powershell
python -m backend.seed
```
This replaces everything in the database with the 30-node, 55-relationship supply chain.

## 3. Start the backend
```powershell
python -m uvicorn backend.main:app --reload
```
API docs: http://127.0.0.1:8000/docs  |  health: http://127.0.0.1:8000/health
If Neo4j is down the backend falls back to an in-memory copy of the same graph (/health shows which one is used).

## 4. Start the dashboard (second terminal)
```powershell
cd frontend
npm install
npm run dev
```
Open http://localhost:5173

## 5. Train the GNN and enable spaCy (optional but recommended; third terminal, venv active)
```powershell
pip install -r requirements-ml.txt
python -m spacy download en_core_web_sm
python -m ml.train
```
Restart the backend afterwards. /health then shows `model: gnn` and the spaCy NLP mode.

## Endpoints
GET / · GET /health · GET /api/graph · GET /api/state · GET /api/ripple/{node_id}?severity=0.7 · POST /api/news {"text": "..."} · POST /api/reset · WebSocket /ws
