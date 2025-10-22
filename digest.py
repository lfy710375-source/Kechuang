# -*- coding: utf-8 -*-
"""
科创研习社币圈资讯推送脚本
每小时自动运行，整合最新币圈新闻并推送至 PushPlus
"""

import os, re, time, json, datetime, requests, feedparser, urllib.parse

# === 环境变量：在 GitHub Secrets 中设置 PUSHPLUS_TOKEN ===
PUSHPLUS_TOKEN = os.environ.get("PUSHPLUS_TOKEN", "").strip()
TIMEOUT = 25
UA = {"User-Agent": "Mozilla/5.0 (CryptoDigest/1.0 GitHubActions)"}

# === 数据源 ===
NITTERS = [
    "https://nitter.net",
    "https://nitter.poast.org",
    "https://nitter.tiekoetter.com",
    "https://nitter.domain.glass",
    "https://nitter.lacontrevoie.fr",
]

def nitter_feeds(h): 
    return [f"{u.rstrip('/')}/{h}/rss" for u in NITTERS]

EX_RSS = [
    "https://www.binance.com/zh-CN/support/announcement/rss",
    "https://www.okx.com/announcements/rss",
    "https://announcements.bybit.com/rss/zh-CN.xml",
    *nitter_feeds("binance"),
    *nitter_feeds("OKX"),
    *nitter_feeds("Bybit_Official"),
]

MEDIA_RSS = [
    "https://www.coindesk.com/arc/outboundfeeds/rss/",
    "https://cointelegraph.com/rss",
    "https://decrypt.co/feed",
    *nitter_feeds("WuBlockchain"),
]

ECO_RSS = [
    *nitter_feeds("arbitrum"),
    *nitter_feeds("optimismFND"),
    *nitter_feeds("zksync"),
    *nitter_feeds("solana"),
    *nitter_feeds("0xPolygon"),
    *nitter_feeds("avax"),
    *nitter_feeds("AptosLabs"),
    *nitter_feeds("SuiNetwork"),
    *nitter_feeds("ton_blockchain"),
    *nitter_feeds("BuildOnBase"),
]

STATUSPAGES = [
    ("Binance", "https://status.binance.com"),
    ("OKX", "https://status.okx.com"),
    ("Bybit", "https://status.bybit.com"),
]

# === 工具函数 ===
def fetch_rss(url):
    try:
        r = requests.get(url, headers=UA, timeout=TIMEOUT)
        r.raise_for_status()
        fp = feedparser.parse(r.content)
        out = []
        for e in fp.entries[:40]:
            title = (getattr(e, "title", "") or "").strip()
            link = (getattr(e, "link", "") or "").strip()
            summary = (getattr(e, "summary", "") or "").strip()
            pub = (getattr(e, "published", "") or getattr(e, "updated", "") or "")
            ts = pub.replace("T", " ").replace("Z", "").split("+")[0].strip()
            out.append({"source": url, "title": title, "summary": summary, "link": link, "ts": ts})
        return out
    except Exception:
        return []

def fetch_statuspage(base, name):
    url = base.rstrip("/") + "/api/v2/summary.json"
    try:
        r = requests.get(url, headers=UA, timeout=TIMEOUT)
        r.raise_for_status()
        j = r.json()
    except:
        return []
    out = []
    incidents = (j.get("incidents") or []) + (j.get("scheduled_maintenances") or [])
    for inc in incidents[:10]:
        title = inc.get("name") or ""
        status = inc.get("status") or ""
        ts = (inc.get("created_at") or "").replace("T", " ").replace("Z", "")
        link = inc.get("shortlink") or base
        summary = inc.get("impact") or status
        out.append({
            "source": f"status_{name.lower()}",
            "title": f"[{name} 状态] {title}",
            "summary": summary,
            "link": link,
            "ts": ts,
        })
    return out

# === 中文关键词替换 ===
REPLACE = [
    (r"listing", "上线"),
    (r"perpetual", "永续"),
    (r"margin", "杠杆"),
    (r"futures", "期货"),
    (r"airdrop", "空投"),
    (r"testnet", "测试网"),
    (r"mainnet", "主网"),
    (r"snapshot", "快照"),
    (r"claim", "领取"),
    (r"maintenance", "维护"),
    (r"suspend", "暂停"),
    (r"resume", "恢复"),
]

def zhify(text):
    s = text or ""
    for pat, rep in REPLACE:
        s = re.sub(pat, rep, s, flags=re.IGNORECASE)
    return s.strip()

def classify(title):
    t = title.lower()
    if any(k in t for k in ["上线", "launch", "maintenance", "暂停", "恢复", "listing"]):
        return "🔥 新币/运营"
    if any(k in t for k in ["空投", "testnet", "测试网", "mainnet", "主网", "快照", "领取"]):
        return "💧 测试网/空投"
    if any(k in t for k in ["whale", "巨鲸", "on-chain", "链上"]):
        return "🐳 链上鲸鱼"
    if any(k in t for k in ["binance", "okx", "bybit", "status"]):
        return "📣 交易所更新"
    if any(k in t for k in ["solana", "arbitrum", "optimism", "polygon", "avax"]):
        return "🌐 生态叙事"
    return "🏦 媒体头条"

# === 整理与推送 ===
def build_md(buckets):
    now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
    out = [f"**北京时间：{now}**  \n**科创研习社专用**\n"]
    for k, v in buckets.items():
        if not v: continue
        out.append(f"### {k}\n")
        for it in v[:8]:
            out.append(f"- {zhify(it['title'])}\n  ⏱ {it['ts']}  |  🔗 [原文]({it['link']})")
        out.append("")
    return "\n".join(out)

def push_to_pushplus(title, content):
    if not PUSHPLUS_TOKEN:
        print("⚠️ 未设置 PUSHPLUS_TOKEN"); return
    url = "https://www.pushplus.plus/send"
    data = {
        "token": PUSHPLUS_TOKEN,
        "title": title,
        "content": content,
        "template": "markdown"
    }
    try:
        r = requests.post(url, json=data, timeout=TIMEOUT)
        print("✅ PushPlus 返回：", r.text[:120])
    except Exception as e:
        print("❌ 推送异常：", e)

# === 主函数 ===
def main():
    print("🚀 正在抓取币圈资讯……")
    items = []
    for src in EX_RSS + MEDIA_RSS + ECO_RSS:
        items += fetch_rss(src)
    for n, s in STATUSPAGES:
        items += fetch_statuspage(s, n)

    uniq, seen = [], set()
    for it in items:
        lk = it["link"]
        if lk in seen: continue
        seen.add(lk)
        uniq.append(it)

    buckets = {}
    for it in uniq:
        cat = classify(it["title"])
        buckets.setdefault(cat, []).append(it)

    md = build_md(buckets)
    push_to_pushplus("【小时快报】去重·中文化·置顶 — 科创研习社专用", md)

if __name__ == "__main__":
    main()
