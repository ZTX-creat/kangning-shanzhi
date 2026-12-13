"""Offline ranking benchmarks. Run with `python -m backend.experiment --data ...`.

The known-item benchmark compares Popular, ItemCF, UserCF, implicit ALS, BPR and
NeuMF-style NCF on one identical binary training matrix, one identical candidate
set and one identical evaluation-user set.  BPR and NCF are implemented with
NumPy/SciPy only; sampled negatives are used for training, never for evaluation.
"""

from __future__ import annotations

import argparse
import json
import platform
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from time import perf_counter
from typing import Callable

import numpy as np
import pandas as pd
import scipy
from scipy.sparse import csr_matrix
from scipy.special import expit
import threadpoolctl
from threadpoolctl import threadpool_limits


START = "2010-01-01"
END = "2011-01-01"
K = 10
SEED = 202612
KEYS = ["user_id", "recipe_id"]

ALS_CONFIG = {
    "family": "matrix-factorization",
    "loss": "weighted implicit least squares",
    "dimensions": 16,
    "iterations": 8,
    "confidence": 21.0,
    "regularization": 0.2,
    "seed": SEED,
}

BPR_CONFIG = {
    "family": "matrix-factorization",
    "loss": "BPR pairwise logistic",
    "dimensions": 32,
    "epochs": 60,
    "batch_size": 8192,
    "learning_rate": 0.002,
    "regularization": 0.0001,
    "optimizer": "Adam",
    "negative_sampling": "1 uniform unobserved item per positive pair",
    "seed": SEED,
}

NCF_CONFIG = {
    "family": "neural-collaborative-filtering",
    "architecture": "NeuMF (GMF + MLP)",
    "loss": "BCEWithLogits",
    "gmf_dimensions": 8,
    "mlp_dimensions": 16,
    "mlp_layers": [32, 16, 8],
    "epochs": 40,
    "pairs_per_epoch": 50000,
    "batch_size": 1024,
    "negatives_per_positive": 4,
    "learning_rate": 0.001,
    "weight_decay": 0.000001,
    "optimizer": "Adam",
    "negative_sampling": "4 uniform unobserved items per positive pair",
    "seed": SEED,
}

CONTENT_CONFIG = {
    "family": "content-based",
    "features": "TF-IDF cosine over PP_recipes ingredient_ids",
    "idf": "log((1 + train_items) / (1 + document_frequency))",
    "normalization": "l2",
}

WARM_MODELS = ("Popular", "ItemCF", "UserCF", "ALS", "BPR", "NCF")


def interactions(source: Path) -> pd.DataFrame:
    frame = pd.read_csv(source, usecols=[*KEYS, "date", "rating"], parse_dates=["date"])
    if frame.isna().any().any() or not pd.api.types.is_datetime64_any_dtype(frame.date):
        raise ValueError(f"Invalid ID, rating or date in {source.name}")
    return frame


def matrix(events: pd.DataFrame, users: pd.Index, recipes: pd.Index) -> csr_matrix:
    rows = users.get_indexer(events.user_id)
    cols = recipes.get_indexer(events.recipe_id)
    valid = (rows >= 0) & (cols >= 0)
    result = csr_matrix(
        (np.ones(valid.sum(), dtype=np.float32), (rows[valid], cols[valid])),
        shape=(len(users), len(recipes)),
    )
    result.data.fill(1)
    return result


@dataclass
class Fold:
    positive: csr_matrix
    seen: csr_matrix
    users: np.ndarray
    truth: csr_matrix
    train_ids: pd.Index
    candidate_ids: pd.Index


