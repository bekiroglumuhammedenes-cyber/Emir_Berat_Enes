"""Leakage-safe one-day forecast comparison for the common 2010–2022 panel.

Run from repo root: py api/evaluate_forecasts.py
Each symbol is fitted only on target dates before 2020-01-01. Test labels stop
at the shared cutoff 2022-12-29. Features use adjusted closes known at forecast
time t; targets are next-session log returns. No macro data are joined.
"""
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

ROOT = Path(__file__).resolve().parents[1]
CSV = ROOT / "data" / "big_tech_stock_prices.csv"
TRAIN_CUTOFF = pd.Timestamp("2020-01-01")
COMMON_END = pd.Timestamp("2022-12-29")
FEATURES = ["ret_1", "ret_5", "ret_20", "vol_20"]


def scores(actual: np.ndarray, predicted: np.ndarray, origin: np.ndarray,
           direction_supported: bool) -> dict:
    errors = predicted - actual
    result = {
        "test_days": len(actual),
        "MAE_USD": np.mean(np.abs(errors)),
        "RMSE_USD": np.sqrt(np.mean(errors**2)),
        "MAPE_pct": np.mean(np.abs(errors) / np.maximum(np.abs(actual), 1e-12)) * 100,
    }
    result["direction_hit_pct"] = (
        np.mean(np.sign(actual - origin) == np.sign(predicted - origin)) * 100
        if direction_supported else np.nan
    )
    return result


def main() -> None:
    raw = pd.read_csv(CSV, parse_dates=["date"])
    if "adj_close" not in raw:
        raise ValueError("CSV must contain adj_close for split/dividend-adjusted evaluation")

    rows = []
    for symbol, group in raw.groupby("stock_symbol", sort=True):
        g = group.sort_values("date")[["date", "adj_close"]].dropna().copy()
        g = g[(g["date"] <= COMMON_END) & (g["adj_close"] > 0)].reset_index(drop=True)
        g["origin"] = g["adj_close"]
        g["target"] = g["adj_close"].shift(-1)
        g["target_date"] = g["date"].shift(-1)
        daily = np.log(g["adj_close"]).diff()
        g["ret_1"] = daily
        g["ret_5"] = np.log(g["adj_close"] / g["adj_close"].shift(5))
        g["ret_20"] = np.log(g["adj_close"] / g["adj_close"].shift(20))
        g["vol_20"] = daily.rolling(20).std()
        g["target_return"] = np.log(g["target"] / g["origin"])
        g = g.dropna(subset=FEATURES + ["target", "target_date", "target_return"])
        train = g[g["target_date"] < TRAIN_CUTOFF]
        test = g[g["target_date"] >= TRAIN_CUTOFF]
        if len(train) < 100 or len(test) == 0:
            continue

        x_train, x_test = train[FEATURES], test[FEATURES]
        y_train = train["target_return"]
        actual = test["target"].to_numpy(dtype=float)
        origin = test["origin"].to_numpy(dtype=float)
        preds = [
            ("Naive: tomorrow=today", origin.copy(), False),
            ("Momentum: last return repeats",
             origin * np.exp(test["ret_1"].to_numpy(dtype=float)), True),
        ]

        ridge = make_pipeline(StandardScaler(), Ridge(alpha=10.0))
        ridge.fit(x_train, y_train)
        preds.append(("Ridge: lagged returns",
                      origin * np.exp(ridge.predict(x_test)), True))

        forest = RandomForestRegressor(n_estimators=200, min_samples_leaf=10,
                                       max_features=0.8, random_state=42, n_jobs=-1)
        forest.fit(x_train, y_train)
        preds.append(("Random Forest: lagged returns",
                      origin * np.exp(forest.predict(x_test)), True))

        for name, pred, has_direction in preds:
            rows.append({"symbol": symbol, "model": name,
                         **scores(actual, pred, origin, has_direction),
                         "train_target_end": train["target_date"].max().date().isoformat(),
                         "test_target_start": test["target_date"].min().date().isoformat(),
                         "test_target_end": test["target_date"].max().date().isoformat()})

    result = pd.DataFrame(rows)
    if result.empty:
        raise RuntimeError("No symbols had enough training/test observations")
    out = ROOT / "analysis" / "forecast_evaluation_2020_2022.csv"
    out.parent.mkdir(exist_ok=True)
    result.to_csv(out, index=False, float_format="%.6f")
    print("Per-symbol, leakage-safe holdout metrics:")
    print(result.to_string(index=False, float_format=lambda x: f"{x:.3f}"))
    print("\nEqual-weight mean across symbols (MAPE is comparable; USD errors are ticker-scale dependent):")
    print(result.groupby("model")[["MAPE_pct", "direction_hit_pct"]]
          .mean().to_string(float_format=lambda x: f"{x:.3f}"))
    print(f"\nSaved: {out}")


if __name__ == "__main__":
    main()
