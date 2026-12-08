"""Compare one-session AAPL forecasts on a shared chronological evaluation window."""

import argparse
import hashlib
import io
import json
import warnings
from pathlib import Path
from time import perf_counter

import numpy as np
import pandas as pd
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from statsmodels.tools.sm_exceptions import ConvergenceWarning
from statsmodels.tsa.arima.model import ARIMA

ROOT = Path(__file__).resolve().parents[1]
FEATURES = ["getiri_1", "getiri_5", "getiri_20", "oynaklik_20", "goreli_hacim"]
METHODS = ["naive", "ridge", "arima"]


def load_prices(raw):
    """Read a single-symbol or panel CSV in the project's adjusted price schema."""
    df = pd.read_csv(io.BytesIO(raw), parse_dates=["date"])
    for col in ["stock_symbol", "symbol"]:
        if col in df:
            df = df.loc[df[col].eq("AAPL")]
            break
    df = df.set_index("date").sort_index()[["adj_close", "volume"]]
    values = df.to_numpy(dtype=float)
    if df.empty or df.index.has_duplicates or df.index.hasnans:
        raise ValueError("Expected non-empty AAPL data with unique, valid session dates.")
    if not np.isfinite(values).all() or (values <= 0).any():
        raise ValueError("Expected positive, finite AAPL adjusted closes and volume.")
    return df


def examples(df):
    price = df["adj_close"]
    cases = pd.DataFrame(index=price.index)
    cases["origin_adj_close"] = price
    for lag in (1, 5, 20):
        cases[f"getiri_{lag}"] = price.pct_change(lag)
    cases["oynaklik_20"] = price.pct_change().rolling(20).std()
    cases["goreli_hacim"] = df["volume"] / df["volume"].rolling(20).mean()
    cases["target_date"] = price.index.to_series().shift(-1)
    cases["actual"] = price.shift(-1)
    cases["target_return"] = cases["actual"] / price - 1
    return cases.dropna()


def forecasts(df, cases, start, end, methods, run, ridge_path=None):
    """Fit through the first origin and evaluate one-session-ahead forecasts."""
    train = cases.loc[cases["target_date"] < start]
    test = cases.loc[cases["target_date"].between(start, end)]
    if train.empty or test.empty:
        raise ValueError(f"Insufficient train or test data for {start} to {end}.")
    if train["target_date"].max() > test.index[0]:
        raise ValueError("Training targets must be available by the first forecast origin.")
    out = test[["target_date", "origin_adj_close", "actual"]].copy()
    out.index.name = "origin_date"
    out["naive"] = out["origin_adj_close"]
    fold = {"train_pairs": len(train), "first_train_target": str(train["target_date"].min().date()),
            "last_train_target": str(train["target_date"].max().date()),
            "first_test_target": str(test["target_date"].min().date()),
            "last_test_target": str(test["target_date"].max().date()), "test_pairs": len(test)}
    if "ridge" in methods:
        ridge = make_pipeline(StandardScaler(), Ridge(alpha=1.0))
        tic = perf_counter()
        ridge.fit(train[FEATURES], train["target_return"])
        fold["ridge_fit_seconds"] = round(perf_counter() - tic, 4)
        if ridge_path is not None:
            scaler, reg = ridge.steps[0][1], ridge.steps[1][1]
            write_json(ridge_path, {"features": FEATURES, "mean": scaler.mean_.tolist(),
                                    "scale": scaler.scale_.tolist(), "coef": reg.coef_.tolist(),
                                    "intercept": float(reg.intercept_)})
        out["ridge"] = out["origin_adj_close"] * (1 + ridge.predict(test[FEATURES]))
    if "arima" in methods:
        history = df.loc[: test.index[0], "adj_close"].to_numpy()
        with warnings.catch_warnings():
            warnings.simplefilter("error", ConvergenceWarning)
            tic = perf_counter()
            arima = ARIMA(history, order=(5, 1, 0)).fit(method_kwargs={"maxiter": 300})
            fold["arima_fit_seconds"] = round(perf_counter() - tic, 4)
            fold["arima_train_closes"] = len(history)
        # The Kalman filter's forecast for t is conditional on observations through t-1.
        # The full vector is processed sequentially, with parameters fixed at the origin.
        observed = out["actual"].to_numpy()
        filtered = arima.extend(observed)
        predictions = filtered.get_prediction(dynamic=False, information_set="predicted")
        out["arima"] = np.asarray(predictions.predicted_mean)
        np.testing.assert_allclose(out["arima"].iloc[0], arima.forecast()[0], atol=1e-7)
    if not np.isfinite(out[methods].to_numpy()).all():
        raise ValueError("A forecast was not finite.")
    run[start] = fold
    return out


