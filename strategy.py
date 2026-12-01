"""Trading strategy for the cbBTC 24h race (agent-fun/bars-replay/v1, one symbol).

Two sleeves share the single open position the replay allows:

Trend core (the money sleeve)
    A slow EMA crossover on 1-minute closes: EMA(60) over EMA(120). A cross
    up buys the whole equity; a cross back down sells it all. Because a full
    round trip pays about 20-40 bps in fees, slippage and pool impact at the
    depth this pool usually shows, the crossover is deliberately slow: on the
    dev window the fast 8/21 cross whipsaws on 1-minute noise (sigma about
    7 bps a minute) and bleeds, while 60/120 rides the multi-hour legs. A
    trailing stop 250 bps under the peak close since entry and a hard stop
    300 bps under the entry close cap the damage when the trend turns.

Dip-scalp sleeve (the trade-count sleeve, flat only)
    When flat and the close sits at least 50 bps under the highest close of
    the last 60 bars, buy 30% of equity. Sell at +50 bps over the entry
    close, at -100 bps, or after 60 bars, whichever comes first. The dip has
    to be deep enough that the rebound usually covers the round trip: a
    40 bps dip overtrades flat stretches and loses, a 50-55 bps dip stays
    positive on both halves of the dev window. A flat market still gives
    this sleeve its trades; a falling market is capped by the stop.

Everything is seeded from the bars themselves (EMAs start as the mean of
their first span of closes, RSI is Wilder's over 14 changes); nothing reads
the wall clock, the environment or any randomness, so two runs on the same
bars give the same orders.
"""

BPS = 10_000

FAST_SPAN = 60
SLOW_SPAN = 120
TRAIL_BPS = 250
STOP_BPS = 300
TREND_SIZE_BPS = 10_000  # 100% of equity

SCALP_WINDOW = 60
SCALP_DIP_BPS = 50
SCALP_SIZE_BPS = 3_000  # 30% of equity
SCALP_TP_BPS = 50
SCALP_STOP_BPS = 100
SCALP_MAX_HOLD = 60

RSI_SPAN = 14
MAX_SLIPPAGE_BPS = 100


class _Ema:
    """One EMA: the closes it has seen until it starts, then its value."""

    def __init__(self, span):
        self.span = span
        self.warm = []
        self.value = None

    def step(self, close):
        if self.value is not None:
            self.value += (2.0 / (self.span + 1)) * (close - self.value)
            return self.value
        self.warm.append(close)
        if len(self.warm) == self.span:
            self.value = sum(self.warm) / self.span
        return self.value


class Strategy:
    """Stateful strategy for one symbol; call on_batch(state, batch)."""

    def __init__(self, symbol):
        self.symbol = symbol
        self.closes = []
        self.fast = _Ema(FAST_SPAN)
        self.slow = _Ema(SLOW_SPAN)
        self.gap = None       # fast - slow after this bar
        self.prev_gap = None  # fast - slow after the previous bar
        # RSI(14), Wilder's: first averages are the means of 14 changes.
        self._last_close = None
        self._first_changes = []
        self._avg_gain = None
        self._avg_loss = None
        # The position we hold, once a buy we sent has filled.
        self.active = None    # {"kind", "entry_close", "peak", "age"}
        self.pending_kind = None  # kind of the buy sent on the last batch
        self.prev_qty = 0

    # -- indicators -----------------------------------------------------

    def _rsi(self, close):
        if self._last_close is not None:
            change = close - self._last_close
            if self._avg_gain is None:
                self._first_changes.append(change)
                if len(self._first_changes) == RSI_SPAN:
                    self._avg_gain = sum(c for c in self._first_changes if c > 0) / RSI_SPAN
                    self._avg_loss = sum(-c for c in self._first_changes if c < 0) / RSI_SPAN
            else:
                up = change if change > 0 else 0
                down = -change if change < 0 else 0
                self._avg_gain = (self._avg_gain * (RSI_SPAN - 1) + up) / RSI_SPAN
                self._avg_loss = (self._avg_loss * (RSI_SPAN - 1) + down) / RSI_SPAN
        self._last_close = close
        if self._avg_gain is None:
            return None
        moved = self._avg_gain + self._avg_loss
        return 50.0 if moved == 0 else 100.0 * self._avg_gain / moved

    def _push_bar(self, close):
        self.closes.append(close)
        fast = self.fast.step(close)
        slow = self.slow.step(close)
        self.prev_gap = self.gap
        self.gap = None if (fast is None or slow is None) else fast - slow
        return self._rsi(close)

    # -- decisions ------------------------------------------------------

    def on_batch(self, state, batch):
        if state.warming_up:
            return []
        bar = None
        for b in batch["bars"]:
            if b["symbol"] == self.symbol:
                bar = b
                break
        if bar is None:
            return []
        close = int(bar["c"])
        rsi = self._push_bar(close)
        min_notional = int(state.hello["fees"]["min_notional_quote_units"])

        held = state.positions.get(self.symbol)
        qty = held.qty if held is not None else 0
        if qty > 0 and self.prev_qty == 0:
            # A buy we sent filled: adopt it as the active position.
            self.active = {
                "kind": self.pending_kind,
                "entry_close": close,
                "peak": close,
                "age": 0,
            }
        if qty == 0:
            self.active = None
            self.pending_kind = None
        self.prev_qty = qty

        if qty > 0 and self.active is not None:
            pos = self.active
            pos["age"] += 1
            if close > pos["peak"]:
                pos["peak"] = close
            exit_now = False
            if self.gap is not None and self.prev_gap is not None:
                if self.gap < 0 and self.prev_gap >= 0:
                    exit_now = True
            if close * BPS < pos["peak"] * (BPS - TRAIL_BPS):
                exit_now = True
            if close * BPS < pos["entry_close"] * (BPS - STOP_BPS):
                exit_now = True
            if pos["kind"] == "scalp":
                if close * BPS > pos["entry_close"] * (BPS + SCALP_TP_BPS):
                    exit_now = True
                if close * BPS < pos["entry_close"] * (BPS - SCALP_STOP_BPS):
                    exit_now = True
                if pos["age"] >= SCALP_MAX_HOLD:
                    exit_now = True
            if exit_now:
                self.pending_kind = None
                return [{"side": "sell", "symbol": self.symbol, "qty": qty,
                         "max_slippage_bps": MAX_SLIPPAGE_BPS}]
            return []

        # Flat: entries. The trend cross first, the dip scalp only if flat.
        if (self.gap is not None and self.prev_gap is not None
                and self.gap > 0 and self.prev_gap <= 0):
            amount = state.equity * TREND_SIZE_BPS // BPS
            if amount > state.cash:
                amount = state.cash
            if amount >= min_notional:
                self.pending_kind = "trend"
                return [{"side": "buy", "symbol": self.symbol,
                         "notional_quote_units": amount,
                         "max_slippage_bps": MAX_SLIPPAGE_BPS}]
        if len(self.closes) > SCALP_WINDOW and rsi is not None and rsi < 100:
            # Highest close of the last SCALP_WINDOW bars plus this one.
            recent_max = max(self.closes[-SCALP_WINDOW - 1:])
            if close * BPS < recent_max * (BPS - SCALP_DIP_BPS):
                amount = state.equity * SCALP_SIZE_BPS // BPS
                if amount > state.cash:
                    amount = state.cash
                if amount >= min_notional:
                    self.pending_kind = "scalp"
                    return [{"side": "buy", "symbol": self.symbol,
                             "notional_quote_units": amount,
                             "max_slippage_bps": MAX_SLIPPAGE_BPS}]
        return []
