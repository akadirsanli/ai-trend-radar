#!/usr/bin/env python3
"""GitHub'daki yapay zekâ projelerini tarar, docs/data altına istatistik yazar.

Yalnızca standart kütüphane kullanır. GITHUB_TOKEN varsa daha hızlı çalışır.
Bir sorgu kalıcı olarak başarısız olursa hiçbir dosya yazılmadan çıkılır.
"""
import datetime as dt
import json
import os
import pathlib
import time
import urllib.error
import urllib.parse
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
DATA = ROOT / "docs" / "data"
SNAPS = DATA / "snapshots"

# konu etiketi -> (görünen ad, yalnızca keşifte kullanılan yakın etiketler)
TOPICS = {
    "ai-agents": ("AI ajanları", ["agentic-ai"]),
    "mcp": ("MCP", ["mcp-server", "model-context-protocol"]),
    "llm": ("Büyük dil modelleri", ["large-language-models"]),
    "claude-code": ("Claude Code", ["ai-coding", "codex"]),
    "rag": ("RAG", ["retrieval-augmented-generation"]),
    "generative-ai": ("Üretken AI", ["genai"]),
    "ollama": ("Yerel modeller (Ollama)", ["local-llm"]),
    "image-generation": ("Görsel üretimi", ["diffusion-models", "text-to-video"]),
    "text-to-speech": ("Metinden sese", ["speech-recognition"]),
    "computer-vision": ("Bilgisayarlı görü", []),
    "robotics": ("Robotik", []),
    "machine-learning": ("Makine öğrenmesi", ["deep-learning"]),
}
# Etiket kullanmayan yeni projeleri de yakalamak için
KEYWORDS = ['"AI agent"', "LLM", "Claude", '"MCP server"', '"AI model"']

# Konu sayımlarında hiç yıldız almamış, toplu açılan depolar dışarıda kalır.
# Değiştirilirse docs/data/monthly.json silinmelidir.
COUNTED = "stars:>=1"
MIN_STARS = 50      # izlemeye alınma eşiği
NEW_DAYS = 90       # "yeni proje" penceresi
KEEP_DAYS = 45      # saklanan günlük kayıt
MONTHS = 12

TOKEN = os.environ.get("GITHUB_TOKEN", "")
DELAY = 2.2 if TOKEN else 6.5
if os.environ.get("SEARCH_DELAY"):
    DELAY = float(os.environ["SEARCH_DELAY"])


def search(query, per_page=100):
    """(toplam sayı, projeler) döndürür; eksik sonuçta toplam None olur."""
    params = urllib.parse.urlencode(
        {"q": query, "sort": "stars", "order": "desc", "per_page": per_page})
    req = urllib.request.Request(
        "https://api.github.com/search/repositories?" + params,
        headers={"Accept": "application/vnd.github+json",
                 "User-Agent": "ai-trend-radar"})
    if TOKEN:
        req.add_header("Authorization", "Bearer " + TOKEN)
    body, error = None, None
    for attempt in range(5):
        time.sleep(DELAY)
        try:
            with urllib.request.urlopen(req, timeout=40) as r:
                body = json.load(r)
            if not body["incomplete_results"]:
                return body["total_count"], body["items"]
        except urllib.error.HTTPError as e:
            if e.code not in (403, 429, 500, 502, 503, 504):
                raise
            error = e
            wait = e.headers.get("Retry-After") or ""
            time.sleep(min(int(wait), 120) if wait.isdigit() else 20 * (attempt + 1))
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as e:
            error = e
            time.sleep(5 * (attempt + 1))
    if body is None:
        raise RuntimeError(f"sorgu başarısız: {query}: {error}")
    return None, body["items"]


def month_list(today):
    """Tamamlanmış son MONTHS ay, eskiden yeniye 'YYYY-MM'."""
    y, m, out = today.year, today.month, []
    for _ in range(MONTHS):
        y, m = (y - 1, 12) if m == 1 else (y, m - 1)
        out.append(f"{y}-{m:02d}")
    return out[::-1]