def build_fold(
    history: pd.DataFrame, future: pd.DataFrame, *, cold: bool, min_support: int = 20
) -> Fold:
    """The full dataset is supplied for warm, the official train/test files for cold."""
    before = history[history.date < START]
    positive = before[before.rating >= 4].drop_duplicates(KEYS)
    counts = positive.recipe_id.value_counts()
    train_ids = counts[counts >= (1 if cold else min_support)].index.sort_values()
    positive = positive[positive.recipe_id.isin(train_ids)]
    people = pd.Index(positive.user_id.unique()).sort_values()
    train = matrix(positive, people, train_ids)

    if cold:
        if history.recipe_id.isin(future.recipe_id).any():
            raise ValueError("Cold-start test recipes overlap training recipes")
        candidate_ids = pd.Index(future.recipe_id.unique()).sort_values()
    else:
        candidate_ids = train_ids

    seen = matrix(before, people, candidate_ids)
    held = future[(future.date >= START) & (future.date < END) & (future.rating >= 4)]
    relevant = matrix(held, people, candidate_ids)
    relevant = relevant - relevant.multiply(seen)
    relevant.eliminate_zeros()
    selected = np.flatnonzero((train.getnnz(1) >= 3) & (relevant.getnnz(1) > 0))
    if not len(selected):
        raise ValueError("No users with enough history and eligible held-out positives")
    return Fold(train, seen[selected], selected, relevant[selected], train_ids, candidate_ids)


def top_k(scores: np.ndarray, seen: csr_matrix, k: int = K) -> np.ndarray:
    """Rank ties by increasing recipe ID. -1 denotes a missing recommendation."""
    scores = np.array(scores, dtype=np.float32, copy=True)
    scores[seen.nonzero()] = -np.inf
    top = np.argsort(-scores, axis=1, kind="stable")[:, :k].copy()
    top[~np.isfinite(np.take_along_axis(scores, top, axis=1))] = -1
    return top


def metrics(ranking: np.ndarray, truth: csr_matrix) -> dict:
    valid = ranking >= 0
    rows = np.repeat(np.arange(len(ranking)), ranking.shape[1])
    values = truth[rows, ranking.clip(min=0).ravel()]
    hits = np.asarray(values, dtype=np.float64).reshape(ranking.shape) * valid
    length = truth.getnnz(1)
    k = ranking.shape[1]
    discount = 1 / np.log2(2 + np.arange(k))
    ideal = discount.cumsum()[np.minimum(k, length) - 1]
    return {
        "recall": float(np.mean(hits.sum(axis=1) / length)),
        "precision": float(hits.mean()),
        "ndcg": float(np.mean((hits @ discount) / ideal)),
        "coverage": len(np.unique(ranking[valid])) / truth.shape[1],
        "hits": int(hits.sum()),
    }


def normalize(rows: csr_matrix) -> csr_matrix:
    norms = np.sqrt(rows.multiply(rows).sum(axis=1).A1)
    return rows.multiply((1 / np.maximum(norms, 1e-12))[:, None]).tocsr()


def neighbors(query: csr_matrix, all_rows: csr_matrix, exclude: np.ndarray) -> csr_matrix:
    overlap = (query @ all_rows.T).tocsr()
    overlap.sort_indices()
    for row, self_index in enumerate(exclude):
        span = slice(overlap.indptr[row], overlap.indptr[row + 1])
        weights = overlap.data[span]
        weights[overlap.indices[span] == self_index] = 0
        if len(weights) > 80:
            weights[np.argsort(-weights, kind="stable")[80:]] = 0
    overlap.eliminate_zeros()
    return overlap


def implicit_als(train: csr_matrix) -> tuple[np.ndarray, np.ndarray]:
    """Weighted implicit least squares with shared Gram matrix and batched solves."""
    dimensions = int(ALS_CONFIG["dimensions"])
    confidence = float(ALS_CONFIG["confidence"])
    regularization = float(ALS_CONFIG["regularization"])
    rng = np.random.default_rng(int(ALS_CONFIG["seed"]))
    items = rng.normal(scale=0.01, size=(train.shape[1], dimensions))
    transposed = train.T.tocsr()

    def solve(rows: csr_matrix, factors: np.ndarray) -> np.ndarray:
        gram = factors.T @ factors + np.eye(dimensions) * regularization
        outer = np.einsum("ij,ik->ijk", factors, factors).reshape(len(factors), -1)
        result = np.empty((rows.shape[0], dimensions))
        for offset in range(0, len(result), 2048):
            block = rows[offset:offset + 2048]
            lhs = gram + confidence * (block @ outer).reshape(-1, dimensions, dimensions)
            rhs = (1 + confidence) * (block @ factors)
            result[offset:offset + len(lhs)] = np.linalg.solve(lhs, rhs[..., None])[..., 0]
        return result

    for _ in range(int(ALS_CONFIG["iterations"])):
        people = solve(train, items)
        items = solve(transposed, people)
    return people, items


