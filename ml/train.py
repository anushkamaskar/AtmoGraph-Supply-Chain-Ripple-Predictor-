"""Train the GNN on simulated disruptions.  Run from the repo root:  py -m ml.train"""
import json
from pathlib import Path

import numpy as np
import torch
from torch_geometric.data import Data
from torch_geometric.loader import DataLoader

from . import simulate as sim
from .model import RippleGNN

HERE = Path(__file__).resolve().parent
GRAPH = json.loads((HERE.parent / 'database' / 'data' / 'seed_graph.json').read_text(encoding='utf8'))


def main(n=4000, epochs=60, seed=7):
    rng = np.random.default_rng(seed)
    torch.manual_seed(seed)
    ids, idx = sim.index(GRAPH)
    ei = torch.tensor(sim.edge_index(GRAPH, idx))
    data = []
    for _ in range(n):
        src, sev, dur = int(rng.integers(len(ids))), float(rng.uniform(.3, 1)), float(rng.uniform(7, 120))
        data.append(Data(x=torch.tensor(sim.features(GRAPH, idx, src, sev, dur)), edge_index=ei,
                         y=torch.tensor(sim.simulate(GRAPH, idx, src, sev, dur) / sim.MAX_DELAY)))
    cut = int(.8 * n)
    train, val = DataLoader(data[:cut], batch_size=64, shuffle=True), DataLoader(data[cut:], batch_size=256)
    model = RippleGNN()
    opt, lossf = torch.optim.Adam(model.parameters(), lr=3e-3), torch.nn.MSELoss()
    for ep in range(1, epochs + 1):
        model.train()
        tot = 0.0
        for b in train:
            opt.zero_grad()
            loss = lossf(model(b.x, b.edge_index), b.y)
            loss.backward()
            opt.step()
            tot += loss.item() * b.num_graphs
        if ep == 1 or ep % 10 == 0:
            print(f'epoch {ep:3d}  train MSE {tot / cut:.5f}')
    model.eval()
    errs, ys = [], []
    with torch.no_grad():
        for b in val:
            errs.append((model(b.x, b.edge_index) - b.y).abs().flatten())
            ys.append(b.y.flatten())
    mae = torch.cat(errs).mean().item() * sim.MAX_DELAY
    y = torch.cat(ys) * sim.MAX_DELAY
    base = (y - y.mean()).abs().mean().item()
    print(f'Validation MAE: {mae:.2f} days   (baseline "always predict the mean": {base:.2f} days)')
    torch.save(model.state_dict(), HERE / 'model.pt')
    (HERE / 'meta.json').write_text(json.dumps({'val_mae_days': round(mae, 3), 'baseline_mae_days': round(base, 3),
                                                'scenarios': n, 'epochs': epochs, 'nodes': len(ids)}, indent=1))
    print('Saved ml/model.pt and ml/meta.json')


if __name__ == '__main__':
    main()
