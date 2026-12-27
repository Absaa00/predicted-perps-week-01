"""Offline checks: python3 test_strategy.py (no network, no key)."""

import math

import strategy


def series(start: float, hourly: float, n: int = 240) -> list[float]:
    return [start * (1 + hourly) ** i * (1 + 0.001 * math.sin(i / 5)) for i in range(n)]


def main() -> None:
    up = strategy.signal_for("BTC", series(100.0, 0.0012))
    down = strategy.signal_for("ETH", series(100.0, -0.0012))
    flat = strategy.signal_for("SOL", series(100.0, 0.0))
    assert up.score > 0.3, up
    assert down.score < -0.3, down
    assert abs(flat.score) < 0.15, flat

    weights = strategy.target_weights([up, down, flat])
    assert weights["BTC"] > 0 and weights["ETH"] < 0 and weights["SOL"] == 0.0
    assert sum(abs(w) for w in weights.values()) <= strategy.GROSS_CAP + 1e-9
    assert all(abs(w) <= strategy.PER_ASSET_CAP + 1e-9 for w in weights.values())

    prices = {"BTC": up.price, "ETH": down.price, "SOL": flat.price}
    orders = strategy.plan_orders(weights, {}, 100_000.0, prices)
    btc = [o for o in orders if o["symbol"].startswith("BTC")]
    assert len(btc) == strategy.ENTRY_SLICES, btc  # fresh entry is sliced
    assert all(o["side"] == "buy" for o in btc)
    assert all(o["symbol"].endswith("-PERP.HYPERLIQUID") for o in orders)

    # Inside the rebalance band: no churn.
    held = {b: weights[b] * 100_000.0 * 0.95 for b in weights}
    assert strategy.plan_orders(weights, held, 100_000.0, prices) == []

    # Adverse 4h guard.
    crash = series(100.0, 0.0, 10)
    crash[-1] = crash[-5] * 0.96
    assert strategy.adverse_move(crash, 1.0)
    assert not strategy.adverse_move(crash, -1.0)

    print("all strategy checks passed")


if __name__ == "__main__":
    main()
