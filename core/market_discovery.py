"""
Geopolitics-Driven Market Discovery & Autonomous Watchlist Curation.
Selects market stocks across the complete MARKET_UNIVERSE according to macro/geopolitical
sentiment & news themes, then automatically promotes top candidates into the Watchlist.
"""
from datetime import datetime

import config
from config import IST, MARKET_UNIVERSE
from core.app_helpers import load_json, save_json
from core.market_data import get_market_status_detail, get_next_nse_open, is_market_open, is_symbol_market_open

# Macro keyword themes extracted from RSS geopolitics headlines -> favored sectors
THEME_SECTOR_BOOSTS = {
    ("oil", "crude", "opec", "energy", "gas", "middle east"): [
        "Energy & Power",
        "Gold & Safe Haven",
    ],
    ("war", "conflict", "tension", "sanction", "inflation", "recession", "crash", "tariff", "plunge"): [
        "Gold & Safe Haven",
        "Pharma & Defensive",
        "Index ETFs",
        "Defence & Infra",
    ],
    ("defence", "defense", "capex", "infrastructure", "rail", "budget"): [
        "Defence & Infra",
        "Mid & Small Cap Growth",
    ],
    ("rate cut", "rbi", "easing", "stimulus", "inflow", "fii buying", "gdp", "rally", "surge"): [
        "Banking & Finance",
        "Auto & Metals",
        "Mid & Small Cap Growth",
        "Index ETFs",
    ],
    ("ai", "tech", "nasdaq", "fed", "dollar", "rupee falls", "it"): [
        "IT & Tech",
        "US Tech & Global",
    ],
}


def get_geopolitics_sector_plan(geo_data: dict) -> dict:
    """
    Translate geopolitics score + headlines into sector regime & adjustments.
    Returns:
        {
          "regime": "RISK_ON" | "DEFENSIVE_RISK_OFF" | "BALANCED",
          "favored_sectors": list[str],
          "caution_sectors": list[str],
          "sector_adjustments": dict[str, int],
          "summary": str,
        }
    """
    geo = geo_data or {}
    score = int(geo.get("score", 0) or 0)
    headlines_text = " ".join(
        str(x) for x in (geo.get("headlines", []) + geo.get("reasons", []))
    ).lower()

    sector_adjustments = {sector: 0 for sector in MARKET_UNIVERSE.keys()}

    if score >= 3:
        regime = "RISK_ON"
        for s in ["Banking & Finance", "Auto & Metals", "IT & Tech", "Defence & Infra", "Mid & Small Cap Growth", "US Tech & Global"]:
            sector_adjustments[s] += 1
    elif score <= -3:
        regime = "DEFENSIVE_RISK_OFF"
        for s in ["Gold & Safe Haven", "Pharma & Defensive", "Index ETFs"]:
            sector_adjustments[s] += 1
        for s in ["Mid & Small Cap Growth", "Crypto"]:
            sector_adjustments[s] -= 1
    else:
        regime = "BALANCED"

    # Headline keyword theme matching
    matched_themes = []
    for keywords, sectors in THEME_SECTOR_BOOSTS.items():
        if any(kw in headlines_text for kw in keywords):
            matched_themes.append(keywords[0])
            for sec in sectors:
                if sec in sector_adjustments:
                    sector_adjustments[sec] = min(2, sector_adjustments[sec] + 1)

    favored_sectors = [sec for sec, adj in sector_adjustments.items() if adj > 0]
    if not favored_sectors:
        favored_sectors = ["Banking & Finance", "IT & Tech", "Energy & Power", "Index ETFs"]

    caution_sectors = [sec for sec, adj in sector_adjustments.items() if adj < 0]

    theme_str = f" | Themes: {', '.join(matched_themes)}" if matched_themes else ""
    summary = (
        f"Regime: {regime} (Geo {score}/10){theme_str} | "
        f"Favored: {', '.join(favored_sectors[:4])}"
    )

    return {
        "regime": regime,
        "favored_sectors": favored_sectors,
        "caution_sectors": caution_sectors,
        "sector_adjustments": sector_adjustments,
        "summary": summary,
    }