def scores(predictions, window, methods):
    truth = predictions["actual"]
    baseline_mae = (truth - predictions["naive"]).abs().mean()
    results = []
    for method in methods:
        err = predictions[method] - truth
        mae = err.abs().mean()
        results.append({
            "window": window, "method": method, "sessions": len(err),
            "first_target": predictions["target_date"].min().date(),
            "last_target": predictions["target_date"].max().date(),
            "mae_usd": mae, "rmse_usd": np.sqrt((err**2).mean()),
            "mape_pct": 100 * (err.abs() / truth).mean(),
            "mae_reduction_vs_naive_pct": 100 * (1 - mae / baseline_mae),
        })
    return pd.DataFrame(results)


def write_json(path, obj):
    path.write_text(json.dumps(obj, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--prices", type=Path, default=ROOT / "data/big_tech_stock_prices.csv")
    parser.add_argument("--mode", choices=["pilot", "extended"], default="pilot")
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    raw = args.prices.read_bytes()
    df = load_prices(raw)
    cases = examples(df)
    out = args.out or ROOT / "analysis/aapl" / args.mode
    out.mkdir(exist_ok=True, parents=True)
    meta = {
        "source_csv_sha256": hashlib.sha256(raw).hexdigest(),
        "first_input": str(df.index.min().date()), "last_input": str(df.index.max().date()),
        "symbol": "AAPL", "price_field": "adj_close", "mode": args.mode,
        "horizon": "next observed trading session after close",
        "folds": {},
    }
    if args.mode == "pilot":
        pred = forecasts(df, cases, "2020-01-01", "2022-12-31", METHODS,
                         meta["folds"], out / "ridge.json")
        metrics = scores(pred, "pilot", METHODS)
        example = pred.loc["2022-12-23"]
        card = {"symbol": "AAPL", "origin_date": "2022-12-23",
                "origin_event": "after Nasdaq regular session close",
                "target_date": str(example["target_date"].date()),
                "unit": "USD, adjusted close",
                **{k: float(example[k]) for k in ["origin_adj_close", *METHODS, "actual"]}}
        write_json(out / "card_2022-12-23.json", card)
    else:
        yearly = {}
        for year in (2023, 2024, 2025):
            fold = forecasts(df, cases, f"{year}-01-01", f"{year}-12-31", METHODS, meta["folds"])
            if len(fold) < 245 or fold["target_date"].max().month != 12:
                raise ValueError(f"Incomplete {year} validation series.")
            yearly[str(year)] = fold
        validation = pd.concat(yearly.values())
        pooled = scores(validation, "validation_2023_2025", METHODS)
        selected = pooled.loc[pooled["mae_usd"].idxmin(), "method"]
        meta["selection"] = "Lowest pooled validation MAE, ties favor naive then ridge."
        meta["selected_method"] = selected
        finalists = list(dict.fromkeys(["naive", selected]))
        final = forecasts(df, cases, "2026-01-01", "2026-12-31", finalists, meta["folds"])
        metrics = pd.concat([*(scores(v, k, METHODS) for k, v in yearly.items()),
                             pooled, scores(final, "final_2026_to_last_observed", finalists)])
        pred = pd.concat([validation.assign(stage="validation"), final.assign(stage="final")])
    pred.to_csv(out / "predictions.csv", float_format="%.9f")
    metrics.to_csv(out / "metrics.csv", index=False, float_format="%.9f")
    write_json(out / "run.json", meta)
    print(metrics.to_string(index=False))


if __name__ == "__main__":
    main()
