"""Reproducibly train an optional demo model from explicitly synthetic scenarios."""

import argparse
from collections import Counter
from pathlib import Path
import random
import tempfile

from app.ml.features import FEATURE_NAMES

SYNTHETIC_LIMITATION = (
    "Synthetic scenario labels are illustrative only; they are not validated on real services, "
    "scraping traffic, or production outcomes and must not be used as an enforcement signal."
)


def generate_synthetic_rows(*, groups: int = 240, rows_per_group: int = 4, seed: int = 20261027):
    """Return feature rows, labels, and session IDs so related rows stay in one split."""
    if isinstance(groups, bool) or not isinstance(groups, int) or groups < 8 or groups % 2:
        raise ValueError("groups must be an even integer >= 8")
    if isinstance(rows_per_group, bool) or not isinstance(rows_per_group, int) or rows_per_group < 1:
        raise ValueError("rows_per_group must be a positive integer")
    if isinstance(seed, bool) or not isinstance(seed, int):
        raise ValueError("seed must be an integer")
    rng = random.Random(seed)
    rows: list[list[float]] = []
    labels: list[int] = []
    group_ids: list[int] = []
    for group_id in range(groups):
        label = group_id % 2
        for _ in range(rows_per_group):
            if label == 0:
                values = [rng.randint(2, 30), rng.randint(1, 7), rng.randint(1, 5), rng.uniform(0.45, 1.0), rng.uniform(0.5, 1.0)]
            else:
                values = [rng.randint(28, 110), rng.randint(7, 45), rng.randint(5, 24), rng.uniform(0.02, 0.55), rng.uniform(0.0, 1.0)]
            rows.append([float(value) for value in values])
            labels.append(label)
            group_ids.append(group_id)
    return rows, labels, group_ids


def grouped_train_test_split(group_ids: list[int], *, test_fraction: float = 0.25, seed: int = 20261027):
    """Split whole sessions; validate input and ensure neither side is empty."""
    if not isinstance(group_ids, list) or any(group is None for group in group_ids):
        raise ValueError("group_ids must be a non-empty list without null values")
    unique_groups = sorted(set(group_ids))
    if len(unique_groups) < 4 or not isinstance(test_fraction, (int, float)) or not 0 < test_fraction < 1:
        raise ValueError("at least four groups and a test fraction between 0 and 1 are required")
    if isinstance(seed, bool) or not isinstance(seed, int):
        raise ValueError("seed must be an integer")
    random.Random(seed).shuffle(unique_groups)
    test_count = min(len(unique_groups) - 1, max(1, round(len(unique_groups) * test_fraction)))
    test_groups = set(unique_groups[:test_count])
    train_indices = [index for index, group in enumerate(group_ids) if group not in test_groups]
    test_indices = [index for index, group in enumerate(group_ids) if group in test_groups]
    if not train_indices or not test_indices:
        raise ValueError("group split must produce non-empty train and test sets")
    if set(group_ids[index] for index in train_indices) & set(group_ids[index] for index in test_indices):
        raise AssertionError("group leakage detected")
    return train_indices, test_indices


def _heldout_metrics(actual: list[int], predicted: list[int]) -> dict:
    if not actual or len(actual) != len(predicted):
        raise ValueError("held-out labels and predictions must be non-empty and have equal length")
    counts = Counter(actual)
    if set(counts) != {0, 1} or any(value not in (0, 1) for value in predicted):
        raise ValueError("held-out labels and predictions must contain binary classes 0 and 1")
    tn = sum(a == 0 and p == 0 for a, p in zip(actual, predicted))
    fp = sum(a == 0 and p == 1 for a, p in zip(actual, predicted))
    fn = sum(a == 1 and p == 0 for a, p in zip(actual, predicted))
    tp = sum(a == 1 and p == 1 for a, p in zip(actual, predicted))
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    specificity = tn / (tn + fp) if tn + fp else 0.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    return {
        "accuracy": (tp + tn) / len(actual),
        "precision_class_1": precision,
        "recall_class_1": recall,
        "f1_class_1": f1,
        "balanced_accuracy": (recall + specificity) / 2,
        "confusion_matrix_labels_0_1": [[tn, fp], [fn, tp]],
        "heldout_class_counts": {str(label): counts[label] for label in (0, 1)},
    }


