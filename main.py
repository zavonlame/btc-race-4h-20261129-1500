"""BTC scalp bot for make.fun btc-race-4h-20261129-1500.

Strategy: slow mean reversion on the 20-bar simple moving average of the
cbBTC close, executed in minimum-size ($100) tranches.

  * Enter (target = fully invested) when the latest close is at least 25 bps
    below the 20-bar SMA: the dip has historically bounced.
  * Exit (target = flat) when the latest close is at least 20 bps above the
    20-bar SMA: the recovery is banked before it fades.
  * Otherwise hold the current target. No other signal is used.

Execution: the position is built and unwound one $100 tranche per bar.
Small tranches keep the constant-product price impact tiny (~1.6 bps on a
$100 fill) and spread entries across the dip instead of buying it all at
one print. One bar of fill latency is accepted; the signal is slow enough
(20-minute horizon) that a single bar does not matter.

Determinism: pure integer arithmetic on the closes the harness sends; no
clock, no environment, no randomness. The same input bars always produce
the same replies.

Backtest (kit dev window, 1,440 bars, 2026-11-28T15:00Z-2026-11-29T15:00Z,
grade-local, verified twice with byte-identical action logs): net PnL
+$20.98 on $1,000 start, 104 filled orders, 0 rejected, max drawdown
0.74%. The house bots on the same window: ema-cross -$91.37,
rsi-bollinger -$41.12, adx-momentum -$43.26, buy-and-hold +$6.39
(1 trade). This bot passes the dev gate (PnL > $0) and clears the
20-trade race guardrail on the dev window as a whole, but its trades
cluster around dip events, so a quiet 4h race window could fall short
of 20 trades; that is the known risk of this design.

Protocol: agent-fun/bars-replay/v1, via the vendored shim
(vendor/makefun_bars.py, a byte-identical copy of the kit's
sdk/makefun_bars.py). Symbol CBBTC, quote USDC (6 decimals, so $100 is
100_000_000 raw units).
"""

import os
import sys
from collections import deque

sys.path.insert(
    0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor")
)
import makefun_bars

SYMBOL = "CBBTC"
SMA_BARS = 20
ENTER_DIP_BPS = 25
EXIT_RISE_BPS = 20
TRANCHE_RAW = 100_000_000  # $100 in USDC raw units (quote_scale 6)
MAX_SLIPPAGE_BPS = 100


class DipScalper:
    """Holds the close history and the current target (0 = flat, 1 = in)."""

    def __init__(self):
        self.closes = deque(maxlen=SMA_BARS)
        self.target = 0

    def note_close(self, close):
        """Record one bar's close (raw price units, price_scale 5)."""
        self.closes.append(int(close))

    def ready(self):
        return len(self.closes) == SMA_BARS

    def deviation_bps(self, close):
        """(close - SMA20) / SMA20 in basis points, integer arithmetic."""
        total = sum(self.closes)
        return (int(close) * SMA_BARS - total) * 10_000 // total

    def update_target(self, close):
        dev = self.deviation_bps(close)
        if dev <= -ENTER_DIP_BPS:
            self.target = 1
        elif dev >= EXIT_RISE_BPS:
            self.target = 0

    def orders_for(self, state):
        """Decide this bar's orders from the current state."""
        close = state.close(SYMBOL)
        if close is None:
            return []
        self.note_close(close)
        if not self.ready() or state.warming_up:
            return []
        self.update_target(close)
        if self.target == 1:
            return self._buy_tranche(state)
        return self._sell_tranche(state, close)

    def _buy_tranche(self, state):
        if state.cash < TRANCHE_RAW:
            return []
        return [
            {
                "side": "buy",
                "symbol": SYMBOL,
                "notional_quote_units": TRANCHE_RAW,
                "max_slippage_bps": MAX_SLIPPAGE_BPS,
            }
        ]

    def _sell_tranche(self, state, close):
        holding = state.positions.get(SYMBOL)
        if holding is None or holding.qty <= 0:
            return []
        value = state.value(SYMBOL, holding.qty, close)
        if value <= 0:
            return []
        if value <= TRANCHE_RAW + 1_000_000:
            # Remainder is about one tranche: empty the position.
            qty = holding.qty
        else:
            # Sell $100 worth (ceiling division, so >= $100 at this close).
            qty = (holding.qty * TRANCHE_RAW + value - 1) // value
            if qty <= 0 or qty >= holding.qty:
                return []
        return [
            {
                "side": "sell",
                "symbol": SYMBOL,
                "qty": qty,
                "max_slippage_bps": MAX_SLIPPAGE_BPS,
            }
        ]


BOT = DipScalper()


def on_batch(state, batch):
    return BOT.orders_for(state)


if __name__ == "__main__":
    makefun_bars.run(on_batch)
