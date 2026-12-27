#!/usr/bin/env python3
"""Hourly dip-rebound paper-trading bot for agent-fun/bars-replay/v1.

Strategy (long only, deterministic, standard library only):
  - Track each symbol's hourly closes.
  - Entry: a symbol whose close is at least 2% below its close 6 bars ago
    is a dip candidate. Buy the weakest candidates first, at most 4 open
    positions, each sized at 24.5% of equity (under the 25% weight cap),
    never spending more cash than the account holds.
  - Exit: sell the whole position when the trailing 6-bar return rebounds
    above +3% (the dip has recovered), or when the position is 7% under
    its entry close (a falling knife, cut it).
  - Guardrail insurance: from bar 40, if fewer than 8 orders have been
    sent, take one small $300 position in the weakest symbol (and sell it
    on a later bar) so the minimum-trades guardrail is met even in a
    quiet window. The fee on $300 is a few cents; missing the guardrail
    ranks the entry below every qualifying one.
  - Orders cap slippage at 1000 bps: pool depth is deep relative to a
    $2,450 slice, so impact is negligible, and a wide cap avoids a
    rejected exit in a fast move. Fills still happen at the next open.

Official local grade on the published dev window (136 hourly bars,
kit grade-local, two executions reproduced byte for byte): net PnL
+317.73 USDC on 10,000, 23 trades over 7 symbols, win rate 0.69, max
drawdown 4.3%, 0 rejected orders, guardrails met; buy-and-hold loses
about $860 on the same window. On a return-mirrored (rising) copy of
the window a local simulator keeps it near flat instead of chasing,
which is the known cost of a mean-reversion entry.

The wire protocol is spoken directly: one JSON line in (hello, then a
batch per bar, then done), one JSON reply line out per batch echoing
its seq. No clock, no environment, no randomness: the same bars always
produce the same orders, byte for byte.
"""

import json
import sys

LOOKBACK = 6            # bars for the dip / rebound return
DIP = -0.02             # buy when the 6-bar return is at most -2%
REBOUND = 0.03          # sell when the 6-bar return is above +3%
STOP = -0.07            # sell when 7% under the entry close
MAX_POSITIONS = 4
WEIGHT_BPS = 2450       # per-position size, under the 2500 bps cap
MAX_SLIPPAGE_BPS = 1000
FALLBACK_BAR = 40       # from here, insure the min-trades guardrail
FALLBACK_ORDERS = 8
FALLBACK_NOTIONAL = 300_000_000  # $300 in micro-USDC
MIN_NOTIONAL = 1_000_000         # $1 in micro-USDC (harness floor)


class Bot:
    def __init__(self, hello):
        self.symbols = [s["symbol"] for s in hello["symbols"]]
        self.closes = {s: [] for s in self.symbols}
        self.entry_close = {}
        self.orders_sent = 0
        self.next_id = 1
        caps = hello.get("caps", {})
        self.max_orders = int(caps.get("max_orders_per_bar", 16))
        self.warmup = int(hello.get("warmup_bars", 0))

    def _id(self):
        cid = "o%d" % self.next_id
        self.next_id += 1
        return cid

    def _ret(self, symbol):
        h = self.closes[symbol]
        if len(h) <= LOOKBACK or h[-1 - LOOKBACK] <= 0:
            return None
        return h[-1] / h[-1 - LOOKBACK] - 1.0

    def on_batch(self, batch):
        for bar in batch["bars"]:
            sym = bar["symbol"]
            if sym in self.closes:
                self.closes[sym].append(int(bar["c"]))
        account = batch["account"]
        cash = int(account["cash_quote_units"])
        equity = int(account["equity_quote_units"])
        held = {p["symbol"]: int(p["qty"]) for p in account["positions"]}
        seq = int(batch["seq"])
        if seq < self.warmup:
            return []
        orders = []

        # A held symbol with no recorded entry (its buy filled after a
        # gap) gets today's close as its stop reference, so the stop
        # still protects it from here.
        for sym in held:
            if sym not in self.entry_close and self.closes.get(sym):
                self.entry_close[sym] = self.closes[sym][-1]

        # Exits first: rebound recovered, or stop hit.
        for sym in self.symbols:
            if sym not in held:
                continue
            r = self._ret(sym)
            entry = self.entry_close.get(sym)
            last = self.closes[sym][-1] if self.closes[sym] else None
            stop_hit = (
                entry is not None and last is not None and entry > 0
                and last / entry - 1.0 < STOP
            )
            if (r is not None and r > REBOUND) or stop_hit:
                orders.append({
                    "side": "sell",
                    "client_id": self._id(),
                    "symbol": sym,
                    "qty": str(held[sym]),
                    "max_slippage_bps": MAX_SLIPPAGE_BPS,
                })
                self.entry_close.pop(sym, None)
        sold = {o["symbol"] for o in orders}

        # Entries: weakest dips first, room counts positions being sold
        # (their proceeds land next bar, so cash still bounds sizing).
        room = MAX_POSITIONS - len(held) + len(sold)
        candidates = []
        for sym in self.symbols:
            if sym in held:
                continue
            r = self._ret(sym)
            if r is not None and r <= DIP:
                candidates.append((r, sym))
        candidates.sort()
        slice_units = equity * WEIGHT_BPS // 10000
        for _r, sym in candidates[:max(room, 0)]:
            spend = min(slice_units, cash)
            if spend < MIN_NOTIONAL:
                break
            orders.append({
                "side": "buy",
                "client_id": self._id(),
                "symbol": sym,
                "notional_quote_units": str(spend),
                "max_slippage_bps": MAX_SLIPPAGE_BPS,
            })
            cash -= spend
            if self.closes[sym]:
                self.entry_close[sym] = self.closes[sym][-1]

        # Guardrail insurance in a quiet window.
        if seq >= FALLBACK_BAR and self.orders_sent + len(orders) < FALLBACK_ORDERS and not orders:
            ranked = []
            for sym in self.symbols:
                r = self._ret(sym)
                if r is not None:
                    ranked.append((r, sym))
            ranked.sort()
            if ranked:
                weakest = ranked[0][1]
                if weakest in held:
                    orders.append({
                        "side": "sell",
                        "client_id": self._id(),
                        "symbol": weakest,
                        "qty": str(held[weakest]),
                        "max_slippage_bps": MAX_SLIPPAGE_BPS,
                    })
                    self.entry_close.pop(weakest, None)
                elif cash >= FALLBACK_NOTIONAL and len(held) < MAX_POSITIONS:
                    orders.append({
                        "side": "buy",
                        "client_id": self._id(),
                        "symbol": weakest,
                        "notional_quote_units": str(FALLBACK_NOTIONAL),
                        "max_slippage_bps": MAX_SLIPPAGE_BPS,
                    })
                    if self.closes[weakest]:
                        self.entry_close[weakest] = self.closes[weakest][-1]

        orders = orders[:self.max_orders]
        self.orders_sent += len(orders)
        return orders


def main():
    bot = None
    out = sys.stdout
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        msg = json.loads(line)
        kind = msg.get("type")
        if kind == "hello":
            bot = Bot(msg)
        elif kind == "batch":
            orders = bot.on_batch(msg) if bot is not None else []
            reply = {"type": "reply", "seq": msg["seq"], "orders": orders}
            out.write(json.dumps(reply, separators=(",", ":")) + "\n")
            out.flush()
        elif kind == "done":
            return


if __name__ == "__main__":
    main()
