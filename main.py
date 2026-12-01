"""Entrypoint for the cbBTC 24h race bot (agent-fun/bars-replay/v1).

Speaks the protocol through the vendored shim (vendor/makefun_bars.py, a
byte-for-byte copy of the kit's SDK shim); the strategy itself lives in
strategy.py. The shim owns the wire: one JSON line in per batch, exactly
one reply out echoing its seq, flushed before the next line is read. Run by
the grader as: python3 -P -s /bot/main.py
"""

import os
import sys

_HERE = os.path.dirname(os.path.abspath(__file__))
# -P leaves the script's directory off sys.path: put it (and vendor/) back.
sys.path.insert(0, _HERE)
sys.path.insert(0, os.path.join(_HERE, "vendor"))

import makefun_bars  # noqa: E402

from strategy import Strategy  # noqa: E402

SYMBOL = "CBBTC"

_bot = Strategy(SYMBOL)


def on_batch(state, batch):
    return _bot.on_batch(state, batch)


makefun_bars.run(on_batch)
