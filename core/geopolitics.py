import json
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta
from config import IST, GEOPOLITICS_FILE, GEOPOLITICS_REFRESH_MINUTES, GEOPOLITICS_SENTIMENT_DEFAULT

def load_json(path, default):
    try:
        with open(path, 'r', encoding='utf-8') as f:
            return json.load(f)
    except Exception:
        return default

def save_json(path, data):
    with open(path, 'w', encoding='utf-8') as f:
        json.dump(data, f, indent=2, default=str)

# Free RSS feeds for Indian market news (fallback if any fails)
GEO_RSS_FEEDS = [
    "https://www.moneycontrol.com/rss/latestnews.xml",
    "https://economictimes.indiatimes.com/markets/stocks/rssfeeds/2146842930.cms",
    "https://www.business-standard.com/rss/markets-106.rss",
]

GEO_KEYWORDS_BULLISH = [
    "rally", "surge", "gain", "rise", "bullish", "record high", "uptick",
    "foreign institutional", "fii buying", "inflow", "reforms", "gdp growth",
    "rate cut", "easing", "stimulus", "positive", "optimistic"
]

GEO_KEYWORDS_BEARISH = [
    "crash", "fall", "decline", "bearish", "plunge", "slump", "war",
    "conflict", "tension", "sanction", "inflation", "rate hike", "outflow",
    "fii selling", "recession", "uncertainty", "volatility", "negative",
    "geopolitical tension", "oil price surge", "rupee falls"
]

def fetch_rss_headlines(urls):
    headlines = []
    for url in urls:
        try:
            req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
            with urllib.request.urlopen(req, timeout=10) as resp:
                data = resp.read()
            root = ET.fromstring(data)
            for item in root.findall('.//item')[:5]:
                title = item.find('title')
                if title is not None and title.text:
                    headlines.append(title.text.strip())
        except Exception:
            continue
    return headlines

def score_headlines(headlines):
    score = 0
    matched = []
    for h in headlines:
        lower = h.lower()
        bull_count = sum(1 for k in GEO_KEYWORDS_BULLISH if k in lower)
        bear_count = sum(1 for k in GEO_KEYWORDS_BEARISH if k in lower)
        if bull_count > bear_count:
            score += 1
            matched.append(f"🟢 {h[:80]}")
        elif bear_count > bull_count:
            score -= 1
            matched.append(f"🔴 {h[:80]}")
    return score, matched

def get_manual_score(sentiment):
    if sentiment == "Bullish":
        return 5, "Manual: Bullish geopolitical outlook"
    elif sentiment == "Bearish":
        return -5, "Manual: Bearish geopolitical outlook"
    return 0, "Manual: Neutral geopolitical outlook"

def refresh_geopolitics(manual_sentiment=None):
    """
    Refresh geopolitics sentiment.
    Returns dict with score, reasons, and headlines.
    """
    now = datetime.now(IST)
    data = load_json(GEOPOLITICS_FILE, {
        "sentiment": GEOPOLITICS_SENTIMENT_DEFAULT,
        "score": 0,
        "reasons": [],
        "headlines": [],
        "last_refresh": str(now)
    })

    # Auto refresh from RSS if enough time passed or manual override
    last_refresh_str = data.get("last_refresh", "2000-01-01")
    try:
        last_refresh = datetime.fromisoformat(last_refresh_str)
        if last_refresh.tzinfo is None:
            last_refresh = last_refresh.replace(tzinfo=IST)
    except Exception:
        last_refresh = datetime.now(IST) - timedelta(hours=99)

    should_refresh = (now - last_refresh) > timedelta(minutes=GEOPOLITICS_REFRESH_MINUTES)
    # Always fetch if we have no headlines yet (first run / missing data)
    if not data.get("headlines"):
        should_refresh = True

    if should_refresh:
        try:
            headlines = fetch_rss_headlines(GEO_RSS_FEEDS)
            rss_score, matched = score_headlines(headlines)
            # Combine RSS score with manual sentiment
            manual_score, manual_reason = get_manual_score(data.get("sentiment", GEOPOLITICS_SENTIMENT_DEFAULT))
            total_score = max(-10, min(10, rss_score + manual_score))
            data["score"] = total_score
            data["headlines"] = matched[:10]
            data["reasons"] = [manual_reason] + [f"RSS: {m}" for m in matched[:5]]
            data["last_refresh"] = str(now)
            save_json(GEOPOLITICS_FILE, data)
        except Exception as e:
            # Keep old data if refresh fails
            pass
    else:
        # Ensure we have a score even if no refresh
        if "score" not in data:
            manual_score, manual_reason = get_manual_score(data.get("sentiment", GEOPOLITICS_SENTIMENT_DEFAULT))
            data["score"] = manual_score
            data["reasons"] = [manual_reason]
            save_json(GEOPOLITICS_FILE, data)

    return data

def set_manual_sentiment(sentiment):
    data = load_json(GEOPOLITICS_FILE, {
        "sentiment": GEOPOLITICS_SENTIMENT_DEFAULT,
        "score": 0,
        "reasons": [],
        "headlines": [],
        "last_refresh": str(datetime.now(IST))
    })
    data["sentiment"] = sentiment
    manual_score, manual_reason = get_manual_score(sentiment)
    data["score"] = max(-10, min(10, manual_score))
    data["reasons"] = [manual_reason]
    data["last_refresh"] = str(datetime.now(IST))
    save_json(GEOPOLITICS_FILE, data)
    return data