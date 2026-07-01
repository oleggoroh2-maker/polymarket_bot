import requests
import sqlite3
from datetime import datetime, timezone

DB = "polymarket.db"

# ---------------- SETTINGS ----------------
MIN_LIQUIDITY = 10
MIN_DAYS_LEFT = 30


# ---------------- DB ----------------
def init_db():
    conn = sqlite3.connect(DB)
    c = conn.cursor()

    c.execute("""
        CREATE TABLE IF NOT EXISTS prices (
            id TEXT,
            price REAL,
            timestamp DATETIME
        )
    """)

    conn.commit()
    conn.close()


def save_price(market_id, price):
    conn = sqlite3.connect(DB)
    c = conn.cursor()

    c.execute("""
        INSERT INTO prices (id, price, timestamp)
        VALUES (?, ?, ?)
    """, (
        market_id,
        price,
        datetime.now(timezone.utc)
    ))

    conn.commit()
    conn.close()


def get_history(market_id, limit=5):
    conn = sqlite3.connect(DB)
    c = conn.cursor()

    c.execute("""
        SELECT price FROM prices
        WHERE id = ?
        ORDER BY timestamp DESC
        LIMIT ?
    """, (market_id, limit))

    rows = c.fetchall()
    conn.close()

    return [r[0] for r in rows]


# ---------------- API ----------------
def get_markets():
    url = "https://gamma-api.polymarket.com/markets"

    r = requests.get(
        url,
        params={"closed": "false", "limit": 1000},
        timeout=30
    )
    r.raise_for_status()
    return r.json()


# ---------------- FILTER ----------------
def detect_category(title):
    t = title.lower()

    if any(x in t for x in ["bitcoin", "btc", "eth", "ethereum", "crypto"]):
        return "₿ CRYPTO"

    if any(x in t for x in ["ai", "openai", "nvidia", "tesla"]):
        return "🤖 AI/TECH"

    if any(x in t for x in ["etf", "fund"]):
        return "📈 ETF"

    return "📦 OTHER"


def is_bad_market(title):
    t = title.lower()

    bad = [
        "prison",
        "sentenced",
        "jail",
        "criminal",
        "arrest",
        "convicted"
    ]

    return any(x in t for x in bad)


# ---------------- MOMENTUM ----------------
def momentum(history):

    if len(history) < 2:
        return 0, "🆕 NEW"

    latest = history[0]
    oldest = history[-1]

    if oldest == 0:
        return 0, "⚪ FLAT"

    pct = ((latest - oldest) / oldest) * 100

    if pct <= -50:
        return pct, "🔥 STRONG DIP"

    if pct <= -20:
        return pct, "📉 DIP"

    if pct >= 50:
        return pct, "🚀 PUMP"

    if pct >= 20:
        return pct, "📈 GROWTH"

    return pct, "⚪ FLAT"


def score(price, pct):

    s = 0

    # price zone
    if price < 0.05:
        s += 40
    elif price < 0.15:
        s += 25
    else:
        s += 10

    # momentum
    if pct <= -50:
        s += 50
    elif pct <= -20:
        s += 30
    elif pct >= 50:
        s += 30

    return min(100, s)


# ---------------- SCAN ----------------
def scan():

    markets = get_markets()
    results = []

    for m in markets:

        try:

            market_id = m.get("id") or m.get("slug")
            title = m.get("question", "")
            price = float(m.get("lastTradePrice") or 0)
            liquidity = float(m.get("liquidityNum") or 0)

            if not market_id:
                continue

            if is_bad_market(title):
                continue

            end = m.get("endDate")
            if not end:
                continue

            end_dt = datetime.fromisoformat(end.replace("Z", "+00:00"))
            days_left = (end_dt - datetime.now(timezone.utc)).days

            if liquidity < MIN_LIQUIDITY:
                continue

            if days_left < MIN_DAYS_LEFT:
                continue

            # --- HISTORY MOMENTUM ---
            history = get_history(market_id)
            pct, signal = momentum(history)

            s = score(price, pct)
            category = detect_category(title)

            results.append({
                "title": title,
                "price": price,
                "liquidity": liquidity,
                "days_left": days_left,
                "category": category,
                "momentum": signal,
                "pct": pct,
                "score": s
            })

            save_price(market_id, price)

        except:
            continue

    return sorted(results, key=lambda x: -x["score"])


# ---------------- MAIN ----------------
init_db()

signals = scan()

print("\n🚀 MOMENTUM ENGINE v2 FIXED\n")
print(f"Found: {len(signals)} signals\n")

for s in signals[:30]:

    print("=" * 70)

    print(f"{s['momentum']} | score {s['score']}")
    print(f"📊 {s['title']}")
    print(f"🏷️ {s['category']}")
    print(f"💰 {s['price']:.4f}")
    print(f"📉 change: {s['pct']:.1f}%")
    print(f"💧 liquidity: {s['liquidity']:.0f}")
    print(f"⏳ {s['days_left']} days")

    print()