"""BTC-X models: logistic, random forest, LightGBM, GCN, GraphSAGE, EvolveGCN.

Graph models use causal message passing (only neighbours at time <= node step).
Torch is imported lazily so the rest of the package works without it.
"""

from __future__ import annotations

import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

from quantai.btcx.data import (
    TEST_MAX_STEP,
    TEST_MIN_STEP,
    TRAIN_MAX_STEP,
    BtcxGraph,
    node_feature_matrix,
    oriented_edges,
)

NODE_MODELS = ("logistic", "random_forest", "lightgbm")
GNN_MODELS = ("gcn", "graphsage", "evolvegcn")
TREE_MODELS = ("random_forest", "lightgbm")
ALL_MODELS = NODE_MODELS + GNN_MODELS


def _set_torch(seed: int) -> None:
    torch.manual_seed(int(seed))
    np.random.seed(int(seed))
    try:
        torch.set_num_threads(min(4, torch.get_num_threads()))
    except Exception:  # noqa: BLE001
        pass


# ---------------------------------------------------------------------------
# Node-feature models (trees / linear)
# ---------------------------------------------------------------------------

def _registered_masks(graph: BtcxGraph, *, train_end: int = TRAIN_MAX_STEP,
                      eval_start: int = TEST_MIN_STEP) -> tuple[np.ndarray, np.ndarray]:
    if not 1 <= train_end < eval_start <= TEST_MAX_STEP:
        raise ValueError("training and evaluation windows must be chronological and disjoint")
    valid = np.isin(graph.labels, [0, 1])
    train = valid & (graph.step >= 1) & (graph.step <= train_end)
    test = valid & (graph.step >= eval_start) & (graph.step <= TEST_MAX_STEP)
    if set(graph.labels[train]) != {0, 1}:
        raise ValueError("BTC-X training requires both labelled classes")
    if not test.any():
        raise ValueError("BTC-X requires labelled nodes inside the registered test window")
    return train, test


def train_node_model(model_name: str, graph: BtcxGraph, seed: int = 0, *,
                     train_end: int = TRAIN_MAX_STEP, eval_start: int = TEST_MIN_STEP) -> tuple[np.ndarray, np.ndarray]:
    x = node_feature_matrix(graph, include_degree=True)
    y = graph.labels
    train_mask, test_mask = _registered_masks(graph, train_end=train_end, eval_start=eval_start)
    test_idx = np.where(test_mask)[0]
    x_tr, y_tr = x[train_mask], y[train_mask]
    if model_name == "logistic":
        model = Pipeline(
            [
                ("scaler", StandardScaler()),
                ("clf", LogisticRegression(class_weight="balanced", max_iter=1000, C=1.0, random_state=int(seed))),
            ]
        )
    elif model_name == "random_forest":
        model = RandomForestClassifier(
            n_estimators=200,
            max_depth=14,
            min_samples_leaf=4,
            class_weight="balanced_subsample",
            random_state=int(seed),
            n_jobs=-1,
        )
    elif model_name == "lightgbm":
        import lightgbm as lgb

        model = lgb.LGBMClassifier(
            n_estimators=250,
            learning_rate=0.05,
            num_leaves=31,
            min_child_samples=30,
            subsample=0.8,
            subsample_freq=1,
            colsample_bytree=0.8,
            reg_lambda=1.0,
            class_weight="balanced",
            random_state=int(seed),
            n_jobs=1,
            verbose=-1,
            deterministic=True,
            force_row_wise=True,
        )
    else:
        raise ValueError(f"unknown node model: {model_name}")
    model.fit(x_tr, y_tr)
    prob = model.predict_proba(x[test_idx])[:, 1]
    return test_idx, np.asarray(prob, dtype=float)


# ---------------------------------------------------------------------------
# Sparse adjacency helpers
# ---------------------------------------------------------------------------

