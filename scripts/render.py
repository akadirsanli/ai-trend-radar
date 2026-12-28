#!/usr/bin/env python3
"""docs/data/latest.json dosyasından README tablolarını ve SVG grafikleri üretir."""
import html
import json
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parent.parent
CHARTS = ROOT / "docs" / "charts"
THEMES = {
    "light": dict(bg="#ffffff", ink="#191919", sub="#666666", grid="#e7e7e7", base="#c2c2c2", s="#257de0"),
    "dark": dict(bg="#191919", ink="#efefef", sub="#9c9c9c", grid="#303030", base="#474747", s="#338ced"),
}
FONT = "system-ui,-apple-system,'Segoe UI',sans-serif"
AY = "Oca Şub Mar Nis May Haz Tem Ağu Eyl Eki Kas Ara".split()


def num(n):
    return "–" if n is None else f"{n:,}".replace(",", ".")


def dec(n):
    return f"{n:,.1f}".replace(",", "_").replace(".", ",").replace("_", ".")


def pct(n):
    return "–" if n is None else ("+" if n > 0 else "−" if n < 0 else "") + "%" + dec(abs(n))


def month(ym):
    return f"{AY[int(ym[5:]) - 1]} {ym[2:4]}"


def cell(s):
    """Depo açıklamaları dış veridir: HTML, tablo ve bağlantı işaretleri etkisizleştirilir."""
    s = re.sub(r"\s+", " ", s or "").strip()
    s = s[:97] + "…" if len(s) > 98 else s
    s = html.escape(s, quote=False)
    s = re.sub(r"([\\`*_\[\]|~!])", r"\\\1", s)
    return s.replace("@", "@&#8203;").replace("://", ":&#8203;//")


def svg(name, w, h, title, body):
    for mode, c in THEMES.items():
        (CHARTS / f"{name}-{mode}.svg").write_text(
            f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" '
            f'font-family="{FONT}" role="img"><title>{html.escape(title)}</title>'
            f'<rect width="{w}" height="{h}" rx="8" fill="{c["bg"]}"/>{body(c)}</svg>\n', encoding="utf-8")


def bars(name, title, sub, rows):
    w, left, top, row = 860, 300, 76, 30
    peak = max([v for _, v, _ in rows] or [1]) or 1

    def body(c):
        out = [f'<text x="20" y="32" font-size="17" font-weight="600" fill="{c["ink"]}">{title}</text>'
               f'<text x="20" y="53" font-size="13" fill="{c["sub"]}">{sub}</text>']
        for i, (label, v, shown) in enumerate(rows):
            y, bw = top + i * row, max(v / peak * (w - left - 90), 5)
            label = label if len(label) < 39 else label[:37] + "…"
            out.append(
                f'<text x="{left - 10}" y="{y + 14}" font-size="13" text-anchor="end" fill="{c["ink"]}">{html.escape(label)}</text>'
                f'<path d="M{left} {y}h{bw - 4:.1f}a4 4 0 0 1 4 4v12a4 4 0 0 1-4 4h-{bw - 4:.1f}z" fill="{c["s"]}"/>'
                f'<text x="{left + bw + 8:.1f}" y="{y + 14}" font-size="13" fill="{c["ink"]}">{shown}</text>')
        out.append(f'<path d="M{left} {top - 6}V{top + len(rows) * row - 4}" stroke="{c["base"]}"/>')
        return "".join(out)
    svg(name, w, top + len(rows) * row + 12, title, body)


