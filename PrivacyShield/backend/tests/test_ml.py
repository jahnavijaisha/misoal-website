"""Focused tests for optional informational ML features and artifact loading."""

from datetime import datetime, timedelta, timezone
import sys
import tempfile
import types
import unittest
import os
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("DATABASE_URL", f"sqlite+pysqlite:///{(Path(tempfile.gettempdir()) / 'privacy-shield-test.db').as_posix()}")
os.environ.setdefault("JWT_SECRET", "test_jwt_secret_that_is_at_least_thirty_two_chars")
os.environ.setdefault("REGISTRATION_KEY", "test_registration_key_that_is_at_least_32_chars")
os.environ.setdefault("PRIVACY_MONITOR_SHARED_SECRET", "test_shared_shield_monitor_secret_over_32_chars")

from app.ml.features import FEATURE_NAMES, extract_event_features
from app.ml.model import ModelUnavailable, _load_cached, get_informational_ml_assessment, load_model
from app.ml.training import (
    SYNTHETIC_LIMITATION, _heldout_metrics, generate_synthetic_rows,
    grouped_train_test_split, train_synthetic_model,
)


class FakeEstimator:
    classes_ = [0, 1]
    n_features_in_ = len(FEATURE_NAMES)

    def decision_function(self, rows):
        return [1.25 for _ in rows]