def _causal_norm_adj(src: np.ndarray, dst: np.ndarray, n_nodes: int, mode: str) -> torch.Tensor:
    """Sparse (N x N) normalized causal adjacency. mode='gcn' (sym + self loops) or 'mean' (row-mean)."""
    if mode == "gcn":
        loop = np.arange(n_nodes, dtype=np.int64)
        # The input has already been temporally oriented; re-adding dst -> src
        # here would leak information from future nodes into earlier messages.
        nonloop = src != dst
        s = np.concatenate([src[nonloop], loop])
        d = np.concatenate([dst[nonloop], loop])
        deg = np.bincount(d, minlength=n_nodes).astype(np.float32)
        norm = 1.0 / np.sqrt(np.maximum(deg[s], 1.0) * np.maximum(deg[d], 1.0))
        indices = torch.tensor(np.vstack([d, s]), dtype=torch.long)
        values = torch.tensor(norm.astype(np.float32))
        return torch.sparse_coo_tensor(indices, values, (n_nodes, n_nodes)).coalesce()
    if mode == "mean":
        if len(src) == 0:
            return torch.sparse_coo_tensor(
                torch.zeros((2, 0), dtype=torch.long), torch.zeros(0), (n_nodes, n_nodes)
            ).coalesce()
        deg = np.bincount(dst, minlength=n_nodes).astype(np.float32)
        norm = 1.0 / np.maximum(deg[dst], 1.0)
        indices = torch.tensor(np.vstack([dst, src]), dtype=torch.long)
        values = torch.tensor(norm.astype(np.float32))
        return torch.sparse_coo_tensor(indices, values, (n_nodes, n_nodes)).coalesce()
    raise ValueError(mode)


def _sm(x: torch.Tensor, a: torch.Tensor) -> torch.Tensor:
    return torch.sparse.mm(a, x)


class GCNNet(nn.Module):
    def __init__(self, n_features: int, hidden: int = 32, dropout: float = 0.2) -> None:
        super().__init__()
        self.lin1 = nn.Linear(n_features, hidden)
        self.lin2 = nn.Linear(hidden, hidden)
        self.head = nn.Linear(hidden, 2)
        self.dropout = dropout

    def forward(self, x: torch.Tensor, adj: torch.Tensor) -> torch.Tensor:
        h = F.relu(_sm(x @ self.lin1.weight.T + self.lin1.bias, adj))
        h = F.dropout(h, p=self.dropout, training=self.training)
        h = F.relu(_sm(h @ self.lin2.weight.T + self.lin2.bias, adj))
        return self.head(h)


class SAGENet(nn.Module):
    def __init__(self, n_features: int, hidden: int = 32, dropout: float = 0.2) -> None:
        super().__init__()
        self.self1 = nn.Linear(n_features, hidden)
        self.neigh1 = nn.Linear(n_features, hidden)
        self.self2 = nn.Linear(hidden, hidden)
        self.neigh2 = nn.Linear(hidden, hidden)
        self.head = nn.Linear(hidden, 2)
        self.dropout = dropout

    def forward(self, x: torch.Tensor, adj: torch.Tensor) -> torch.Tensor:
        ax = _sm(x, adj)
        h = F.relu(self.self1(x) + self.neigh1(ax))
        h = F.dropout(h, p=self.dropout, training=self.training)
        ah = _sm(h, adj)
        h2 = F.relu(self.self2(h) + self.neigh2(ah))
        return self.head(h2)


