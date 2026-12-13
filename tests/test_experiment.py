import json
import unittest
from pathlib import Path

try:
    import numpy as np
    import pandas as pd
    from scipy.sparse import csr_matrix
    from threadpoolctl import threadpool_limits
except ImportError as exc:
    raise unittest.SkipTest("Offline benchmark dependencies are not installed") from exc

from backend.experiment import (
    Fold,
    bpr_scores,
    build_fold,
    cold_ranking,
    metrics,
    ncf_scores,
    top_k,
    train_bpr,
    train_ncf,
    warm_ranking,
)


def events(rows):
    frame = pd.DataFrame(rows, columns=["user_id", "recipe_id", "rating", "date"])
    frame["date"] = pd.to_datetime(frame.date)
    return frame


def toy_matrix():
    """Six users, twelve items and exactly three positives per user."""
    rows = np.repeat(np.arange(6), 3)
    cols = np.array(
        [[0, 1, 2], [1, 2, 3], [3, 4, 5], [5, 6, 7], [7, 8, 9], [9, 10, 11]]
    ).ravel()
    return csr_matrix(
        (np.ones(len(rows), dtype=np.float32), (rows, cols)), shape=(6, 12)
    )


def toy_fold(train):
    empty = csr_matrix((6, 12))
    return Fold(
        positive=train,
        seen=empty,
        users=np.arange(6),
        truth=train,
        train_ids=pd.Index(range(12)),
        candidate_ids=pd.Index(range(12)),
    )


BPR_TEST_CONFIG = {
    "dimensions": 4,
    "epochs": 4,
    "batch_size": 16,
    "learning_rate": 0.01,
    "regularization": 0.0001,
    "seed": 7,
}

NCF_TEST_CONFIG = {
    "gmf_dimensions": 4,
    "mlp_dimensions": 4,
    "mlp_layers": [8, 4, 2],
    "epochs": 3,
    "pairs_per_epoch": 24,
    "batch_size": 8,
    "negatives_per_positive": 2,
    "learning_rate": 0.001,
    "seed": 7,
}


