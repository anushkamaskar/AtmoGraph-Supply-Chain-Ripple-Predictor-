import torch
from torch import nn
from torch_geometric.nn import SAGEConv


class RippleGNN(nn.Module):
    """GraphSAGE node regression: predicts delay (scaled 0-1) at 30/60/90 days for every node."""

    def __init__(self, f_in=5, hidden=64, out=3, layers=4):
        super().__init__()
        dims = [f_in] + [hidden] * layers
        self.convs = nn.ModuleList([SAGEConv(dims[i], dims[i + 1], aggr='max') for i in range(layers)])
        self.head = nn.Linear(hidden, out)

    def forward(self, x, edge_index):
        for conv in self.convs:
            x = torch.relu(conv(x, edge_index))
        return torch.sigmoid(self.head(x))
