"""Measured test results of a trained model, read from the files training produced.

Nothing is typed in by hand: if evaluation/<model>/test_metrics.json is missing, no
numbers are shown.
"""
import hashlib
import json

import config


def acne_performance():
    """Return a short summary of the acne model's held-out test result, or None."""
    path = config.BASE_DIR / "evaluation" / "acne" / "test_metrics.json"
    try:
        m = json.loads(path.read_text(encoding="utf-8"))
        per_class = {name: round(v["f1-score"] * 100) for name, v in m["per_class"].items()}
        version = _model_version()
        return {
            "version": version,
            "images": m["images"],
            "accuracy": round(m["accuracy"] * 100, 1),
            "macro_f1": round(m["macro_f1"] * 100, 1),
            "accuracy_when_certain": round(m["accuracy_when_certain"] * 100, 1),
            "share_certain": round(m["share_shown_as_certain"] * 100, 1),
            "per_class_f1": per_class,
            "summary": (f"{version}. Measured on {m['images']} held-out ACNE04 photos: about "
                        f"{m['accuracy'] * 100:.0f}% of grades were right, and "
                        f"{m['accuracy_when_certain'] * 100:.0f}% when the model was confident. "
                        "Neighbouring grades are often confused. Not tested on selfies, "
                        "clear skin or varied skin tones."),
        }
    except (OSError, ValueError, KeyError):
        return None


def skin_performance():
    """Test result of the installed skin type model, or None.

    Shown only when the installed model and the evaluation files come from the same run.
    """
    path = config.BASE_DIR / "evaluation" / "skin_type" / "test_metrics.json"
    try:
        m = json.loads(path.read_text(encoding="utf-8"))
        meta = json.loads((config.SKIN_MODEL_DIR / "metadata.json").read_text(encoding="utf-8"))
        if (not (config.SKIN_MODEL_DIR / "model.keras").exists()
                or abs(meta["test_accuracy"] - m["accuracy"]) > 1e-6):
            return None
        certain = m["accuracy_when_certain"]
        rows = [sum(row) for row in m.get("confusion_matrix", [])]
        baseline = max(rows) / sum(rows) if rows else None
        if certain is not None:
            confidence = f" ({certain * 100:.0f}% when confident)"
        else:
            confidence = ""
        here = _rescored_here()
        return {
            "images": m["images"],
            "accuracy": round(m["accuracy"] * 100, 1),
            "macro_f1": round(m["macro_f1"] * 100, 1),
            "baseline": None if baseline is None else round(baseline * 100, 1),
            "summary": (f"Experimental skin type model. On {m['images']} held-out dataset photos it "
                        f"matched the dataset's labels {m['accuracy'] * 100:.0f}% of the time"
                        + confidence + f", macro F1 {m['macro_f1'] * 100:.0f}%. The labels are undocumented and "
                        "not clinically verified."
                        + (f" Re-checked with this app on this computer: {here * 100:.0f}%." if here else "")
                        + (f" Always guessing the most common class would score {baseline * 100:.0f}%, "
                           "so treat this model as unreliable." if baseline is not None
                           and m["accuracy"] - baseline < 0.10 else "")
                        + (" It was never confident enough on the test photos for its answer to be used."
                           if m.get("share_shown_as_certain") == 0 else "")),
        }
    except (OSError, ValueError, KeyError, TypeError):
        return None


def _rescored_here():
    """Accuracy of the installed skin model as re-scored on this computer, or None."""
    path = config.BASE_DIR / "evaluation" / "skin_type" / "rescore" / "rescore_report.json"
    try:
        report = json.loads(path.read_text(encoding="utf-8"))
        model = (config.SKIN_MODEL_DIR / "model.keras").read_bytes()
        if report["model_sha256"] != hashlib.sha256(model).hexdigest():
            return None
        return report["test"]["accuracy"]
    except (OSError, ValueError, KeyError):
        return None


def _model_version() -> str:
    """Name of the model in models/acne, as recorded in its metadata (e.g. 'Acne Model V1')."""
    try:
        meta = json.loads((config.ACNE_MODEL_DIR / "metadata.json").read_text(encoding="utf-8"))
        return meta.get("model_name") or "Acne model (version not recorded)"
    except (OSError, ValueError):
        return "Acne model (version not recorded)"