class RecommendationBenchmarkTests(unittest.TestCase):
    def setUp(self):
        self.history = events([
            (1, 10, 5, "2009-04-01"),
            (1, 11, 4, "2009-04-02"),
            (1, 12, 5, "2009-12-31"),
            (1, 13, 2, "2009-06-01"),
            (2, 13, 5, "2009-01-01"),
            (2, 14, 5, "2009-05-01"),
            (2, 15, 5, "2009-05-02"),
            (2, 16, 5, "2009-05-03"),
            (3, 19, 5, "2010-01-01"),
        ])
        self.future = events([
            (1, 13, 5, "2010-01-02"),
            (1, 14, 4, "2010-01-01"),
            (1, 15, 4, "2011-01-01"),
            (1, 16, 3, "2010-02-02"),
            (1, 19, 4, "2010-01-03"),
        ])

    def test_holdout_excludes_future_history_low_ratings_and_known_dishes(self):
        fold = build_fold(self.history, self.future, cold=False, min_support=1)
        self.assertEqual(fold.positive.shape, (2, 7))
        self.assertEqual(fold.positive.nnz, 7)
        self.assertEqual(fold.users.tolist(), [0])
        self.assertEqual(fold.truth.nonzero()[1].tolist(), [4])
        self.assertEqual(fold.seen.nonzero()[1].tolist(), [0, 1, 2, 3])
        for name in ["Popular", "UserCF", "ItemCF", "ALS"]:
            with self.subTest(model=name), threadpool_limits(1):
                ranking = warm_ranking(fold, name)[0]
                self.assertEqual(set(ranking[ranking >= 0]), {4, 5, 6})

    def test_cold_start_uses_only_new_recipes(self):
        with self.assertRaisesRegex(ValueError, "overlap"):
            build_fold(self.history, self.future, cold=True)
        cold = events([(1, 40, 5, "2010-03-01"), (2, 30, 1, "2010-02-01")])
        fold = build_fold(self.history, cold, cold=True)
        ingredients = pd.Series({
            10: "[4]", 11: "[4, 5]", 12: "[5]", 13: "[6]", 14: "[7]",
            15: "[8]", 16: "[9]", 30: "[6]", 40: "[4, 5]",
        })
        self.assertEqual(fold.candidate_ids.tolist(), [30, 40])
        self.assertEqual(cold_ranking(fold, ingredients).tolist(), [[1, 0]])

    def test_ties_and_missing_recommendations(self):
        seen = csr_matrix(np.array([[1, 0, 0], [1, 1, 0]]))
        ranking = top_k(np.ones((2, 3)), seen, 2)
        self.assertEqual(ranking.tolist(), [[1, 2], [2, -1]])
        results = metrics(ranking, csr_matrix(np.array([[0, 0, 1], [1, 0, 1]])))
        self.assertEqual(results["hits"], 2)
        self.assertEqual(results["recall"], 0.75)
        self.assertEqual(results["precision"], 0.5)
        self.assertEqual(results["coverage"], 2 / 3)
        second = 1 / np.log2(3)
        self.assertAlmostEqual(results["ndcg"], (second + 1 / (1 + second)) / 2)

    def test_bpr_is_seeded_and_ranks_the_full_candidate_range(self):
        train = toy_matrix()
        config = dict(BPR_TEST_CONFIG)
        with threadpool_limits(1):
            first = train_bpr(train, config=config)
            second = train_bpr(train, config=config)
            other_seed = train_bpr(train, config={**config, "seed": 8})
            scores = bpr_scores(first, np.arange(6))
            ranking = top_k(scores, csr_matrix((6, 12)), 10)
        self.assertEqual(first.user_factors.shape, (6, 4))
        self.assertEqual(first.item_factors.shape, (12, 4))
        self.assertEqual(scores.shape, (6, 12))
        self.assertEqual(ranking.shape, (6, 10))
        self.assertTrue((ranking >= 0).all())
        self.assertTrue((ranking < 12).all())
        self.assertTrue(np.isfinite(first.final_loss))
        self.assertEqual(first.config["loss"], "BPR pairwise logistic")
        self.assertEqual(first.config["negative_sampling"],
                         "1 uniform unobserved item per positive pair")
        self.assertEqual(first.config["seed"], 7)
        np.testing.assert_array_equal(first.user_factors, second.user_factors)
        np.testing.assert_array_equal(first.item_factors, second.item_factors)
        self.assertFalse(np.array_equal(first.user_factors, other_seed.user_factors))

    def test_ncf_is_seeded_and_uses_the_same_candidate_universe(self):
        train = toy_matrix()
        config = dict(NCF_TEST_CONFIG)
        with threadpool_limits(1):
            first = train_ncf(train, config=config)
            second = train_ncf(train, config=config)
            other_seed = train_ncf(train, config={**config, "seed": 8})
            scores = ncf_scores(first, np.arange(6))
            ranking = top_k(scores, csr_matrix((6, 12)), 10)
        self.assertEqual(scores.shape, (6, 12))
        self.assertEqual(ranking.shape, (6, 10))
        self.assertTrue((ranking >= 0).all())
        self.assertTrue((ranking < 12).all())
        self.assertTrue(np.isfinite(scores).all())
        self.assertTrue(((scores >= 0) & (scores <= 1)).all())
        self.assertTrue(np.isfinite(first.final_loss))
        self.assertEqual(first.config["loss"], "BCEWithLogits")
        self.assertEqual(first.config["negatives_per_positive"], 2)
        self.assertEqual(first.config["seed"], 7)
        for name, value in first.params.items():
            np.testing.assert_array_equal(value, second.params[name])
        self.assertTrue(any(
            not np.array_equal(first.params[name], other_seed.params[name])
            for name in first.params
        ))

    def test_bpr_and_ncf_warm_ranking_share_fold_candidates(self):
        train = toy_matrix()
        fold = toy_fold(train)
        with threadpool_limits(1):
            bpr_ranking = warm_ranking(fold, "BPR", config=BPR_TEST_CONFIG)
            ncf_ranking = warm_ranking(fold, "NCF", config=NCF_TEST_CONFIG)
        self.assertEqual(bpr_ranking.shape, ncf_ranking.shape)
        self.assertEqual(bpr_ranking.shape, (6, 10))
        for ranking in (bpr_ranking, ncf_ranking):
            self.assertTrue((ranking >= 0).all())
            self.assertTrue((ranking < 12).all())
            for row in ranking:
                self.assertEqual(len(set(row.tolist())), 10)

    def test_published_metrics_reconcile_with_hit_counts(self):
        report = json.loads((Path(__file__).parents[1] / "backend" /
                             "experiment_report.json").read_text(encoding="utf-8"))
        for name in ("warm", "cold"):
            split = report[name]
            self.assertLessEqual(split["users"], split["train_users"])
            for model in split["models"]:
                for key in ("precision", "recall", "ndcg", "coverage"):
                    self.assertTrue(0 <= model[key] <= 1)
                expected = model["hits"] / (report["k"] * split["users"])
                self.assertAlmostEqual(model["precision"], expected)

    def test_published_report_documents_deep_models_and_fairness(self):
        path = Path(__file__).parents[1] / "backend" / "experiment_report.json"
        report = json.loads(path.read_text(encoding="utf-8"))
        split = report["warm"]
        models = {model["name"]: model for model in split["models"]}
        self.assertTrue({"ALS", "BPR", "NCF"}.issubset(models))
        self.assertEqual(report["protocol"]["seed"], report["seed"])
        self.assertIn("warm_fairness", report["protocol"])
        self.assertEqual(report["environment"]["blas_threads"], 1)
        for name in ("BPR", "NCF"):
            model = models[name]
            config = model["config"]
            for key in ("family", "loss", "seed", "epochs", "negative_sampling"):
                self.assertIn(key, config)
            self.assertEqual(config["seed"], report["seed"])
            self.assertGreater(model["train_seconds"], 0)
            self.assertGreaterEqual(model["total_seconds"], model["train_seconds"])
            self.assertAlmostEqual(model["seconds"], model["total_seconds"], places=3)
            self.assertGreaterEqual(model["train_loss"], 0)
            expected = model["hits"] / (report["k"] * split["users"])
            self.assertAlmostEqual(model["precision"], expected)


if __name__ == "__main__":
    unittest.main()