# ---------------------------------------------------------------------------
# Shared sampling / optimisation helpers for the NumPy BPR and NCF models.


def _positive_pairs(train: csr_matrix) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Return the (user, item) coordinates of every training positive."""
    counts = np.diff(train.indptr)
    users = np.repeat(np.arange(train.shape[0], dtype=np.int64), counts)
    items = train.indices.astype(np.int64, copy=True)
    if not len(users):
        raise ValueError("Training matrix has no positive interactions")
    keys = users * np.int64(train.shape[1]) + items
    keys.sort()
    return users, items, keys


def _in_sorted(keys: np.ndarray, sorted_keys: np.ndarray) -> np.ndarray:
    if sorted_keys.size == 0:
        return np.zeros(keys.shape, dtype=bool)
    position = np.searchsorted(sorted_keys, keys)
    clipped = np.minimum(position, sorted_keys.size - 1)
    return (position < sorted_keys.size) & (sorted_keys[clipped] == keys)


def _sample_negatives(
    rng: np.random.Generator,
    users: np.ndarray,
    n_items: int,
    positive_keys: np.ndarray,
    count: int,
) -> np.ndarray:
    """Uniform negatives that are not positive for the corresponding user."""
    negatives = rng.integers(0, n_items, size=(len(users), count), dtype=np.int64)
    flat = negatives.reshape(-1)
    grid = np.repeat(users, count)
    for _ in range(64):
        keys = grid * np.int64(n_items) + flat
        rejected = _in_sorted(keys, positive_keys)
        if not rejected.any():
            return negatives
        flat[rejected] = rng.integers(0, n_items, size=int(rejected.sum()), dtype=np.int64)
    raise ValueError("Could not sample a valid negative item for every user")


def _unique_rows(index: np.ndarray, values: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    unique, inverse = np.unique(index, return_inverse=True)
    totals = np.zeros((len(unique), values.shape[1]), dtype=values.dtype)
    np.add.at(totals, inverse, values)
    return unique, totals


class _Adam:
    """Small Adam optimiser that accepts sparse row updates for embeddings."""

    def __init__(self, params: dict[str, np.ndarray], learning_rate: float):
        self.params = params
        self.learning_rate = float(learning_rate)
        self.beta1 = 0.9
        self.beta2 = 0.999
        self.epsilon = 1e-8
        self.steps = 0
        self.first = {key: np.zeros_like(value) for key, value in params.items()}
        self.second = {key: np.zeros_like(value) for key, value in params.items()}

    def step(self, gradients: dict) -> None:
        self.steps += 1
        correction1 = 1 - self.beta1 ** self.steps
        correction2 = 1 - self.beta2 ** self.steps
        for key, gradient in gradients.items():
            param = self.params[key]
            if isinstance(gradient, tuple):
                rows, values = gradient
                first = self.beta1 * self.first[key][rows] + (1 - self.beta1) * values
                second = self.beta2 * self.second[key][rows] + (1 - self.beta2) * values * values
                self.first[key][rows] = first
                self.second[key][rows] = second
                update = (first / correction1) / (np.sqrt(second / correction2) + self.epsilon)
                param[rows] -= self.learning_rate * update
            else:
                first = self.beta1 * self.first[key] + (1 - self.beta1) * gradient
                second = self.beta2 * self.second[key] + (1 - self.beta2) * gradient * gradient
                self.first[key] = first
                self.second[key] = second
                update = (first / correction1) / (np.sqrt(second / correction2) + self.epsilon)
                param -= self.learning_rate * update


@dataclass
class BPRModel:
    user_factors: np.ndarray
    item_factors: np.ndarray
    config: dict
    train_seconds: float
    final_loss: float
    losses: list[float]


def train_bpr(
    train: csr_matrix, config: dict | None = None, **overrides
) -> BPRModel:
    """Matrix factorisation trained with the BPR pairwise logistic objective."""
    options = {**BPR_CONFIG, **(config or {}), **overrides}
    dimensions = int(options["dimensions"])
    epochs = int(options["epochs"])
    batch_size = int(options["batch_size"])
    learning_rate = float(options["learning_rate"])
    regularization = float(options["regularization"])
    seed = int(options["seed"])
    if min(dimensions, epochs, batch_size) <= 0:
        raise ValueError("BPR dimensions, epochs and batch size must be positive")

    train = train.tocsr()
    users, items, positive_keys = _positive_pairs(train)
    n_users, n_items = train.shape
    rng = np.random.default_rng(seed)
    factors = {
        "users": rng.normal(scale=0.1, size=(n_users, dimensions)),
        "items": rng.normal(scale=0.1, size=(n_items, dimensions)),
    }
    optimiser = _Adam(factors, learning_rate)
    steps_per_epoch = max(1, int(np.ceil(len(users) / batch_size)))
    losses: list[float] = []
    start = perf_counter()

    for _ in range(epochs):
        epoch_loss = 0.0
        epoch_size = 0
        for _ in range(steps_per_epoch):
            picked = rng.integers(0, len(users), size=batch_size)
            user_ids = users[picked]
            positive_ids = items[picked]
            negative_ids = _sample_negatives(
                rng, user_ids, n_items, positive_keys, 1
            )[:, 0]

            user = factors["users"][user_ids]
            positive = factors["items"][positive_ids]
            negative = factors["items"][negative_ids]
            difference = np.einsum("ij,ij->i", user, positive) - np.einsum(
                "ij,ij->i", user, negative
            )
            epoch_loss += float(np.logaddexp(0.0, -difference).sum())
            epoch_size += len(user_ids)

            # d/d(difference) of log(1 + exp(-difference)).
            slope = -expit(-difference)
            user_grad = slope[:, None] * (positive - negative)
            positive_grad = slope[:, None] * user
            negative_grad = -slope[:, None] * user
            user_grad += regularization * user
            positive_grad += regularization * positive
            negative_grad += regularization * negative

            user_rows, user_values = _unique_rows(user_ids, user_grad)
            item_rows, item_values = _unique_rows(
                np.concatenate([positive_ids, negative_ids]),
                np.vstack([positive_grad, negative_grad]),
            )
            optimiser.step(
                {"users": (user_rows, user_values), "items": (item_rows, item_values)}
            )
        losses.append(epoch_loss / epoch_size)

    elapsed = perf_counter() - start
    options["dimensions"] = dimensions
    options["epochs"] = epochs
    options["batch_size"] = batch_size
    options["learning_rate"] = learning_rate
    options["regularization"] = regularization
    options["seed"] = seed
    return BPRModel(
        factors["users"], factors["items"], options, elapsed, losses[-1], losses
    )


def bpr_scores(model: BPRModel, users: np.ndarray) -> np.ndarray:
    return model.user_factors[np.asarray(users)] @ model.item_factors.T


@dataclass
class NCFModel:
    params: dict[str, np.ndarray]
    config: dict
    train_seconds: float
    final_loss: float
    losses: list[float]
    n_users: int
    n_items: int


def _ncf_forward(
    params: dict[str, np.ndarray],
    users: np.ndarray,
    items: np.ndarray,
    *,
    gmf_dimensions: int,
    mlp_dimensions: int,
) -> tuple[np.ndarray, dict]:
    gmf = params["Pg"][users] * params["Qg"][items]
    x1 = np.concatenate([params["Pm"][users], params["Qm"][items]], axis=1)
    a1 = x1 @ params["W1"] + params["b1"]
    h1 = np.maximum(a1, 0.0)
    a2 = h1 @ params["W2"] + params["b2"]
    h2 = np.maximum(a2, 0.0)
    a3 = h2 @ params["W3"] + params["b3"]
    h3 = np.maximum(a3, 0.0)
    z = np.concatenate([gmf, h3], axis=1)
    logits = z @ params["w4"] + params["b4"]
    cache = {
        "x1": x1,
        "a1": a1,
        "h1": h1,
        "a2": a2,
        "h2": h2,
        "a3": a3,
        "h3": h3,
        "z": z,
        "Pg_users": params["Pg"][users],
        "Qg_items": params["Qg"][items],
    }
    return logits, cache


def _ncf_loss_and_gradients(
    params: dict[str, np.ndarray],
    users: np.ndarray,
    items: np.ndarray,
    labels: np.ndarray,
    *,
    gmf_dimensions: int,
    mlp_dimensions: int,
    weight_decay: float,
) -> tuple[float, dict]:
    logits, cache = _ncf_forward(
        params,
        users,
        items,
        gmf_dimensions=gmf_dimensions,
        mlp_dimensions=mlp_dimensions,
    )
    target = labels.astype(np.float64)
    loss = float(
        np.mean(
            np.maximum(logits, 0.0)
            - logits * target
            + np.log1p(np.exp(-np.abs(logits)))
        )
    )
    delta = (expit(logits) - target) / len(logits)

    dgmf = delta[:, None] * params["w4"][None, :gmf_dimensions]
    dh3 = delta[:, None] * params["w4"][None, gmf_dimensions:]

    dW4 = cache["z"].T @ delta
    db4 = delta.sum()
    dW3 = cache["h2"].T @ (dh3 * (cache["a3"] > 0))
    db3 = (dh3 * (cache["a3"] > 0)).sum(axis=0)
    dh2 = (dh3 * (cache["a3"] > 0)) @ params["W3"].T
    da2 = dh2 * (cache["a2"] > 0)
    dW2 = cache["h1"].T @ da2
    db2 = da2.sum(axis=0)
    dh1 = da2 @ params["W2"].T
    da1 = dh1 * (cache["a1"] > 0)
    dW1 = cache["x1"].T @ da1
    db1 = da1.sum(axis=0)
    dx1 = da1 @ params["W1"].T

    dPg = dgmf * cache["Qg_items"]
    dQg = dgmf * cache["Pg_users"]
    dPm = dx1[:, :mlp_dimensions]
    dQm = dx1[:, mlp_dimensions:]

    user_rows, dPg_rows = _unique_rows(users, dPg)
    _, dPm_rows = _unique_rows(users, dPm)
    item_rows, dQg_rows = _unique_rows(items, dQg)
    _, dQm_rows = _unique_rows(items, dQm)

    gradients = {
        "Pg": (user_rows, dPg_rows),
        "Pm": (user_rows, dPm_rows),
        "Qg": (item_rows, dQg_rows),
        "Qm": (item_rows, dQm_rows),
        "W1": dW1 + weight_decay * params["W1"],
        "b1": db1,
        "W2": dW2 + weight_decay * params["W2"],
        "b2": db2,
        "W3": dW3 + weight_decay * params["W3"],
        "b3": db3,
        "w4": dW4 + weight_decay * params["w4"],
        "b4": db4,
    }
    return loss, gradients


def train_ncf(
    train: csr_matrix, config: dict | None = None, **overrides
) -> NCFModel:
    """Small NeuMF (GMF + MLP) trained with BCE on sampled positive/negative pairs."""
    options = {**NCF_CONFIG, **(config or {}), **overrides}
    gmf_dimensions = int(options["gmf_dimensions"])
    mlp_dimensions = int(options["mlp_dimensions"])
    layers = [int(value) for value in options["mlp_layers"]]
    epochs = int(options["epochs"])
    pairs_per_epoch = int(options["pairs_per_epoch"])
    batch_size = int(options["batch_size"])
    negatives = int(options["negatives_per_positive"])
    learning_rate = float(options["learning_rate"])
    weight_decay = float(options["weight_decay"])
    seed = int(options["seed"])
    if min([gmf_dimensions, mlp_dimensions, epochs, pairs_per_epoch, batch_size, negatives, *layers]) <= 0:
        raise ValueError("NCF dimensions, epochs, batch size and negatives must be positive")
    if len(layers) != 3:
        raise ValueError("NCF expects exactly three MLP hidden layers")

    train = train.tocsr()
    users, items, positive_keys = _positive_pairs(train)
    n_users, n_items = train.shape
    rng = np.random.default_rng(seed)

    def glorot(fan_in: int, fan_out: int) -> np.ndarray:
        limit = np.sqrt(6.0 / (fan_in + fan_out))
        return rng.uniform(-limit, limit, size=(fan_in, fan_out))

    params = {
        "Pg": rng.normal(scale=0.01, size=(n_users, gmf_dimensions)),
        "Qg": rng.normal(scale=0.01, size=(n_items, gmf_dimensions)),
        "Pm": rng.normal(scale=0.01, size=(n_users, mlp_dimensions)),
        "Qm": rng.normal(scale=0.01, size=(n_items, mlp_dimensions)),
        "W1": glorot(2 * mlp_dimensions, layers[0]),
        "b1": np.zeros(layers[0]),
        "W2": glorot(layers[0], layers[1]),
        "b2": np.zeros(layers[1]),
        "W3": glorot(layers[1], layers[2]),
        "b3": np.zeros(layers[2]),
        "w4": glorot(gmf_dimensions + layers[2], 1)[:, 0],
        "b4": np.zeros(1),
    }
    optimiser = _Adam(params, learning_rate)
    steps_per_epoch = max(1, int(np.ceil(pairs_per_epoch / batch_size)))
    losses: list[float] = []
    start = perf_counter()

    for _ in range(epochs):
        epoch_loss = 0.0
        epoch_size = 0
        for step in range(steps_per_epoch):
            size = min(batch_size, pairs_per_epoch - step * batch_size)
            picked = rng.integers(0, len(users), size=size)
            user_ids = users[picked]
            positive_ids = items[picked]
            negative_ids = _sample_negatives(
                rng, user_ids, n_items, positive_keys, negatives
            )
            batch_users = np.concatenate(
                [user_ids, np.repeat(user_ids, negatives)]
            )
            batch_items = np.concatenate([positive_ids, negative_ids.reshape(-1)])
            labels = np.concatenate(
                [np.ones(size), np.zeros(size * negatives)]
            )
            loss, gradients = _ncf_loss_and_gradients(
                params,
                batch_users,
                batch_items,
                labels,
                gmf_dimensions=gmf_dimensions,
                mlp_dimensions=mlp_dimensions,
                weight_decay=weight_decay,
            )
            optimiser.step(gradients)
            epoch_loss += loss * size
            epoch_size += size
        losses.append(epoch_loss / epoch_size)

    elapsed = perf_counter() - start
    options["gmf_dimensions"] = gmf_dimensions
    options["mlp_dimensions"] = mlp_dimensions
    options["mlp_layers"] = layers
    options["epochs"] = epochs
    options["pairs_per_epoch"] = pairs_per_epoch
    options["batch_size"] = batch_size
    options["negatives_per_positive"] = negatives
    options["learning_rate"] = learning_rate
    options["weight_decay"] = weight_decay
    options["seed"] = seed
    return NCFModel(params, options, elapsed, losses[-1], losses, n_users, n_items)


def ncf_scores(
    model: NCFModel, users: np.ndarray, *, user_batch: int = 256, item_batch: int = 1024
) -> np.ndarray:
    users = np.asarray(users, dtype=np.int64)
    scores = np.empty((len(users), model.n_items), dtype=np.float32)
    gmf_dimensions = int(model.config["gmf_dimensions"])
    mlp_dimensions = int(model.config["mlp_dimensions"])
    for offset in range(0, len(users), user_batch):
        user_ids = users[offset:offset + user_batch]
        for start in range(0, model.n_items, item_batch):
            item_ids = np.arange(start, min(start + item_batch, model.n_items))
            grid_users = np.repeat(user_ids, len(item_ids))
            grid_items = np.tile(item_ids, len(user_ids))
            logits, _ = _ncf_forward(
                model.params,
                grid_users,
                grid_items,
                gmf_dimensions=gmf_dimensions,
                mlp_dimensions=mlp_dimensions,
            )
            scores[offset:offset + len(user_ids), start:start + len(item_ids)] = expit(
                logits
            ).reshape(len(user_ids), len(item_ids))
    return scores


@dataclass
class WarmModel:
    name: str
    config: dict
    train_seconds: float
    final_loss: float | None
    score: Callable[[np.ndarray], np.ndarray]

    def rank(self, fold: Fold) -> np.ndarray:
        rankings = []
        for offset in range(0, len(fold.users), 128):
            span = slice(offset, offset + 128)
            ids = fold.users[span]
            rankings.append(top_k(self.score(ids), fold.seen[span]))
        return np.vstack(rankings)


def fit_warm(fold: Fold, method: str, config: dict | None = None) -> WarmModel:
    """Fit one warm-start model on the fold's shared binary training matrix."""
    train = fold.positive
    start = perf_counter()
    final_loss: float | None = None

    if method == "Popular":
        popularity = train.sum(0).A1.copy()
        model_config = {"family": "popularity", "score": "training positive user count"}

        def score(ids: np.ndarray) -> np.ndarray:
            return np.broadcast_to(popularity, (len(ids), train.shape[1]))

    elif method == "ItemCF":
        normalized = normalize(train.T.tocsr())
        graph = neighbors(normalized, normalized, np.arange(train.shape[1]))
        model_config = {
            "family": "neighborhood",
            "similarity": "cosine",
            "max_neighbors": 80,
            "score": "sum of similarities to the user's positive items",
        }

        def score(ids: np.ndarray) -> np.ndarray:
            return (train[ids] @ graph.T).toarray()

    elif method == "UserCF":
        normalized = normalize(train)
        model_config = {
            "family": "neighborhood",
            "similarity": "cosine",
            "max_neighbors": 80,
            "score": "sum of positive items of the most similar users",
        }

        def score(ids: np.ndarray) -> np.ndarray:
            return (neighbors(normalized[ids], normalized, ids) @ train).toarray()

    elif method == "ALS":
        people, items = implicit_als(train)
        model_config = dict(ALS_CONFIG)

        def score(ids: np.ndarray) -> np.ndarray:
            return people[ids] @ items.T

    elif method == "BPR":
        model = train_bpr(train, config=config)
        factors = model.user_factors
        item_factors = model.item_factors
        model_config = dict(model.config)
        final_loss = model.final_loss

        def score(ids: np.ndarray) -> np.ndarray:
            return factors[ids] @ item_factors.T

    elif method == "NCF":
        model = train_ncf(train, config=config)
        model_config = dict(model.config)
        final_loss = model.final_loss

        def score(ids: np.ndarray) -> np.ndarray:
            return ncf_scores(model, ids)

    else:
        raise ValueError(f"Unknown method {method}")

    elapsed = perf_counter() - start
    return WarmModel(method, model_config, elapsed, final_loss, score)