class ActivityMlTests(unittest.TestCase):
    def fake_training_modules(self, artifact_store):
        class FakePipeline:
            classes_ = [0, 1]
            n_features_in_ = len(FEATURE_NAMES)

            def fit(self, rows, labels):
                self.training_rows = rows
                self.training_labels = labels
                return self

            def predict(self, rows):
                return [int(row[0] > 35) for row in rows]

            def decision_function(self, rows):
                return [1.25 for _ in rows]

        linear = types.ModuleType("sklearn.linear_model")
        linear.LogisticRegression = lambda **_: object()
        pipeline = types.ModuleType("sklearn.pipeline")
        pipeline.make_pipeline = lambda *_: FakePipeline()
        preprocessing = types.ModuleType("sklearn.preprocessing")
        preprocessing.StandardScaler = lambda: object()

        def dump(artifact, path):
            artifact_store[str(path)] = artifact
            Path(path).write_bytes(b"test model artifact")

        joblib = types.ModuleType("joblib")
        joblib.dump = dump
        joblib.load = lambda path: artifact_store.get(str(path)) or next(reversed(artifact_store.values()))
        return {
            "sklearn": types.ModuleType("sklearn"),
            "sklearn.linear_model": linear,
            "sklearn.pipeline": pipeline,
            "sklearn.preprocessing": preprocessing,
            "joblib": joblib,
        }

    def event(self, event_id, service_id, seconds_ago, *, resource="/posts", auth="authenticated", event_type="http_request"):
        at = datetime(2026, 10, 27, 10, 0, tzinfo=timezone.utc) - timedelta(seconds=seconds_ago)
        return types.SimpleNamespace(
            id=event_id,
            service_id=service_id,
            received_at=at,
            occurred_at=at,
            resource_identifier=resource,
            authentication_state=auth,
            event_type=event_type,
        )

    def test_features_are_bounded_point_in_time_and_service_scoped(self):
        event = self.event("current", "service-a", 0)
        recent = [
            self.event("same-recent", "service-a", 30),
            self.event("other-recent", "service-a", 50, resource="/profile", auth="unknown"),
            self.event("old", "service-a", 400),
            self.event("future", "service-a", -1),
            self.event("foreign", "service-b", 5),
        ]
        features = extract_event_features(event, recent)
        self.assertEqual(len(features), len(FEATURE_NAMES))
        self.assertEqual(features, [3.0, 2.0, 1.0, 2 / 3, 2 / 3])

    def test_group_split_keeps_related_synthetic_rows_out_of_both_sides(self):
        rows, labels, groups = generate_synthetic_rows(groups=40, rows_per_group=3, seed=10)
        train, test = grouped_train_test_split(groups, test_fraction=0.25, seed=10)
        train_groups = {groups[index] for index in train}
        test_groups = {groups[index] for index in test}
        self.assertEqual(len(rows), len(labels))
        self.assertTrue({0, 1}.issubset(set(labels)))
        self.assertFalse(train_groups & test_groups)
        self.assertEqual(len(train) + len(test), len(rows))
        self.assertIn("synthetic", SYNTHETIC_LIMITATION.lower())

    def test_training_is_reproducible_reports_heldout_class_metrics_and_saves_loadable_artifact(self):
        store = {}
        modules = self.fake_training_modules(store)
        with tempfile.TemporaryDirectory() as directory, patch.dict(sys.modules, modules):
            target = Path(directory) / "nested" / "model.joblib"
            first_artifact, first_metrics = train_synthetic_model(output_path=target, groups=40, rows_per_group=2, seed=22)
            second_artifact, second_metrics = train_synthetic_model(groups=40, rows_per_group=2, seed=22)
            self.assertEqual(first_metrics, second_metrics)
            heldout = first_metrics["heldout_metrics_synthetic_only"]
            self.assertIn("precision_class_1", heldout)
            self.assertIn("recall_class_1", heldout)
            self.assertIn("f1_class_1", heldout)
            self.assertIn("balanced_accuracy", heldout)
            self.assertEqual(first_artifact["training_metadata"], second_artifact["training_metadata"])
            self.assertEqual(first_artifact["training_source"], "synthetic")
            self.assertTrue(target.is_file())
            _load_cached.cache_clear()
            self.assertEqual(load_model(target)["training_source"], "synthetic")
            _load_cached.cache_clear()

    def test_training_and_metric_helpers_reject_invalid_inputs(self):
        with self.assertRaises(ValueError):
            generate_synthetic_rows(groups=7)
        with self.assertRaises(ValueError):
            generate_synthetic_rows(rows_per_group=0)
        with self.assertRaises(ValueError):
            grouped_train_test_split([1, 1, 2, 2], test_fraction=1.0)
        with self.assertRaises(ValueError):
            _heldout_metrics([], [])
        with self.assertRaises(ValueError):
            _heldout_metrics([0, 1], [0, 2])
        with patch.dict(sys.modules, self.fake_training_modules({})):
            with tempfile.TemporaryDirectory() as directory:
                with self.assertRaises(ValueError):
                    train_synthetic_model(output_path=directory, groups=40)

    def test_model_loader_accepts_only_compatible_trusted_artifact_shape(self):
        estimator = FakeEstimator()
        artifact = {
            "format_version": 1,
            "feature_names": FEATURE_NAMES,
            "training_source": "synthetic",
            "limitations": SYNTHETIC_LIMITATION,
            "estimator": estimator,
        }
        fake_joblib = types.SimpleNamespace(load=lambda _: artifact)
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "model.joblib"
            path.write_bytes(b"test fixture")
            _load_cached.cache_clear()
            with patch.dict(sys.modules, {"joblib": fake_joblib}):
                loaded = load_model(path)
            self.assertIs(loaded["estimator"], estimator)
            self.assertEqual(loaded["feature_names"], FEATURE_NAMES)
            _load_cached.cache_clear()
            bad_artifact = {**artifact, "feature_names": ("wrong",)}
            with patch.dict(sys.modules, {"joblib": types.SimpleNamespace(load=lambda _: bad_artifact)}):
                with self.assertRaises(ModelUnavailable):
                    load_model(path)
            _load_cached.cache_clear()

    def test_model_margin_is_classified_with_configured_thresholds(self):
        from app.config import settings

        class FakeRows:
            def all(self):
                return []

        class FakeDb:
            def scalars(self, _query):
                return FakeRows()

        artifact = {"estimator": FakeEstimator()}
        event = self.event("current", "service-a", 0)
        service = types.SimpleNamespace(configuration={"detection": {
            "ml_warning_threshold": 0.5,
            "ml_suspicious_threshold": 1.0,
        }})
        with patch.object(settings, "detection_ml_enabled", True), \
             patch("app.ml.model.load_model", return_value=artifact), \
             patch("app.ml.model.extract_event_features", return_value=[1.0] * len(FEATURE_NAMES)):
            score, model_status, prediction, warning, suspicious = get_informational_ml_assessment(FakeDb(), event, service)
        self.assertEqual(score, 1.25)
        self.assertEqual(model_status, "AVAILABLE")
        self.assertEqual(prediction, "SUSPICIOUS")
        self.assertEqual((warning, suspicious), (0.5, 1.0))

    def test_missing_optional_model_degrades_to_informational_unavailable(self):
        from app.config import settings

        event = self.event("current", "service-a", 0)
        with patch.object(settings, "detection_ml_enabled", True), patch.object(settings, "detection_ml_model_path", "missing-optional-model.joblib"):
            score, model_status, prediction, warning, suspicious = get_informational_ml_assessment(None, event, types.SimpleNamespace(configuration={}))
        self.assertIsNone(score)
        self.assertEqual(model_status, "UNAVAILABLE")
        self.assertIsNone(prediction)
        self.assertIsNone(warning)
        self.assertIsNone(suspicious)

    def test_disabled_ml_returns_no_score(self):
        from app.config import settings

        with patch.object(settings, "detection_ml_enabled", False):
            score, model_status, prediction, warning, suspicious = get_informational_ml_assessment(
                None, self.event("current", "service-a", 0), types.SimpleNamespace(configuration={})
            )
        self.assertIsNone(score)
        self.assertEqual(model_status, "DISABLED")
        self.assertIsNone(prediction)
        self.assertIsNone(warning)
        self.assertIsNone(suspicious)


if __name__ == "__main__":
    unittest.main()