def _save_artifact(artifact: dict, output_path: str | Path) -> Path:
    """Write a local joblib artifact atomically so interrupted runs preserve the old file."""
    try:
        import joblib
    except ImportError as exc:
        raise RuntimeError("Install backend/requirements-ml.txt to save the optional model") from exc
    target = Path(output_path).expanduser()
    if target.exists() and target.is_dir():
        raise ValueError("model output path must be a file path")
    target.parent.mkdir(parents=True, exist_ok=True)
    temporary_path = None
    try:
        with tempfile.NamedTemporaryFile(prefix=f".{target.name}.", suffix=".tmp", dir=target.parent, delete=False) as temporary:
            temporary_path = Path(temporary.name)
        joblib.dump(artifact, temporary_path)
        temporary_path.replace(target)
    finally:
        if temporary_path is not None:
            temporary_path.unlink(missing_ok=True)
    return target


def train_synthetic_model(
    *, output_path: str | Path | None = None, groups: int = 240,
    rows_per_group: int = 4, seed: int = 20261027, test_fraction: float = 0.25,
):
    """Train/evaluate a binary demo model; metrics describe synthetic data only."""
    try:
        from sklearn.linear_model import LogisticRegression
        from sklearn.pipeline import make_pipeline
        from sklearn.preprocessing import StandardScaler
    except ImportError as exc:
        raise RuntimeError("Install backend/requirements-ml.txt to train the optional model") from exc

    rows, labels, group_ids = generate_synthetic_rows(groups=groups, rows_per_group=rows_per_group, seed=seed)
    train_indices, test_indices = grouped_train_test_split(group_ids, test_fraction=test_fraction, seed=seed)
    train_labels = [labels[index] for index in train_indices]
    test_labels = [labels[index] for index in test_indices]
    if set(train_labels) != {0, 1} or set(test_labels) != {0, 1}:
        raise ValueError("group split must contain both labels in train and held-out test sets")
    model = make_pipeline(
        StandardScaler(),
        LogisticRegression(max_iter=1000, class_weight="balanced", random_state=seed),
    )
    model.fit([rows[index] for index in train_indices], train_labels)
    predictions = model.predict([rows[index] for index in test_indices])
    metrics = _heldout_metrics(test_labels, list(predictions))
    class_counts = Counter(labels)
    artifact = {
        "format_version": 1,
        "feature_names": FEATURE_NAMES,
        "training_source": "synthetic",
        "limitations": SYNTHETIC_LIMITATION,
        "training_metadata": {
            "seed": seed,
            "group_count": groups,
            "rows_per_group": rows_per_group,
            "class_counts": {str(label): class_counts[label] for label in (0, 1)},
            "split": "grouped by synthetic session; no group crosses train/test",
            "test_fraction_by_group": test_fraction,
            "heldout_metrics_synthetic_only": metrics,
        },
        "estimator": model,
    }
    if output_path is not None:
        _save_artifact(artifact, output_path)
    return artifact, {
        "heldout_metrics_synthetic_only": metrics,
        "train_groups": len({group_ids[index] for index in train_indices}),
        "test_groups": len({group_ids[index] for index in test_indices}),
        "class_counts": {str(label): class_counts[label] for label in (0, 1)},
    }


def main() -> None:
    from app.config import settings

    parser = argparse.ArgumentParser(description="Train the synthetic-only informational Privacy Shield model")
    parser.add_argument("--output", default=settings.detection_ml_model_path, help="local model artifact path (defaults to DETECTION_ML_MODEL_PATH)")
    parser.add_argument("--seed", type=int, default=20261027)
    parser.add_argument("--groups", type=int, default=240)
    parser.add_argument("--rows-per-group", type=int, default=4)
    parser.add_argument("--test-fraction", type=float, default=0.25)
    args = parser.parse_args()
    _, metrics = train_synthetic_model(
        output_path=args.output, seed=args.seed, groups=args.groups,
        rows_per_group=args.rows_per_group, test_fraction=args.test_fraction,
    )
    print(f"Saved synthetic-only informational model to {args.output}; held-out synthetic metrics: {metrics}")


if __name__ == "__main__":
    main()