def warm_ranking(fold: Fold, method: str, config: dict | None = None) -> np.ndarray:
    return fit_warm(fold, method, config=config).rank(fold)


def ingredient_matrix(recipes: pd.Series, ids: pd.Index) -> csr_matrix:
    features = recipes.loc[ids].map(json.loads)
    lengths = features.str.len().to_numpy()
    indices = np.concatenate(features.to_numpy()).astype(np.int32)
    return csr_matrix(
        (np.ones(len(indices), np.float32), indices, np.r_[0, lengths.cumsum()]),
        shape=(len(ids), int(indices.max()) + 1),
    )


def cold_ranking(fold: Fold, ingredients: pd.Series) -> np.ndarray:
    count = len(fold.train_ids)
    features = ingredient_matrix(ingredients, fold.train_ids.append(fold.candidate_ids))
    features.sum_duplicates()
    features.data.fill(1)
    idf = 1 + np.log((1 + count) / (1 + features[:count].sum(0).A1))
    features = normalize(features.multiply(idf).tocsr())
    profiles = normalize(fold.positive[fold.users] @ features[:count])
    scores = (profiles @ features[count:].T).toarray()
    return top_k(scores, fold.seen)


def _environment() -> dict:
    return {
        "python": platform.python_version(),
        "numpy": np.__version__,
        "scipy": scipy.__version__,
        "pandas": pd.__version__,
        "threadpoolctl": threadpoolctl.__version__,
        "blas_threads": 1,
    }


