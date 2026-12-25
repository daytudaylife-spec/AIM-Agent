import pandas as pd

from core.indicators import (
    calculate_adx,
    calculate_atr,
    calculate_ema,
    calculate_macd,
    calculate_rsi,
    calculate_support_resistance,
    calculate_volume_ma,
    calculate_vwap,
)


def analyze_asset(symbol, df, geopolitics_score=0, params=None):
    """
    Analyze a single asset using deterministic technical indicators:
      - Trend (EMA20 vs EMA50) + ADX trend strength
      - RSI (oversold/overbought + healthy uptrend pullback continuation)
      - MACD bullish/bearish & histogram momentum
      - VWAP institutional bias + Volume confirmation
      - Support/Resistance & Geopolitics modifier
    """
    if df is None or df.empty or len(df) < 50:
        return {
            "symbol": symbol,
            "signal": "DATA UNAVAILABLE",
            "score": 0,
            "signal_strength": 0,
            "reasons": ["Insufficient market data (< 50 candles)"],
            "price": None,
            "rsi": None,
            "ema20": None,
            "ema50": None,
            "adx": None,
            "vwap": None,
            "macd_signal": None,
            "stop_loss": None,
            "target_price": None,
            "suggested_allocation": 0,
            "atr": None,
            "support": None,
            "resistance": None,
            "volume_confirmed": False,
            "risk_reward_ratio": 0,
        }

    close = df["Close"]
    high = df["High"]
    low = df["Low"]

    rsi = calculate_rsi(close, 14).iloc[-1]
    ema20 = calculate_ema(close, 20).iloc[-1]
    ema50 = calculate_ema(close, 50).iloc[-1]
    macd, macd_signal, macd_hist = calculate_macd(close)
    atr = calculate_atr(high, low, close, 14).iloc[-1]
    adx = calculate_adx(high, low, close, 14).iloc[-1]
    support, resistance = calculate_support_resistance(df)

    volume_col = "Volume" if "Volume" in df.columns else ("volume" if "volume" in df.columns else None)
    vwap = calculate_vwap(high, low, close, df[volume_col], 20).iloc[-1] if volume_col else None

    price = float(close.iloc[-1])
    reasons = []
    score = 0

    p = params or {}
    rsi_oversold = p.get("rsi_oversold", 30)
    rsi_overbought = p.get("rsi_overbought", 70)
    vol_ratio_threshold = p.get("volume_ratio", 1.2)
    atr_mult = p.get("atr_multiplier", 2.0)
    buy_threshold = p.get("buy_threshold", 3)
    geo_weight = p.get("geo_weight", 1)
    rr_gate = p.get("rr_gate", 2.0)

    # Trend
    uptrend = bool(pd.notna(ema20) and pd.notna(ema50) and ema20 > ema50)
    if pd.notna(ema20) and pd.notna(ema50):
        if uptrend:
            score += 1
            reasons.append("EMA20 > EMA50 (Uptrend)")
        else:
            score -= 1
            reasons.append("EMA20 < EMA50 (Downtrend)")

    # RSI + Uptrend Pullback Continuation
    if pd.notna(rsi):
        if rsi < rsi_oversold:
            score += 1
            reasons.append(f"RSI Oversold ({rsi:.1f})")
        elif rsi > rsi_overbought:
            score -= 1
            reasons.append(f"RSI Overbought ({rsi:.1f})")
        elif uptrend and 45 <= float(rsi) <= 64 and pd.notna(macd_hist.iloc[-1]) and macd_hist.iloc[-1] > 0:
            score += 1
            reasons.append(f"Uptrend Pullback Continuation (RSI {rsi:.1f})")
        else:
            reasons.append(f"RSI Neutral ({rsi:.1f})")

    # MACD
    macd_state = "Neutral"
    if pd.notna(macd.iloc[-1]) and pd.notna(macd_signal.iloc[-1]):
        if macd.iloc[-1] > macd_signal.iloc[-1]:
            score += 1
            macd_state = "Bullish"
            reasons.append("MACD Bullish")
        else:
            score -= 1
            macd_state = "Bearish"
            reasons.append("MACD Bearish")

    # ADX trend confirmation (only strengthens clear directional moves)
    if pd.notna(adx) and float(adx) >= 22.0:
        if uptrend and macd_state == "Bullish":
            score += 1
            reasons.append(f"ADX Strong Trend ({adx:.1f})")
        elif (not uptrend) and macd_state == "Bearish":
            score -= 1
            reasons.append(f"ADX Strong Downtrend ({adx:.1f})")

    # Support / Resistance
    if price <= support * 1.02:
        score += 1
        reasons.append("Near Support Zone")
    if price >= resistance * 0.98:
        score -= 1
        reasons.append("Near Resistance Zone")

    # Volume + VWAP confirmation
    if len(df) >= 20 and volume_col:
        vol_ma = calculate_volume_ma(df[volume_col], 20).iloc[-1]
        volume = float(df[volume_col].iloc[-1])
        vol_ratio = volume / vol_ma if vol_ma > 0 else 1.0
        volume_confirmed = vol_ratio > vol_ratio_threshold
        if volume_confirmed:
            score += 1
            reasons.append(f"Volume Surge ({vol_ratio:.1f}x avg)")
        else:
            reasons.append(f"Volume Low ({vol_ratio:.1f}x avg)")
        if vwap is not None and pd.notna(vwap) and float(vwap) > 0:
            if price > float(vwap) and uptrend:
                reasons.append(f"Above VWAP (₹{float(vwap):.2f})")
            elif price < float(vwap) and not uptrend:
                reasons.append(f"Below VWAP (₹{float(vwap):.2f})")
    else:
        volume_confirmed = False

    # Geopolitics Modifier
    if geo_weight == 1:
        if geopolitics_score >= 3:
            score += 1
            reasons.append("Geopolitics: Bullish sentiment (+1)")
        elif geopolitics_score <= -3:
            score -= 1
            reasons.append("Geopolitics: Bearish sentiment (-1)")
        else:
            reasons.append(f"Geopolitics: Neutral ({geopolitics_score})")
    else:
        reasons.append("Geopolitics: Ignored (adaptive weight=0)")

    # Signal Classification
    if score >= buy_threshold:
        signal = "BUY CANDIDATE"
    elif score <= -2:
        signal = "EXIT REVIEW"
    elif score == 2 and buy_threshold > 2:
        signal = "WATCH"
    else:
        signal = "WAIT"

    stop_loss = round(float(price - (atr_mult * atr)), 2) if pd.notna(atr) else None

    # Signal strength normalized 0-100 across [-6, +6]
    signal_strength = int(round(max(0, min(100, ((score + 6) / 12.0) * 100))))

    # Dynamic structural Risk:Reward ratio
    target_price = None
    if stop_loss is not None and stop_loss < price:
        risk = price - stop_loss
        if resistance is not None and price < resistance * 0.98:
            target_price = resistance
        else:
            channel = max(
                (resistance - support) if (resistance is not None and support is not None) else 0.0,
                (atr * rr_gate * atr_mult) if pd.notna(atr) else price * 0.03,
            )
            target_price = price + channel
        reward = max(0.0, float(target_price - price))
        risk_reward_ratio = round(float(reward / risk), 2) if risk > 0 else 0.0
    else:
        risk_reward_ratio = 0.0

    return {
        "symbol": symbol,
        "signal": signal,
        "score": score,
        "signal_strength": signal_strength,
        "reasons": reasons,
        "price": round(price, 2),
        "rsi": round(float(rsi), 2) if pd.notna(rsi) else None,
        "ema20": round(float(ema20), 2) if pd.notna(ema20) else None,
        "ema50": round(float(ema50), 2) if pd.notna(ema50) else None,
        "adx": round(float(adx), 2) if pd.notna(adx) else None,
        "vwap": round(float(vwap), 2) if (vwap is not None and pd.notna(vwap)) else None,
        "macd_signal": macd_state,
        "stop_loss": stop_loss,
        "target_price": round(float(target_price), 2) if target_price is not None else None,
        "atr": round(float(atr), 2) if pd.notna(atr) else None,
        "support": round(float(support), 2) if support is not None else None,
        "resistance": round(float(resistance), 2) if resistance is not None else None,
        "volume_confirmed": volume_confirmed,
        "risk_reward_ratio": risk_reward_ratio,
    }
