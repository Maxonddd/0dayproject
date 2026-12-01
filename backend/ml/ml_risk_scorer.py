"""
Risk scorer plug-in backed by the model that sentinel_learning.py trains.

    pip install -r requirements-ml.txt
    python sentinel_learning.py train <labelled.csv>        # -> sentinel_model.joblib
    SENTINEL_RISK_SCORER=backend.ml.ml_risk_scorer:MLRiskScorer
    SENTINEL_ML_MODEL=sentinel_model.joblib                 # optional, this is the default

Each city event is turned into one row with the same columns as the training
CSV (Time, Area, System, Sub System, Info Type, Status, Info, Deviation,
IP Type, IP) and classified with the same features() function, so training
and live scoring cannot drift apart.

The plug-in never lowers the detection engine's score. It only raises it
when the model is confident the event is malicious, and it adds the model's
verdict to the event's reasons so analysts can see it. If pandas/sklearn or
the model file are missing it does nothing, so the system always runs.
"""

import ipaddress
import logging
import os
from datetime import datetime, timezone

from backend.integration.contracts import RiskAssessment
from backend.integration.plugins import RiskScorer


log = logging.getLogger("sentinel.ml")

NORMAL_LABELS = {"normal", "benign", "0", "false", "none", "ok", "clean"}
CONFIDENT = 0.70  # same threshold sentinel_learning.py uses for needs_review


def _ip_type(ip):
    if not ip:
        return "none"
    try:
        return "internal" if ipaddress.ip_address(ip).is_private else "external"
    except ValueError:
        return "unknown"


def event_row(event, asset):
    """One CSV-shaped row for a CityEvent (column names match sentinel_learning.BASE)."""
    telemetry = " ".join(f"{k}={v}" for k, v in (event.telemetry or {}).items()
                         if isinstance(v, (int, float)) and not isinstance(v, bool))
    deviation = (event.telemetry or {}).get("deviation")
    return {
        "Time": datetime.now(timezone.utc).isoformat(),
        "Area": getattr(asset, "asset_id", "")[:3] if asset else "",
        "System": getattr(asset, "asset_type", "") if asset else "",
        "Sub System": getattr(asset, "name", "") if asset else "",
        "Info Type": event.event_type,
        "Status": getattr(asset, "operational_status", "") if asset else "",
        "Info": f"{event.details or ''} {telemetry}".strip(),
        "Deviation": deviation if isinstance(deviation, (int, float)) else float("nan"),
        "IP Type": _ip_type(event.source_ip),
        "IP": event.source_ip or "",
    }


class MLRiskScorer(RiskScorer):

    name = "ml:sentinel_learning"

    def __init__(self):
        self.model_path = os.getenv("SENTINEL_ML_MODEL", "sentinel_model.joblib")
        self._model = None
        self._tried = False

    def _load(self):
        if not self._tried:
            self._tried = True
            try:
                import joblib
                import pandas as pd
                import sentinel_learning
                hasher, model, version = joblib.load(self.model_path)
                self._model = (pd, sentinel_learning, hasher, model, version)
                log.info("ML risk scorer loaded %s (version %s)", self.model_path, str(version)[:12])
            except Exception as error:  # missing deps or model: fall back silently
                log.warning("ML risk scorer disabled: %s", error)
        return self._model

    def classify(self, event, asset):
        loaded = self._load()
        if loaded is None:
            return None
        pd, sl, hasher, model, _ = loaded
        frame = pd.DataFrame([event_row(event, asset)], columns=sl.BASE)
        probs = model.predict_proba(hasher.transform(sl.features(frame)))[0]
        best = int(probs.argmax())
        label, _, scenario = str(model.classes_[best]).partition("|")
        return label, scenario or None, float(probs[best])

    def score(self, event, asset):
        result = self.classify(event, asset)
        if result is None:
            return None
        label, scenario, confidence = result
        verdict = f"ML: {label}" + (f" / {scenario}" if scenario else "") + f" ({confidence:.0%})"
        if label.strip().lower() in NORMAL_LABELS or confidence < CONFIDENT:
            return RiskAssessment(risk_score=event.risk_score, reasons=[verdict])
        return RiskAssessment(risk_score=max(event.risk_score, round(confidence * 100)), reasons=[verdict])
