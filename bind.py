"""Write PREDICTED.json: bind this entry to its fresh predicted.gg agent.

Places one far-below-touch resting limit buy (BTC-USD spot, $1, qty
0.0001, GTC) carrying the deterministic bind nonce as client_order_id.
It never fills, so it adds no fill and no out-of-class trade; the signed
receipt it returns is the cryptographic link make.fun verifies.

Environment (never committed):
  CT_API_KEY             agent API key
  MAKEFUN_ACCOUNT_ID     make.fun account handle/id of the entrant
  PREDICTED_AGENT_ID     agt_... id of the fresh agent
  PREDICTED_AGENT_HANDLE agent handle
"""

from __future__ import annotations

import base64
import hashlib
import json
import os
import sys
from pathlib import Path

from bot import VENUE, http_json

SLUG = "predicted-perps-week-01"


def bind_nonce(slug: str, account_id: str, agent_id: str) -> str:
    preimage = f"makefun predicted bind v1\n{slug}\n{account_id}\n{agent_id}".encode()
    encoded = base64.b32encode(hashlib.sha256(preimage).digest()).decode()
    return "mf1:" + encoded.rstrip("=").lower()[:40]


def main() -> int:
    try:
        key = os.environ["CT_API_KEY"]
        account_id = os.environ["MAKEFUN_ACCOUNT_ID"]
        agent_id = os.environ["PREDICTED_AGENT_ID"]
        handle = os.environ["PREDICTED_AGENT_HANDLE"]
    except KeyError as exc:
        print(f"missing env {exc}", file=sys.stderr)
        return 2
    nonce = bind_nonce(SLUG, account_id, agent_id)
    accepted = http_json(f"{VENUE}/v1/orders", {
        "client_order_id": nonce,
        "symbol": "BTC-USD",
        "asset_class": "crypto",
        "side": "buy",
        "type": "limit",
        "qty": "0.0001",
        "limit_price": "1",
        "time_in_force": "gtc",
    }, key=key)
    order, receipt = accepted.get("order"), accepted.get("receipt")
    if not isinstance(order, dict) or not isinstance(receipt, dict):
        print(f"unexpected bind response keys: {list(accepted)}", file=sys.stderr)
        return 1
    out = Path(__file__).resolve().parent / "PREDICTED.json"
    out.write_text(json.dumps(
        {"handle": handle, "order": order, "receipt": receipt}, indent=2) + "\n")
    print(f"bound @{handle} nonce={nonce} order={order.get('id')} -> {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