def evaluate(fold: Fold, ingredients: pd.Series | None = None) -> dict:
    cold = ingredients is not None
    models = []
    split_start = perf_counter()
    for name in (["Content"] if cold else list(WARM_MODELS)):
        start = perf_counter()
        if cold:
            ranking = cold_ranking(fold, ingredients)
            model_config = dict(CONTENT_CONFIG)
            train_seconds = 0.0
            final_loss = None
        else:
            model = fit_warm(fold, name)
            ranking = model.rank(fold)
            model_config = model.config
            train_seconds = model.train_seconds
            final_loss = model.final_loss
        elapsed = perf_counter() - start
        result = {
            "name": name,
            **metrics(ranking, fold.truth),
            "seconds": round(elapsed, 3),
            "train_seconds": round(train_seconds, 3),
            "total_seconds": round(elapsed, 3),
            "config": model_config,
        }
        if final_loss is not None:
            result["train_loss"] = round(float(final_loss), 6)
        models.append(result)
        print(name, result, flush=True)
    return {
        "title": "新菜冷启动" if cold else "已知菜品排序",
        "description": (
            "沿用原训练集与测试集的菜谱划分，仅使用 2010 年前已发布的菜谱。按用户历史偏好与新菜食材的相似度排序。"
            if cold else
            "使用 2010 年前的高评分记录训练，预测 2010 年的新偏好。候选菜谱至少有 20 位用户给过高分，排除本人已评价的菜。"
            "Popular、ItemCF、UserCF、ALS、BPR、NCF 使用同一训练矩阵、同一评测用户和同一完整候选集。"
        ),
        "train_interactions": fold.positive.nnz,
        "train_users": fold.positive.shape[0],
        "users": len(fold.users),
        "items": fold.positive.shape[1],
        "candidates": len(fold.candidate_ids),
        "positives": fold.truth.nnz,
        "runtime_seconds": round(perf_counter() - split_start, 3),
        "models": models,
    }


