"""Delay prediction: uses the trained GNN (ml/model.pt) if available, else the simulator."""
from pathlib import Path

import numpy as np

from ml import simulate as sim

MODEL = Path(__file__).resolve().parent.parent / 'ml' / 'model.pt'


class Predictor:
    def __init__(self):
        self.model, self.mode = None, 'simulator (no trained GNN found; run py -m ml.train)'
        try:
            import torch
            from ml.model import RippleGNN
            if MODEL.exists():
                m = RippleGNN()
                m.load_state_dict(torch.load(MODEL, map_location='cpu'))
                m.eval()
                self.torch, self.model, self.mode = torch, m, 'gnn'
        except Exception as ex:
            self.mode = f'simulator (GNN unavailable: {type(ex).__name__})'

    def predict(self, graph, source, severity, duration):
        """Returns {horizon_days: {node_id: predicted_delay_days}} (nodes under 0.05 days are dropped)."""
        ids, idx = sim.index(graph)
        if self.model is not None:
            x = sim.features(graph, idx, idx[source], severity, duration)
            ei = sim.edge_index(graph, idx)
            with self.torch.no_grad():
                y = self.model(self.torch.tensor(x), self.torch.tensor(ei)).numpy() * sim.MAX_DELAY
        else:
            y = sim.simulate(graph, idx, idx[source], severity, duration)
        return {h: {ids[k]: round(float(y[k, j]), 1) for k in range(len(ids)) if y[k, j] > 0.05}
                for j, h in enumerate(sim.HORIZONS)}