def month_range(ym):
    y, m = map(int, ym.split("-"))
    nxt = dt.date(y + m // 12, m % 12 + 1, 1)
    return f"{ym}-01..{nxt - dt.timedelta(days=1)}"


def baseline(today, days):
    """days gün önceki kayıt; o gün yoksa en çok 2 gün daha eskisi."""
    for extra in range(3):
        day = today - dt.timedelta(days=days + extra)
        path = SNAPS / f"{day}.json"
        if path.exists():
            return str(day), json.loads(path.read_text())
    return None, {}


def dump(path, obj):
    path.write_text(json.dumps(obj, ensure_ascii=False, separators=(",", ":")) + "\n",
                    encoding="utf-8")


def main():
    now = dt.datetime.now(dt.timezone.utc)
    today = now.date()
    ago = lambda n: today - dt.timedelta(days=n)
    repos = {}

    def add(items):
        for it in items:
            if it["stargazers_count"] < MIN_STARS or it["archived"] or it["fork"]:
                continue
            repos.setdefault(it["id"], {
                "id": it["id"], "name": it["full_name"],
                "desc": (it["description"] or "")[:200],
                "lang": it["language"], "stars": it["stargazers_count"],
                "forks": it["forks_count"], "created": it["created_at"][:10],
                # Projenin kendi etiketleri; hangi sorguda çıktığından bağımsız
                "topics": [t for t, (_, alias) in TOPICS.items()
                           if {t, *alias} & set(it.get("topics", []))]})

    # Pencereler tam günlerden oluşur; bugün henüz bitmediği için dahil değil.
    topics = []
    for tag, (label, extra) in TOPICS.items():
        print("konu:", tag, flush=True)
        total, items = search(f"topic:{tag}")
        add(items)
        last30, items = search(f"topic:{tag} created:{ago(30)}..{ago(1)} {COUNTED}")
        add(items)
        prev30, items = search(f"topic:{tag} created:{ago(60)}..{ago(31)} {COUNTED}")
        add(items)
        add(search(f"topic:{tag} created:{ago(NEW_DAYS)}..{ago(61)}")[1])
        for alias in extra:
            add(search(f"topic:{alias}")[1])
            add(search(f"topic:{alias} created:>={ago(NEW_DAYS)}")[1])
        growth = round((last30 / prev30 - 1) * 100, 1) if last30 is not None and prev30 else None
        topics.append({"tag": tag, "label": label, "total": total,
                       "last30": last30, "prev30": prev30, "growth": growth})
    for kw in KEYWORDS:
        add(search(f"{kw} in:name,description created:>={ago(NEW_DAYS)} "
                   f"stars:>={MIN_STARS}")[1])

    # Aylık yeni proje sayıları: yalnızca eksik aylar sorgulanır.
    mpath = DATA / "monthly.json"
    old = json.loads(mpath.read_text()) if mpath.exists() else {}
    months = month_list(today)
    monthly = {}
    for tag in TOPICS:
        have = old.get(tag, {})
        monthly[tag] = {}
        for ym in months:
            n = have.get(ym)
            if n is None:
                n = search(f"topic:{tag} created:{month_range(ym)} {COUNTED}", 1)[0]
            monthly[tag][ym] = n
        print("aylık:", tag, flush=True)

    base = {n: baseline(today, n) for n in (1, 7, 30)}
    for r in repos.values():
        age = max((today - dt.date.fromisoformat(r["created"])).days, 1)
        r["age"] = age
        r["perday"] = round(r["stars"] / age, 1)
        for n, (_, snap) in base.items():
            before = snap.get(str(r["id"]))
            r[f"g{n}"] = None if before is None else r["stars"] - before

    ranked = sorted(repos.values(), key=lambda r: -r["stars"])
    SNAPS.mkdir(parents=True, exist_ok=True)
    dump(SNAPS / f"{today}.json", {str(r["id"]): r["stars"] for r in ranked})
    dump(mpath, monthly)
    dump(DATA / "latest.json", {
        "updated": now.strftime("%Y-%m-%d %H:%M UTC"), "new_days": NEW_DAYS,
        "min_stars": MIN_STARS, "baselines": {str(n): b[0] for n, b in base.items()},
        "topics": topics, "months": months, "monthly": monthly, "repos": ranked})
    for p in SNAPS.glob("*.json"):
        if p.stem < str(ago(KEEP_DAYS)):
            p.unlink()
    print(len(ranked), "proje kaydedildi")


if __name__ == "__main__":
    main()
