"""Steady-trend sizing for crypto perpetuals, tuned for MPPM(gamma=10).

The score punishes variance roughly (gamma/2)*sigma^2, so this strategy
trades small, follows the prevailing multi-day trend instead of fighting
it, enters in slices, and flattens fast when the day goes wrong.  It is
deliberately boring: a steady small edge beats a lottery ticket here.

Pure functions only -- no I/O -- so the same code drives the live bot,
the offline dry-run, and the unit checks.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

# Universe: liquid USD perpetuals on the venue, named <BASE>-PERP.HYPERLIQUID.
UNIVERSE = ("BTC", "ETH", "SOL")

# Risk budget.  Gross notional is capped well under 1x equity; with three
# correlated majors that keeps daily equity sigma near 0.3-0.5%, which is
# the region where the gamma=10 variance penalty stays small.
GROSS_CAP = 0.15          # max total |notional| as a fraction of equity
PER_ASSET_CAP = 0.07      # max |notional| in one asset, fraction of equity
DAILY_STOP = 0.015        # flatten everything if equity drops 1.5% in a UTC day
ADVERSE_4H = 0.03         # flatten one asset on a 3% adverse 4h move
ENTRY_SLICES = 6          # tranches per fresh entry (timing-variance control)
REBALANCE_BAND = 0.20     # only trade when target moves >20% from current


@dataclass(frozen=True)
class Signal:
    base: str
    price: float
    score: float        # roughly -1..1, sign is the trade direction
    vol_1h: float       # stdev of hourly log returns


def ema(values: list[float], span: int) -> float:
    if not values:
        raise ValueError("ema needs at least one value")
    k = 2.0 / (span + 1.0)
    acc = values[0]
    for v in values[1:]:
        acc = v * k + acc * (1.0 - k)
    return acc


def hourly_vol(closes: list[float]) -> float:
    rets = [math.log(b / a) for a, b in zip(closes, closes[1:]) if a > 0 and b > 0]
    if len(rets) < 8:
        return 0.01
    mean = sum(rets) / len(rets)
    var = sum((r - mean) ** 2 for r in rets) / (len(rets) - 1)
    return max(math.sqrt(var), 1e-4)


def signal_for(base: str, closes: list[float]) -> Signal:
    """Blend EMA trend (12h vs 48h) with 72h momentum, vol-normalised.

    Both ingredients must roughly agree before the score gets large:
    a fresh 12h wiggle against a strong 72h move scores near zero and
    the bot stays flat rather than counter-trading.
    """
    if len(closes) < 96:
        raise ValueError(f"{base}: need >=96 hourly closes, got {len(closes)}")
    price = closes[-1]
    # Floor the vol used for normalisation: in dead-calm tape a 0.1% wiggle
    # is not a trend, and dividing by a near-zero vol would say it is.
    vol = max(hourly_vol(closes[-97:]), 0.002)
    spread = (ema(closes, 12) - ema(closes, 48)) / price
    mom72 = closes[-1] / closes[-73] - 1.0
    mom24 = closes[-1] / closes[-25] - 1.0
    # Normalise by typical move sizes so the blend is comparable across coins.
    trend_part = math.tanh(spread / (2.0 * vol))
    mom_part = math.tanh(mom72 / (6.0 * vol))
    score = 0.6 * trend_part + 0.4 * mom_part
    # A sharp last-day reversal halves conviction until the EMAs catch up.
    if score * mom24 < 0 and abs(mom24) > 4.0 * vol:
        score *= 0.5
    return Signal(base=base, price=price, score=score, vol_1h=vol)


def target_weights(signals: list[Signal]) -> dict[str, float]:
    """Signed target notional per asset, as a fraction of equity.

    Weight grows with |score| but is damped by volatility (inverse-vol
    flavour), then the whole book is scaled under the gross cap.
    Dead zone: |score| < 0.15 means no position in that asset.
    """
    raw: dict[str, float] = {}
    for sig in signals:
        if abs(sig.score) < 0.15:
            raw[sig.base] = 0.0
            continue
        conviction = min(abs(sig.score), 1.0)
        vol_damp = min(1.0, 0.006 / sig.vol_1h)  # full size only in calm tape
        w = math.copysign(PER_ASSET_CAP * conviction * vol_damp, sig.score)
        raw[sig.base] = w
    gross = sum(abs(w) for w in raw.values())
    if gross > GROSS_CAP:
        scale = GROSS_CAP / gross
        raw = {b: w * scale for b, w in raw.items()}
    return raw


def plan_orders(
    targets: dict[str, float],
    current_notional: dict[str, float],
    equity: float,
    prices: dict[str, float],
) -> list[dict]:
    """Turn target weights into slice orders.

    Fresh entries (flat -> position, or a sign flip through zero) are cut
    into ENTRY_SLICES equal tranches so one bad minute cannot set the
    whole entry price.  Adjustments to an existing position go in one
    order, and only outside the rebalance band, to keep trade count low.
    """
    orders: list[dict] = []
    for base in UNIVERSE:
        target_usd = targets.get(base, 0.0) * equity
        held_usd = current_notional.get(base, 0.0)
        delta = target_usd - held_usd
        if abs(delta) < 25.0:  # dust: not worth a fill or a fee
            continue
        fresh = held_usd == 0.0 or (held_usd * target_usd < 0)
        if not fresh and abs(delta) < REBALANCE_BAND * max(abs(target_usd), 1.0):
            continue
        # Slice fresh entries and large top-ups (held under half of target);
        # small adjustments and exits go in one order to keep fees down.
        building = target_usd != 0.0 and abs(held_usd) < 0.5 * abs(target_usd)
        slices = ENTRY_SLICES if (fresh or building) and target_usd != 0.0 else 1
        # A flip first closes the old side in one order, then slices in.
        if held_usd * target_usd < 0:
            orders.append(_order(base, -held_usd, prices[base]))
            delta = target_usd
        for _ in range(slices):
            orders.append(_order(base, delta / slices, prices[base]))
    return orders


QTY_DECIMALS = {"BTC": 5, "ETH": 4, "SOL": 2}  # venue qty increments


def _order(base: str, notional_usd: float, price: float) -> dict:
    decimals = QTY_DECIMALS[base]
    step = 10 ** -decimals
    qty = math.floor(abs(notional_usd) / price / step) * step
    return {
        "symbol": f"{base}-PERP.HYPERLIQUID",
        "asset_class": "crypto",
        "side": "buy" if notional_usd > 0 else "sell",
        "qty": f"{qty:.{decimals}f}",
        "type": "market",
        "time_in_force": "gtc",
        "_notional_usd": round(notional_usd, 2),
    }


def adverse_move(closes: list[float], held_sign: float) -> bool:
    """True when the last 4h moved ADVERSE_4H against an open position."""
    if held_sign == 0 or len(closes) < 5:
        return False
    move = closes[-1] / closes[-5] - 1.0
    return move * held_sign < -ADVERSE_4H
