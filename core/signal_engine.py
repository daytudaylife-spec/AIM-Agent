import pandas as pd
from core.indicators import (
    calculate_rsi, calculate_ema, calculate_macd,
    calculate_atr, calculate_support_resistance, calculate_volume_ma
)

def analyze_asset(symbol, df, geopolitics_score=0, params=None):
    """
    Analyze a single asset using deterministic technical indicators.
    geopolitics_score: -10 to +10 modifier from geopolitics module.
    params: optional dict overriding hardcoded thresholds (adaptive layer):
      rsi_oversold, rsi_overbought, volume_ratio, atr_multiplier,
      buy_threshold, geo_weight, rr_gate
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
            "stop_loss": None,
            "suggested_allocation": 0,
            "atr": None,
            "support": None,
            "resistance": None,
            "volume_confirmed": False,
            "risk_reward_ratio": 0
        }

    close = df['Close']
    high = df['High']
    low = df['Low']

    rsi = calculate_rsi(close, 14).iloc[-1]
    ema20 = calculate_ema(close, 20).iloc[-1]
    ema50 = calculate_ema(close, 50).iloc[-1]
    macd, macd_signal, _ = calculate_macd(close)
    atr = calculate_atr(high, low, close, 14).iloc[-1]
    support, resistance = calculate_support_resistance(df)

    price = float(close.iloc[-1])
    reasons = []
    score = 0

    # Resolve thresholds: params > hardcoded defaults
    p = params or {}
    rsi_oversold = p.get("rsi_oversold", 30)
    rsi_overbought = p.get("rsi_overbought", 70)
    vol_ratio_threshold = p.get("volume_ratio", 1.2)
    atr_mult = p.get("atr_multiplier", 2.0)
    buy_threshold = p.get("buy_threshold", 3)
    geo_weight = p.get("geo_weight", 1)
    rr_gate = p.get("rr_gate", 2.0)

    # Trend
    if pd.notna(ema20) and pd.notna(ema50):
        if ema20 > ema50:
            score += 1
            reasons.append("EMA20 > EMA50 (Uptrend)")
        else:
            score -= 1
            reasons.append("EMA20 < EMA50 (Downtrend)")

    # RSI
    if pd.notna(rsi):
        if rsi < rsi_oversold:
            score += 1
            reasons.append(f"RSI Oversold ({rsi:.1f})")
        elif rsi > rsi_overbought:
            score -= 1
            reasons.append(f"RSI Overbought ({rsi:.1f})")
        else:
            reasons.append(f"RSI Neutral ({rsi:.1f})")

    # MACD
    if pd.notna(macd.iloc[-1]) and pd.notna(macd_signal.iloc[-1]):
        if macd.iloc[-1] > macd_signal.iloc[-1]:
            score += 1
            reasons.append("MACD Bullish")
        else:
            score -= 1
            reasons.append("MACD Bearish")

    # Support / Resistance
    if price <= support * 1.02:
        score += 1
        reasons.append("Near Support Zone")
    if price >= resistance * 0.98:
        score -= 1
        reasons.append("Near Resistance Zone")

    # Volume confirmation
    volume_col = 'Volume' if 'Volume' in df.columns else ('volume' if 'volume' in df.columns else None)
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
    else:
        volume_confirmed = False
        volume = None
        vol_ratio = 1.0

    # --- Geopolitics Modifier (gated by geo_weight) ---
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

    # Signal Classification (configurable buy_threshold)
    if score >= buy_threshold:
        signal = "BUY CANDIDATE"
    elif score <= -2:
        signal = "EXIT REVIEW"
    elif score == 2 and buy_threshold > 2:
        signal = "WATCH"
    elif score == 1 and buy_threshold > 1:
        signal = "WAIT"
    else:
        signal = "WAIT"

    stop_loss = round(price - (atr_mult * atr), 2) if pd.notna(atr) else None

    # Signal strength: normalized 0-100 from raw score (-5 to +5)
    signal_strength = round(max(0, min(100, ((score + 5) / 10.0) * 100)))

    # Risk:Reward ratio (potential target vs risk)
    if pd.notna(stop_loss) and stop_loss < price:
        risk = price - stop_loss
        reward = rr_gate * risk  # target = rr_gate × risk
        risk_reward_ratio = round(reward / risk, 2) if risk > 0 else 0
    else:
        risk_reward_ratio = 0

    return {
        "symbol": symbol,
        "signal": signal,
        "score": score,
        "signal_strength": signal_strength,
        "reasons": reasons,
        "price": round(price, 2),
        "rsi": round(float(rsi), 2) if pd.notna(rsi) else None,
        "ema20": round(float(ema20), 2) if pd.notna(ema20) else None,
        "ema50": round(float(ema20), 2) if pd.notna(ema50) else None,
        "stop_loss": stop_loss,
        "atr": round(float(atr), 2) if pd.notna(atr) else None,
        "support": support,
        "resistance": resistance,
        "volume_confirmed": volume_confirmed,
        "risk_reward_ratio": risk_reward_ratio
    }