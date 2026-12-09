"""Freeze the 2026 daily experiment's selected model parameters for prospective forecasts."""
import argparse
import hashlib
import json
from pathlib import Path

from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from aapl_backtest import FEATURES, examples
from panel_backtest import read_panel

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--prices", required=True, type=Path)
    parser.add_argument("--out", type=Path, default=ROOT / "analysis/panel/ledger_models.json")
    args = parser.parse_args()
    summary_bytes = (ROOT / "analysis/panel/summary.json").read_bytes()
    summary = json.loads(summary_bytes)
    panel, digest = read_panel(args.prices)
    if digest != summary["current_input_sha256"]:
        raise ValueError("Training requires the documented, frozen panel snapshot")
    models = {}
    for entry in summary["companies"]:
        symbol, method = entry["symbol"], entry["selected_method"]
        model = {"method": method}
        if method == "ridge":
            history = panel[symbol].loc[:"2025-12-31"]
            pairs = examples(history)
            fit = make_pipeline(StandardScaler(), Ridge(alpha=1.0)).fit(pairs[FEATURES], pairs.target_return)
            scaler, ridge = fit.steps[0][1], fit.steps[1][1]
            model.update(mean=scaler.mean_.tolist(), scale=scaler.scale_.tolist(),
                         coef=ridge.coef_.tolist(), intercept=float(ridge.intercept_))
        elif method != "naive":
            raise ValueError(f"Unsupported prospective model: {method}")
        models[symbol] = model
    artifact = {"train_targets_through": "2025-12-31", "features": FEATURES,
                "training_snapshot_sha256": digest, "selection_sha256": hashlib.sha256(
                    summary_bytes.replace(b"\r\n", b"\n")).hexdigest(), "models": models}
    args.out.write_text(json.dumps(artifact, indent=2) + "\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