def multiples(d):
    cols, cw, ch, top = 3, 280, 132, 74
    months, topics = d["months"], d["topics"]
    title = "Konulara göre aylık yeni proje sayısı"

    def body(c):
        out = [f'<text x="20" y="32" font-size="17" font-weight="600" fill="{c["ink"]}">{title}</text>'
               f'<text x="20" y="53" font-size="13" fill="{c["sub"]}">En az 1 yıldızlı projeler, tamamlanmış son 12 ay. Her konu kendi ölçeğinde, sıfırdan başlar.</text>']
        for i, t in enumerate(topics):
            x, y = 20 + i % cols * cw, top + i // cols * ch
            vals = [d["monthly"][t["tag"]][m] for m in months]
            known = [v for v in vals if v is not None]
            peak = max(known or [1]) or 1
            pts = [(x + 4 + k * (cw - 48) / (len(vals) - 1), y + 88 - v / peak * 52)
                   for k, v in enumerate(vals) if v is not None]
            out.append(f'<text x="{x}" y="{y + 18}" font-size="13" font-weight="600" fill="{c["ink"]}">{html.escape(t["label"])}</text>'
                       f'<path d="M{x} {y + 88}h{cw - 40}" stroke="{c["base"]}"/>')
            if pts:
                out.append(f'<polyline points="{" ".join(f"{a:.1f},{b:.1f}" for a, b in pts)}" fill="none" stroke="{c["s"]}" stroke-width="2" stroke-linejoin="round" stroke-linecap="round"/>'
                           f'<circle cx="{pts[-1][0]:.1f}" cy="{pts[-1][1]:.1f}" r="4" fill="{c["s"]}" stroke="{c["bg"]}" stroke-width="2"/>')
            out.append(f'<text x="{x}" y="{y + 105}" font-size="11" fill="{c["sub"]}">{month(months[0])}: {num(vals[0])}</text>'
                       f'<text x="{x + cw - 40}" y="{y + 105}" font-size="11" text-anchor="end" fill="{c["sub"]}">{month(months[-1])}: {num(vals[-1])}</text>')
        return "".join(out)
    svg("topics", 860, top + -(-len(topics) // cols) * ch, title, body)


def pic(name, alt):
    return (f'<picture><source media="(prefers-color-scheme: dark)" srcset="docs/charts/{name}-dark.svg">'
            f'<img src="docs/charts/{name}-light.svg" alt="{alt}"></picture>')


def link(r):
    return f'[{r["name"]}](https://github.com/{r["name"]})'


def main():
    d = json.loads((ROOT / "docs/data/latest.json").read_text(encoding="utf-8"))
    CHARTS.mkdir(parents=True, exist_ok=True)
    repos, topics = d["repos"], d["topics"]
    new = sorted((r for r in repos if r["age"] <= d["new_days"]), key=lambda r: -r["perday"])
    langs = {}
    for r in repos:
        if r["lang"]:
            langs[r["lang"]] = langs.get(r["lang"], 0) + 1
    langs = sorted(langs.items(), key=lambda x: -x[1])[:10]

    bars("rising", "En hızlı yükselen yeni projeler",
         f"Son {d['new_days']} günde açılanlar: açılıştan bugüne günlük ortalama yıldız",
         [(r["name"], r["perday"], num(round(r["perday"]))) for r in new[:15]])
    bars("languages", "Programlama dilleri", "İzlenen proje sayısı, ilk 10 dil",
         [(k, v, num(v)) for k, v in langs])
    multiples(d)

    o = [f"_Son güncelleme: {d['updated']}_", "",
         "| İzlenen proje | Toplam yıldız | Son 90 günde açılan | İzlenen konu |", "|---:|---:|---:|---:|",
         f"| {num(len(repos))} | {num(sum(r['stars'] for r in repos))} | {num(len(new))} | {len(topics)} |", "",
         "## 🚀 Yeni yıldızlar", "", pic("rising", "En hızlı yükselen yeni projeler"), "",
         "| # | Proje | Açıklama | ⭐ | Günlük ort. | Yaş (gün) |", "|---:|---|---|---:|---:|---:|"]
    o += [f"| {i} | {link(r)} | {cell(r['desc'])} | {num(r['stars'])} | {dec(r['perday'])} | {r['age']} |"
          for i, r in enumerate(new[:20], 1)]
    for n, head in ((1, "Son 1 günde"), (7, "Son 7 günde"), (30, "Son 30 günde")):
        since = d["baselines"][str(n)]
        if not since:
            continue
        top = sorted((r for r in repos if r[f"g{n}"]), key=lambda r: -r[f"g{n}"])[:15]
        o += ["", f"## 📈 {head} en çok yıldız kazananlar", "", f"_{since} kaydına göre fark_", "",
              "| # | Proje | Kazanç | ⭐ |", "|---:|---|---:|---:|"]
        o += [f"| {i} | {link(r)} | +{num(r[f'g{n}'])} | {num(r['stars'])} |" for i, r in enumerate(top, 1)]
    if not d["baselines"]["7"]:
        o += ["", "> Günlük, haftalık ve aylık yıldız kazancı tabloları, yeterli günlük kayıt biriktikçe burada görünür."]
    o += ["", "## 🧭 Konu trendleri", "", pic("topics", "Konulara göre aylık yeni proje sayısı"), "",
          "_30 günlük sayılara yalnızca en az 1 yıldız almış projeler girer. Yeni projelerin yıldız toplamaya daha az vakti olduğundan değişim olduğundan düşük görünür; konuları birbiriyle kıyaslamak için kullanın._", "",
          "| Konu | Etiket | Son 30 gün | Önceki 30 gün | Değişim | Toplam proje |", "|---|---|---:|---:|---:|---:|"]
    o += [f"| {t['label']} | `{t['tag']}` | {num(t['last30'])} | {num(t['prev30'])} | {pct(t['growth'])} | {num(t['total'])} |"
          for t in sorted(topics, key=lambda t: -(t["growth"] if t["growth"] is not None else -1e9))]
    o += ["", "## 💻 Diller", "", pic("languages", "Programlama dilleri")]

    path = ROOT / "README.md"
    a, b = "<!-- STATS:START -->", "<!-- STATS:END -->"
    head, rest = path.read_text(encoding="utf-8").split(a)
    path.write_text(head + a + "\n" + "\n".join(o) + "\n" + b + rest.split(b)[1], encoding="utf-8")


if __name__ == "__main__":
    main()