def load_premarket_plan() -> dict:
    """Load persisted holiday/off-hours pre-market gameplan if present."""
    plan = load_json(config.PREMARKET_PLAN_FILE, {})
    return plan if isinstance(plan, dict) else {}


def save_premarket_plan(plan: dict) -> None:
    """Atomically save holiday/off-hours pre-market gameplan."""
    save_json(config.PREMARKET_PLAN_FILE, plan)


def build_nse_prep_universe(
    existing_watchlist: list[dict],
    open_positions: dict,
    geo_data: dict,
) -> tuple[list[dict], dict]:
    """Assemble all NSE symbols (watchlist + open + MARKET_UNIVERSE NSE sectors) sorted by geopolitics."""
    plan = get_geopolitics_sector_plan(geo_data)
    sector_adj = plan["sector_adjustments"]
    by_symbol = {}

    for item in existing_watchlist or []:
        sym = item.get("symbol", "")
        if sym and (sym.endswith(".NS") or sym.endswith(".BO")):
            c = dict(item)
            c.setdefault("sector", item.get("sector") or item.get("category", "Watchlist"))
            by_symbol[sym] = c

    for sym in (open_positions or {}).keys():
        if sym and (sym.endswith(".NS") or sym.endswith(".BO")) and sym not in by_symbol:
            by_symbol[sym] = {
                "symbol": sym,
                "name": sym,
                "category": "Open Position",
                "sector": "Open Position",
            }

    ordered_sectors = sorted(
        MARKET_UNIVERSE.keys(),
        key=lambda s: sector_adj.get(s, 0),
        reverse=True,
    )
    for sec in ordered_sectors:
        for item in MARKET_UNIVERSE[sec]:
            sym = item.get("symbol", "")
            if sym and (sym.endswith(".NS") or sym.endswith(".BO")) and sym not in by_symbol:
                by_symbol[sym] = {
                    "symbol": sym,
                    "name": item.get("name", sym),
                    "category": item.get("category", sec),
                    "sector": sec,
                    "market_discovery": True,
                }
            elif sym in by_symbol:
                by_symbol[sym].setdefault("sector", sec)

    return list(by_symbol.values()), plan


def select_premarket_suggestions(
    analyzed_results: list[dict],
    geo_data: dict,
    geo_plan: dict,
    next_open_dt=None,
    prep_reason: str = "",
    max_suggestions: int = 10,
) -> dict:
    """Rank previous-trading-day NSE setups + geopolitics alignment for next market open."""
    next_open = next_open_dt or get_next_nse_open()
    ranked = []
    for r in analyzed_results or []:
        if not r.get("symbol") or r.get("price") is None:
            continue
        sig = r.get("signal", "WAIT")
        if sig == "EXIT REVIEW":
            continue
        score = int(r.get("score", 0) or 0)
        geo_bonus = int(r.get("geo_sector_bonus", 0) or 0)
        rr = float(r.get("risk_reward_ratio", 0) or 0)
        strength = int(r.get("signal_strength", 0) or 0)
        adx_val = float(r.get("adx") or 0.0)
        priority = (
            1 if sig == "BUY CANDIDATE" else (0.5 if sig == "WATCH" else 0),
            score,
            geo_bonus,
            rr >= 2.0,
            rr,
            strength,
            adx_val,
        )
        ranked.append((priority, r))

    ranked.sort(key=lambda x: x[0], reverse=True)
    suggestions = []
    for _, r in ranked[:max_suggestions]:
        suggestions.append({
            "symbol": r["symbol"],
            "name": r.get("name", r["symbol"]),
            "sector": r.get("sector") or r.get("category", ""),
            "signal": r.get("signal", "WAIT"),
            "score": r.get("score", 0),
            "signal_strength": r.get("signal_strength", 0),
            "geo_sector_bonus": r.get("geo_sector_bonus", 0),
            "last_close": r.get("price"),
            "stop_loss": r.get("stop_loss"),
            "target_price": r.get("target_price"),
            "risk_reward_ratio": r.get("risk_reward_ratio", 0),
            "adx": r.get("adx"),
            "vwap": r.get("vwap"),
            "rsi": r.get("rsi"),
            "reasons": (r.get("reasons") or [])[:4],
        })

    return {
        "prepared_at": datetime.now(IST).isoformat(),
        "next_open_ist": next_open.isoformat(),
        "next_open_label": next_open.strftime("%a %d %b %Y, %H:%M IST"),
        "prep_reason": prep_reason or get_market_status_detail(),
        "geo_sentiment": (geo_data or {}).get("sentiment", "Neutral"),
        "geo_score": int((geo_data or {}).get("score", 0) or 0),
        "geo_regime": geo_plan.get("regime", "BALANCED"),
        "favored_sectors": geo_plan.get("favored_sectors", []),
        "total_analyzed": len([r for r in (analyzed_results or []) if r.get("price") is not None]),
        "suggestions": suggestions,
    }


