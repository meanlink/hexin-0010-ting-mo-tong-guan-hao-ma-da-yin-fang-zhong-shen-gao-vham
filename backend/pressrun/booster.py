from hashlib import sha256
import json

import numpy as np
from sklearn.ensemble import GradientBoostingClassifier
from sklearn.feature_selection import mutual_info_classif
from sklearn.metrics import confusion_matrix, roc_auc_score
from sklearn.model_selection import train_test_split

from .features import DISCRETE, FEATURES, Impression

SEED = 37
FORMAT_VERSION = "mutual-information-gbc-1"


def fingerprint(training, pending):
    payload = {
        "method": FORMAT_VERSION,
        "training": [
            [row["sample_code"], row["defect"], Impression.read(row).vector] for row in training
        ],
        "pending": [[row["mark_code"], Impression.read(row).vector] for row in pending],
    }
    return sha256(json.dumps(payload, ensure_ascii=False, sort_keys=True).encode()).hexdigest()


def fit(training, pending):
    values = np.asarray([Impression.read(row).vector for row in training], dtype=float)
    labels = np.asarray([row["defect"] for row in training], dtype=int)
    if len(labels) < 30 or min(np.count_nonzero(labels == key) for key in (0, 1)) < 8:
        raise ValueError("训练至少需要 30 张已判读样张，且合格、作废各不少于 8 张。")
    x_train, x_test, y_train, y_test = train_test_split(
        values, labels, test_size=.25, stratify=labels, random_state=SEED,
    )
    scores = mutual_info_classif(x_train, y_train, discrete_features=DISCRETE, random_state=SEED)
    selected = sorted(range(len(FEATURES)), key=lambda col: (-scores[col], col))[:3]
    forest = GradientBoostingClassifier(random_state=SEED, n_estimators=70, max_depth=2, learning_rate=.08)
    forest.fit(x_train[:, selected], y_train)
    evaluated = forest.predict_proba(x_test[:, selected])[:, 1]
    matrix = confusion_matrix(y_test, evaluated >= .5, labels=[0, 1]).tolist()
    if pending:
        unresolved = np.asarray([Impression.read(row).vector for row in pending], dtype=float)
        probabilities = forest.predict_proba(unresolved[:, selected])[:, 1].tolist()
    else:
        probabilities = []
    return {
        "signature": fingerprint(training, pending),
        "samples": len(labels),
        "test_samples": len(y_test),
        "auc": round(float(roc_auc_score(y_test, evaluated)), 4),
        "confusion": matrix,
        "features": [
            {"name": name, "score": round(float(scores[index]), 4), "selected": index in selected}
            for index, name in enumerate(FEATURES)
        ],
        "pending": [
            {"mark_code": row["mark_code"], "risk": round(probability, 5)}
            for row, probability in zip(pending, probabilities)
        ],
    }
