"""BTC race bot: a long-only momentum rider for cbBTC (CBBTC) on 1-minute bars.

Idea, in plain words: Bitcoin's 24-hour windows are mostly flat noise with one
or two big hourly legs. A round trip costs about 26 bps in fees, slippage and
pool impact, so chasing every 1-minute wiggle loses money. This bot waits for a
leg that has actually started -- the close is up at least 20 bps over 5 minutes
AND at least 30 bps over 15 minutes -- buys the whole cash balance, then rides
it with a wide trailing stop (100 bps from the best close since entry) and a
hard stop 50 bps below the entry close. It never sets a take-profit and never
exits on a short reversal, because on the dev window both of those cut the one
big winning leg short. If the window stays flat and the bot has still not
traded by bar 1000, the entry bar is lowered once (5m >= 10 bps and 15m >=
15 bps) so the entry still makes at least one trade and meets the race
guardrail instead of sitting out the whole window with a zero.

All arithmetic is integer basis points on the raw integer closes, so two runs
on the same bars give the same orders. No clock, no network, no files, no
randomness, standard library only. The wire protocol is the kit's Python shim
in vendor/makefun_bars.py; this file only decides buy/sell.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor"))
import makefun_bars

SYMBOL = "CBBTC"

# Entry: 5-minute and 15-minute close returns, in basis points.
ENTRY_R5_BPS = 20
ENTRY_R15_BPS = 30
# Fallback entry (only if nothing has traded by this bar).
FALLBACK_BAR = 1000
FALLBACK_R5_BPS = 10
FALLBACK_R15_BPS = 15
# Exit: trailing stop and hard stop, in basis points from the peak / entry close.
TRAIL_BPS = 100
STOP_BPS = 50
# Cooldown after an exit, in bars, before a new entry is allowed.
COOLDOWN_BARS = 10
# The order may fill at most this far from the latest close, in basis points.
MAX_SLIPPAGE_BPS = 200


def _ret_bps(closes, bars_back):
    """Return of the latest close over the close `bars_back` bars ago, in bps.

    Integer arithmetic on the raw closes: (now - then) * 10000 // then.
    Returns None when there is not enough history yet.
    """
    if len(closes) <= bars_back:
        return None
    then = closes[-1 - bars_back]
    now = closes[-1]
    if then <= 0:
        return None
    return (now - then) * 10000 // then


class Rider:
    """Keeps the close history and the position bookkeeping for one run."""

    def __init__(self):
        self.closes = []
        self.in_position = False
        self.entry_close = 0
        self.peak_close = 0
        self.last_exit_bar = -10 ** 9
        self.ever_traded = False

    def on_batch(self, state, batch):
        if state.warming_up:
            return []
        # Record this batch's close only when the batch actually carried a
        # bar for our symbol, so a missing minute never invents a flat bar.
        bar_here = False
        for bar in batch.get("bars", []):
            if bar.get("symbol") == SYMBOL:
                bar_here = True
        close = state.close(SYMBOL)
        if bar_here and close is not None:
            self.closes.append(int(close))
        # Sync with the account the harness reports: it is the truth about
        # whether our last order actually filled.
        holding = state.positions.get(SYMBOL)
        if holding is not None and holding.qty > 0:
            if not self.in_position:
                self.in_position = True
                self.entry_close = close if close is not None else 0
                self.peak_close = self.entry_close
        elif self.in_position:
            self.in_position = False
        if close is None:
            return []
        if self.in_position and close > self.peak_close:
            self.peak_close = close
        if len(self.closes) <= 15:
            return []
        if not self.in_position:
            if state.seq - self.last_exit_bar < COOLDOWN_BARS:
                return []
            r5 = _ret_bps(self.closes, 5)
            r15 = _ret_bps(self.closes, 15)
            if r5 is None or r15 is None:
                return []
            strong = r5 >= ENTRY_R5_BPS and r15 >= ENTRY_R15_BPS
            late = (
                not self.ever_traded
                and state.seq >= FALLBACK_BAR
                and r5 >= FALLBACK_R5_BPS
                and r15 >= FALLBACK_R15_BPS
            )
            if not (strong or late):
                return []
            if state.cash <= 0:
                return []
            self.in_position = True
            self.ever_traded = True
            self.entry_close = close
            self.peak_close = close
            return [
                {
                    "side": "buy",
                    "symbol": SYMBOL,
                    "notional_quote_units": int(state.cash),
                    "max_slippage_bps": MAX_SLIPPAGE_BPS,
                }
            ]
        # In position: exit on the trailing stop or the hard stop, both
        # measured on closes, never on a single noisy bar.
        if self.entry_close <= 0 or self.peak_close <= 0:
            return []
        trail_hit = (self.peak_close - close) * 10000 // self.peak_close >= TRAIL_BPS
        stop_hit = (self.entry_close - close) * 10000 // self.entry_close >= STOP_BPS
        if not (trail_hit or stop_hit):
            return []
        qty = holding.qty if holding is not None else 0
        if qty <= 0:
            self.in_position = False
            return []
        self.in_position = False
        self.last_exit_bar = state.seq
        return [
            {
                "side": "sell",
                "symbol": SYMBOL,
                "qty": int(qty),
                "max_slippage_bps": MAX_SLIPPAGE_BPS,
            }
        ]


_RIDER = Rider()


def on_batch(state, batch):
    return _RIDER.on_batch(state, batch)


makefun_bars.run(on_batch)