class EvolveGCNNet(nn.Module):
    """EvolveGCN-O style: GCN weights evolve with a GRU across time steps."""

    def __init__(self, n_features: int, hidden: int = 20, dropout: float = 0.2) -> None:
        super().__init__()
        self.n_features = int(n_features)
        self.hidden = int(hidden)
        self.w1_init = nn.Parameter(torch.randn(hidden, n_features) * 0.1)
        self.w2_init = nn.Parameter(torch.randn(hidden, hidden) * 0.1)
        self.self1 = nn.Linear(n_features, hidden)
        self.self2 = nn.Linear(hidden, hidden)
        self.gru1 = nn.GRUCell(hidden * n_features, hidden * n_features)
        self.gru2 = nn.GRUCell(hidden * hidden, hidden * hidden)
        self.head = nn.Linear(hidden, 2)
        self.dropout = dropout

    def forward(self, x_all: torch.Tensor, step_struct: list[tuple[torch.Tensor, torch.Tensor, torch.Tensor]]) -> torch.Tensor:
        n = x_all.shape[0]
        s1 = self.w1_init.reshape(1, -1)
        s2 = self.w2_init.reshape(1, -1)
        h2_all = torch.zeros((n, self.hidden))
        out_parts: list[torch.Tensor] = []
        node_parts: list[torch.Tensor] = []
        for nodes, a_prev, a_same in step_struct:
            s1 = self.gru1(s1, s1)
            s2 = self.gru2(s2, s2)
            w1 = s1.reshape(self.hidden, self.n_features)
            w2 = s2.reshape(self.hidden, self.hidden)
            x_t = x_all[nodes]
            prev1 = torch.sparse.mm(a_prev, x_all) if a_prev._nnz() > 0 else torch.zeros_like(x_t)
            same1 = torch.sparse.mm(a_same, x_t) if a_same._nnz() > 0 else torch.zeros_like(x_t)
            h1 = F.relu(self.self1(x_t) + (prev1 + same1) @ w1.T)
            h1 = F.dropout(h1, p=self.dropout, training=self.training)
            prev2 = torch.sparse.mm(a_prev, h2_all) if a_prev._nnz() > 0 else torch.zeros_like(h1)
            same2 = torch.sparse.mm(a_same, h1) if a_same._nnz() > 0 else torch.zeros_like(h1)
            h2 = F.relu(self.self2(h1) + (prev2 + same2) @ w2.T)
            logits = self.head(h2)
            out_parts.append(logits)
            node_parts.append(nodes)
            h2_all = h2_all.clone()
            h2_all[nodes] = h2.detach()
        if not out_parts:
            return torch.zeros((n, 2))
        all_nodes = torch.cat(node_parts)
        all_logits = torch.cat(out_parts, dim=0)
        full = torch.zeros((n, 2))
        full = full.index_copy(0, all_nodes, all_logits)
        return full


def _build_step_struct(graph: BtcxGraph, x_all: torch.Tensor) -> list[tuple[torch.Tensor, torch.Tensor, torch.Tensor]]:
    """Per-step (nodes, A_prev, A_same) causal sparse matrices for EvolveGCN."""
    src, dst = oriented_edges(graph)
    step = graph.step
    step_struct: list[tuple[torch.Tensor, torch.Tensor, torch.Tensor]] = []
    for t in range(1, graph.n_steps + 1):
        nodes_np = np.where(step == t)[0]
        if len(nodes_np) == 0:
            continue
        local = np.full(graph.n_nodes, -1, dtype=np.int64)
        local[nodes_np] = np.arange(len(nodes_np))
        nodes_t = torch.tensor(nodes_np, dtype=torch.long)
        # earlier-step incoming edges: src step < t, dst step == t
        m_prev = (step[dst] == t) & (step[src] < t)
        if m_prev.any():
            rows = local[dst[m_prev]]
            cols = src[m_prev]
            deg = np.bincount(rows, minlength=len(nodes_np)).astype(np.float32)
            vals = 1.0 / np.maximum(deg[rows], 1.0)
            a_prev = torch.sparse_coo_tensor(
                torch.tensor(np.vstack([rows, cols]), dtype=torch.long),
                torch.tensor(vals.astype(np.float32)),
                (len(nodes_np), graph.n_nodes),
            ).coalesce()
        else:
            a_prev = torch.sparse_coo_tensor(
                torch.zeros((2, 0), dtype=torch.long), torch.zeros(0), (len(nodes_np), graph.n_nodes)
            ).coalesce()
        m_same = (step[dst] == t) & (step[src] == t)
        if m_same.any():
            rows = local[dst[m_same]]
            cols = local[src[m_same]]
            deg = np.bincount(rows, minlength=len(nodes_np)).astype(np.float32)
            vals = 1.0 / np.maximum(deg[rows], 1.0)
            a_same = torch.sparse_coo_tensor(
                torch.tensor(np.vstack([rows, cols]), dtype=torch.long),
                torch.tensor(vals.astype(np.float32)),
                (len(nodes_np), len(nodes_np)),
            ).coalesce()
        else:
            a_same = torch.sparse_coo_tensor(
                torch.zeros((2, 0), dtype=torch.long), torch.zeros(0), (len(nodes_np), len(nodes_np))
            ).coalesce()
        step_struct.append((nodes_t, a_prev, a_same))
    return step_struct