def build_autonomous_scan_universe(
    existing_watchlist: list[dict],
    open_positions: dict,
    geo_data: dict,
    include_full_market: bool = True,
    respect_market_hours: bool = False,
    scan_mode: str = "active_markets",
    now=None,
) -> tuple[list[dict], dict]:
    """
    Assemble the deduplicated scan universe:
      - Open positions (always monitored)
      - Existing watchlist items
      - Full MARKET_UNIVERSE (when include_full_market=True), ordered with
        geopolitics-favored sectors first.
    """
    plan = get_geopolitics_sector_plan(geo_data)
    sector_adj = plan["sector_adjustments"]

    by_symbol = {}

    # 1. Existing watchlist (preserves user metadata & auto_added flags)
    for item in existing_watchlist or []:
        sym = item.get("symbol")
        if not sym:
            continue
        copy_item = dict(item)
        copy_item.setdefault("sector", item.get("sector") or item.get("category", "Watchlist"))
        by_symbol[sym] = copy_item

    # 2. Open positions not already in watchlist
    for sym in (open_positions or {}).keys():
        if sym not in by_symbol:
            by_symbol[sym] = {
                "symbol": sym,
                "name": sym,
                "category": "Open Position",
                "sector": "Open Position",
            }

    # 3. Complete Market Universe (ordered by geopolitics favorability)
    if include_full_market:
        ordered_sectors = sorted(
            MARKET_UNIVERSE.keys(),
            key=lambda s: sector_adj.get(s, 0),
            reverse=True,
        )
        for sec in ordered_sectors:
            for item in MARKET_UNIVERSE[sec]:
                sym = item["symbol"]
                if sym not in by_symbol:
                    by_symbol[sym] = {
                        "symbol": sym,
                        "name": item.get("name", sym),
                        "category": item.get("category", sec),
                        "sector": sec,
                        "market_discovery": True,
                    }
                else:
                    by_symbol[sym].setdefault("sector", sec)

    # Mark holiday / pre-market staged suggestions so open cycles evaluate & prioritize them
    premarket = load_premarket_plan()
    staged_syms = {
        s["symbol"]
        for s in (premarket.get("suggestions") or [])
        if isinstance(s, dict) and s.get("symbol")
    }
    for sym, item in by_symbol.items():
        if sym in staged_syms:
            item["premarket_staged"] = True

    items = list(by_symbol.values())
    items.sort(key=lambda it: (1 if it.get("premarket_staged") else 0), reverse=True)

    # Apply market-hours filter if running in scheduled autonomous background mode,
    # while always retaining open positions so exits/trailing stops still run.
    if respect_market_hours:
        open_syms = set((open_positions or {}).keys())
        if scan_mode == "active_markets":
            items = [
                it
                for it in items
                if it["symbol"] in open_syms or is_symbol_market_open(it["symbol"], now=now)
            ]
        elif scan_mode == "nse_only" and not is_market_open(now=now):
            items = [it for it in items if it["symbol"] in open_syms]

    return items, plan


