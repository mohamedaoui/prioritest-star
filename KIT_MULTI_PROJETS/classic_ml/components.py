"""Picklable building blocks of classic_ml/train_classic.py (kept in a module so saved models can be reloaded).

* prepare(X)   : log(x+1) on the 20 metrics. With history columns (42 inputs: 20 current metrics, 20 previous-release
                 metrics, previous bug label, "new class" flag) it returns log1p(current), log1p(current) - log1p(prev),
                 prev_bug, is_new, then log1p of any git process metric that follows. Stateless, so it can never leak anything between train and test.
* TorchMLP     : small PyTorch MLP with the scikit-learn interface, trained on the GPU when one is available.
"""
import numpy as np
import torch
from sklearn.base import BaseEstimator, ClassifierMixin

N_METRICS = 20


def prepare(X):
    X = np.asarray(X, dtype=float)
    cur = np.log1p(X[:, :N_METRICS])
    if X.shape[1] == N_METRICS:
        return cur
    prev = np.log1p(X[:, N_METRICS:2 * N_METRICS])
    flags = X[:, 2 * N_METRICS:2 * N_METRICS + 2]                 # prev_bug, is_new
    extra = np.log1p(np.clip(X[:, 2 * N_METRICS + 2:], 0, None))  # git process metrics (counts / days), if any
    return np.hstack([cur, cur - prev, flags, extra])


class TorchMLP(ClassifierMixin, BaseEstimator):
    def __init__(self, hidden=64, layers=2, dropout=0.1, lr=1e-3, weight_decay=1e-4, epochs=200, batch_size=256,
                 pos_weight=1.0, device='cuda', random_state=42):
        self.hidden, self.layers, self.dropout = hidden, layers, dropout
        self.lr, self.weight_decay, self.epochs, self.batch_size = lr, weight_decay, epochs, batch_size
        self.pos_weight, self.device, self.random_state = pos_weight, device, random_state

    def _dev(self):
        return self.device if (self.device != 'cuda' or torch.cuda.is_available()) else 'cpu'

    def fit(self, X, y):
        torch.manual_seed(self.random_state); dev = self._dev()
        X = torch.as_tensor(np.asarray(X, dtype=np.float32), device=dev)
        y = torch.as_tensor(np.asarray(y, dtype=np.float32), device=dev)
        mods, d = [], X.shape[1]
        for _ in range(self.layers):
            mods += [torch.nn.Linear(d, self.hidden), torch.nn.ReLU(), torch.nn.Dropout(self.dropout)]; d = self.hidden
        self.net_ = torch.nn.Sequential(*mods, torch.nn.Linear(d, 1)).to(dev)
        opt = torch.optim.AdamW(self.net_.parameters(), lr=self.lr, weight_decay=self.weight_decay)
        loss_fn = torch.nn.BCEWithLogitsLoss(pos_weight=torch.tensor([self.pos_weight], device=dev))
        g = torch.Generator(device='cpu').manual_seed(self.random_state); n = len(y)
        for _ in range(self.epochs):
            self.net_.train()
            for idx in torch.randperm(n, generator=g).split(self.batch_size):
                idx = idx.to(dev); opt.zero_grad()
                loss_fn(self.net_(X[idx]).squeeze(1), y[idx]).backward(); opt.step()
        self.net_.eval().cpu()               # stored on CPU: the saved model loads anywhere
        self.classes_ = np.array([0, 1])
        return self

    def predict_proba(self, X):
        with torch.no_grad():
            p = torch.sigmoid(self.net_(torch.as_tensor(np.asarray(X, dtype=np.float32))).squeeze(1)).numpy()
        return np.c_[1 - p, p]

    def predict(self, X):
        return (self.predict_proba(X)[:, 1] >= .5).astype(int)