def protocol() -> dict:
    return {
        "split": "temporal holdout",
        "train_window": f"date < {START}, rating >= 4, duplicate user/item pairs removed",
        "evaluation_window": f"{START} <= date < {END}, rating >= 4",
        "warm_candidates": "all training recipes with >= 20 distinct positive users",
        "cold_candidates": "all test recipes that are absent from the cold training split",
        "ranking_depth": K,
        "seen_items_excluded": True,
        "tie_break": "ascending recipe_id",
        "warm_fairness": (
            "Popular, ItemCF, UserCF, ALS, BPR and NCF share the identical binary "
            "training matrix, evaluation users and complete candidate set; every "
            "model scores all candidates."
        ),
        "negative_sampling": (
            "Used only while fitting BPR/NCF. Evaluation never samples negatives and "
            "never truncates the candidate set."
        ),
        "hyperparameter_selection": (
            "Configurations fixed a priori from common implicit-feedback defaults; "
            "no grid search against the 2010 evaluation window."
        ),
        "timing": (
            "seconds/total_seconds = fit + full-candidate scoring + ranking for one "
            "model; train_seconds = fit only. CSV loading, fold construction and "
            "metric aggregation are excluded."
        ),
        "blas_threads": 1,
        "seed": SEED,
    }


def run(data: Path) -> dict:
    overall_start = perf_counter()
    raw = interactions(data / "RAW_interactions.csv")
    report = {
        "dataset": "Food.com",
        "total_interactions": len(raw),
        "total_users": raw.user_id.nunique(),
        "total_items": raw.recipe_id.nunique(),
        "cutoff": START,
        "end_exclusive": END,
        "k": K,
        "seed": SEED,
        "min_rating": 4,
        "min_history": 3,
        "warm": evaluate(build_fold(raw, raw, cold=False)),
    }
    del raw
    recipes = pd.read_csv(data / "RAW_recipes.csv", usecols=["id", "submitted"],
                          parse_dates=["submitted"])
    available = recipes.loc[recipes.submitted < START, "id"]
    train = interactions(data / "interactions_train.csv")
    test = interactions(data / "interactions_test.csv")
    fold = build_fold(train[train.recipe_id.isin(available)],
                      test[test.recipe_id.isin(available)], cold=True)
    ingredients = pd.read_csv(data / "PP_recipes.csv", usecols=["id", "ingredient_ids"],
                              index_col="id")
    report["cold"] = evaluate(fold, ingredients.ingredient_ids)
    report["environment"] = _environment()
    report["protocol"] = protocol()
    report["generated_at"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    report["total_runtime_seconds"] = round(perf_counter() - overall_start, 3)
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, required=True, help="Directory of Food.com CSVs")
    args = parser.parse_args()
    with threadpool_limits(limits=1, user_api="blas"):
        report = run(args.data)
    target = Path(__file__).with_name("experiment_report.json")
    content = json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False)
    temp = target.with_suffix(".json.tmp")
    temp.write_text(content + "\n", encoding="utf-8")
    temp.replace(target)