def train_gnn_model(
    model_name: str,
    graph: BtcxGraph,
    seed: int = 0,
    *,
    epochs: int | None = None,
    hidden: int | None = None,
    lr: float = 0.01,
    train_end: int = TRAIN_MAX_STEP,
    eval_start: int = TEST_MIN_STEP,
) -> tuple[np.ndarray, np.ndarray]:
    """Train GCN / GraphSAGE / EvolveGCN and return (test_idx, illicit probability)."""
    _set_torch(seed)
    y = graph.labels
    train_mask, test_mask = _registered_masks(graph, train_end=train_end, eval_start=eval_start)
    test_idx = np.where(test_mask)[0]
    x_np = node_feature_matrix(graph, include_degree=False).astype(np.float32)
    x = torch.tensor(x_np)
    n_train_ill = max(1, int((y[train_mask] == 1).sum()))
    n_train_lic = max(1, int((y[train_mask] == 0).sum()))
    class_weight = float(n_train_lic / n_train_ill)
    weight = torch.tensor([1.0, class_weight], dtype=torch.float32)
    loss_fn = nn.CrossEntropyLoss(weight=weight)
    train_idx_t = torch.tensor(np.where(train_mask)[0], dtype=torch.long)
    y_t = torch.tensor(y, dtype=torch.long)
    src, dst = oriented_edges(graph)

    if model_name == "gcn":
        adj = _causal_norm_adj(src, dst, graph.n_nodes, "gcn")
        net = GCNNet(graph.n_features, hidden=hidden or 32)
        forward = lambda: net(x, adj)  # noqa: E731
        n_epochs = epochs or 80
    elif model_name == "graphsage":
        adj = _causal_norm_adj(src, dst, graph.n_nodes, "mean")
        net = SAGENet(graph.n_features, hidden=hidden or 32)
        forward = lambda: net(x, adj)  # noqa: E731
        n_epochs = epochs or 80
    elif model_name == "evolvegcn":
        net = EvolveGCNNet(graph.n_features, hidden=hidden or 20)
        step_struct = _build_step_struct(graph, x)
        forward = lambda: net(x, step_struct)  # noqa: E731
        n_epochs = epochs or 30
    else:
        raise ValueError(f"unknown gnn model: {model_name}")

    opt = torch.optim.Adam(net.parameters(), lr=lr, weight_decay=5e-4)
    for _ in range(int(n_epochs)):
        net.train()
        opt.zero_grad()
        logits = forward()
        loss = loss_fn(logits[train_idx_t], y_t[train_idx_t])
        loss.backward()
        opt.step()
    net.eval()
    with torch.no_grad():
        logits = forward()
        prob = torch.softmax(logits, dim=1)[:, 1].cpu().numpy()
    return test_idx, prob[test_idx].astype(float)


def train_and_score(model_name: str, graph: BtcxGraph, seed: int = 0, **kwargs) -> tuple[np.ndarray, np.ndarray]:
    """Unified entry point: returns (test node indices, P(illicit))."""
    if model_name in NODE_MODELS:
        return train_node_model(model_name, graph, seed=seed,
                                **{k: v for k, v in kwargs.items() if k in {"train_end", "eval_start"}})
    if model_name in GNN_MODELS:
        return train_gnn_model(model_name, graph, seed=seed, **kwargs)
    raise ValueError(f"unknown BTC-X model: {model_name}")