def curate_watchlist(
    watchlist: list[dict],
    scan_results: list[dict],
    geo_plan: dict,
    open_positions: dict,
    max_size: int = 35,
) -> tuple[list[dict], list[str], list[str]]:
    """
    Autonomously update watchlist based on full-market scan + geopolitics alignment:
      - Promote top-scoring non-watchlist BUY CANDIDATE / high-conviction WATCH symbols.
      - Never remove user's manually added entries or currently open positions.
      - Prune weakest stale auto_added symbols if list exceeds *max_size*.
    Returns (updated_watchlist, added_symbols, removed_symbols).
    """
    updated = [dict(w) for w in (watchlist or []) if w.get("symbol")]
    existing_syms = {w["symbol"] for w in updated}
    open_syms = set((open_positions or {}).keys())
    result_by_sym = {
        r["symbol"]: r
        for r in (scan_results or [])
        if isinstance(r, dict) and r.get("symbol")
    }

    # Rank non-watchlist candidates
    candidates = []
    for r in scan_results or []:
        sym = r.get("symbol")
        if not sym or sym in existing_syms or r.get("price") is None:
            continue
        sig = r.get("signal")
        score = int(r.get("score", 0) or 0)
        strength = int(r.get("signal_strength", 0) or 0)
        geo_bonus = int(r.get("geo_sector_bonus", 0) or 0)
        if sig == "BUY CANDIDATE" or (sig == "WATCH" and score + geo_bonus >= 3 and strength >= 65):
            rank_val = (
                (100 if sig == "BUY CANDIDATE" else 40)
                + score * 10
                + geo_bonus * 8
                + strength * 0.2
                + float(r.get("risk_reward_ratio", 0) or 0) * 5
            )
            candidates.append((rank_val, r))

    candidates.sort(key=lambda x: x[0], reverse=True)

    added_symbols = []
    now_str = datetime.now(IST).strftime("%Y-%m-%d %H:%M")
    # Promote up to 5 strongest new discoveries per scan cycle
    for _, r in candidates[:5]:
        sym = r["symbol"]
        sec = r.get("sector") or r.get("category") or "Market"
        updated.append({
            "symbol": sym,
            "name": r.get("name") or sym,
            "category": r.get("category") or sec,
            "sector": sec,
            "auto_added": True,
            "added_reason": (
                f"Auto-picked: {r.get('signal')} (Score {r.get('score')}, "
                f"{geo_plan.get('regime', 'BALANCED')})"
            ),
            "added_at": now_str,
        })
        existing_syms.add(sym)
        added_symbols.append(sym)

    # Prune weakest stale auto-added entries if watchlist grows beyond max_size
    removed_symbols = []
    if len(updated) > max_size:
        auto_removable = []
        for idx, item in enumerate(updated):
            sym = item["symbol"]
            if item.get("auto_added") and sym not in open_syms and sym not in added_symbols:
                r = result_by_sym.get(sym, {})
                score = int(r.get("score", 0) or 0)
                sig = r.get("signal", "WAIT")
                priority = (0 if sig == "EXIT REVIEW" else (1 if sig == "WAIT" else 2), score)
                auto_removable.append((priority, idx, sym))
        auto_removable.sort(key=lambda x: x[0])

        to_remove_indices = set()
        excess = len(updated) - max_size
        for _, idx, sym in auto_removable[:excess]:
            to_remove_indices.add(idx)
            removed_symbols.append(sym)

        if to_remove_indices:
            updated = [it for i, it in enumerate(updated) if i not in to_remove_indices]

    return updated, added_symbols, removed_symbols
