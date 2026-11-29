#!/usr/bin/env python3
"""Zostaví index.html zo src/template.html a src/i18n/*.json.

Použitie:  python3 build.py
Text zmeníš v src/i18n/<jazyk>.json (rovnaký kľúč vo všetkých 11 jazykoch),
vzhľad a štruktúru v src/template.html. index.html nikdy neupravuj ručne.
"""
import hashlib, html, json, re, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
ORDER = ["en", "sk", "cs", "pl", "de", "fr", "nl", "es", "it", "pt", "ro"]
NAMES = {"en": "English", "sk": "Slovenčina", "cs": "Čeština", "pl": "Polski", "de": "Deutsch", "fr": "Français", "nl": "Nederlands", "es": "Español", "it": "Italiano", "pt": "Português", "ro": "Română"}
DEFAULT = "en"
import datetime
LASTMOD = datetime.date.fromtimestamp(max(p.stat().st_mtime for p in (ROOT / "src").rglob("*") if p.is_file())).isoformat()  # posledná zmena obsahu v src/
# Slová, ktoré sa na verejnom webe nesmú objaviť (uložené ako SHA-256, aby ich repozitár nezverejnil).
# Slová, ktoré sa na verejnom webe nesmú objaviť: SHA-256 hashe v lokálnom súbore .banned (nie je v repozitári,
# lebo verejné hashe sa dajú uhádnuť). Cesta sa dá zmeniť premennou XO_BANNED_FILE.
def load_banned():
    import os
    f = Path(os.environ.get("XO_BANNED_FILE", ROOT / ".banned"))
    if not f.exists():
        print("build: POZOR – chýba súbor .banned, kontrola diskrétnosti je vypnutá"); return set()
    return {l.strip() for l in f.read_text("utf-8").splitlines() if re.fullmatch(r"[0-9a-f]{64}", l.strip())}
BANNED = set()

def fail(msg):
    print("build: CHYBA –", msg); sys.exit(1)

def load():
    tr = {}
    for code in ORDER:
        f = ROOT / "src" / "i18n" / f"{code}.json"
        if not f.exists(): fail(f"chýba súbor {f.relative_to(ROOT)}")
        tr[code] = json.loads(f.read_text("utf-8"))
    keys = set(tr[DEFAULT])
    for code, d in tr.items():
        miss, extra = keys - set(d), set(d) - keys
        if miss: fail(f"{code}.json nemá kľúče: {', '.join(sorted(miss))}")
        if extra: fail(f"{code}.json má navyše kľúče: {', '.join(sorted(extra))}")
    return tr

def check_banned(text, where):
    for w in re.findall(r"[a-z0-9][a-z0-9\-]{2,}", text.lower()):
        if hashlib.sha256(w.encode()).hexdigest() in BANNED:
            fail(f"{where}: obsahuje slovo, ktoré nesmie byť verejne (pozri CLAUDE.md, časť Diskrétnosť)")

def esc(t): return html.escape(t, quote=False)

SITE = "https://xoservices.eu/"

def url_of(c): return SITE + c + "/"

def title_of(t):
    h = re.sub(r"-\n(?=(und|en)\s)", "- ", t["heroHead"]); h = h.replace("-\n", "").replace("\n", " ")
    return "XO-SERVICES | " + h[:1].upper() + h[1:]

def prerender(s, t, code=DEFAULT, root=False):
    def fill(m):
        open_tag, tag, key, inner, close = m.group(1), m.group(2), m.group(3), m.group(4), m.group(5)
        v = t.get(key)
        return open_tag + (esc(v) if isinstance(v, str) else inner) + close
    s = re.sub(r'(<(\w+)\b[^>]*\bdata-t="(\w+)"[^>]*>)(.*?)(</\2>)', fill, s, flags=re.S)
    lines = t["heroHead"].split("\n")
    h1 = ""
    for i, l in enumerate(lines):
        join = i < len(lines) - 1 and l.endswith("-") and not re.match(r"(und|en)\s", lines[i + 1])
        h1 += f'<span class="join">{esc(l[:-1])}</span>' if join else f"<span>{esc(l)}</span>" + (" " if i < len(lines) - 1 else "")
    s = s.replace('<h1 id="h-hero"></h1>', '<h1 id="h-hero">' + h1 + "</h1>")
    rows = "".join(
        f'<article class="row"><div><h3>{esc(t[f"offering{i}Title"])}</h3><p class="txt">{esc(t[f"offering{i}Text"])}</p></div>'
        f'<ul class="items">' + "".join(f"<li>{esc(t[f'offering{i}Item{j}'])}</li>" for j in (1, 2, 3, 4) if f'offering{i}Item{j}' in t) + "</ul></article>"
        for i in (1, 2, 3))
    s = s.replace('<div class="rows" id="offerings"></div>', f'<div class="rows" id="offerings">{rows}</div>')
    s = s.replace('alt=""></picture>', f'alt="{esc(t["photoAlt"])}"></picture>')
    s = s.replace('<ul class="values perks" id="perks"></ul>', '<ul class="values perks" id="perks">' + "".join(f"<li>{esc(t[f'perk{i}'])}</li>" for i in (1, 2, 3)) + "</ul>")
    s = s.replace('<ul class="values" id="values"></ul>', '<ul class="values" id="values">' + "".join(f"<li>{esc(t[f'value{i}'])}</li>" for i in (1, 2, 3, 4)) + "</ul>")
    s = s.replace('<ul class="roles" id="roles"></ul>', '<ul class="roles" id="roles">' + "".join(f'<li><a href="#apply" data-role="{html.escape(r)}">{esc(r)}</a></li>' for r in t["roles"]) + "</ul>")
    # selects are prerendered so the page is usable without JavaScript
    s = s.replace('<select id="lang"></select>', '<select id="lang">' + "".join(
        f'<option value="{c}" lang="{c}"{" selected" if c == code else ""}>{NAMES[c]}</option>' for c in ORDER) + "</select>")
    s = s.replace('<select id="f-prof" name="profession" required aria-describedby="e-prof"></select>',
        '<select id="f-prof" name="profession" required aria-describedby="e-prof">' + f'<option value="" disabled selected>{esc(t["chooseRole"])}</option>'
        + "".join(f'<option value="{html.escape(r)}">{esc(r)}</option>' for r in t["roles"]) + "</select>")
    s = s.replace('href="privacy.html" class="priv"', f'href="privacy.html#{"sk" if code in ("sk", "cs") else "en"}" class="priv"')
    import urllib.parse as up
    enq = "mailto:info@xoservices.eu?subject=" + up.quote(t["enqSubject"] + " – XO-SERVICES") + "&amp;body=" + up.quote("\n".join(t[k] + ": " for k in ("enqCountry", "enqScope", "enqPeople", "enqStart")) + "\n")
    s = s.replace('class="enq" href="mailto:info@xoservices.eu"', f'class="enq" href="{enq}"').replace('class="btn btn-solid enq" href="mailto:info@xoservices.eu"', f'class="btn btn-solid enq" href="{enq}"')
    for key in ("bandLabel", "copyPhone", "copyEmail", "navLabel"):
        s = s.replace(f'data-ta="{key}"', f'data-ta="{key}" aria-label="{html.escape(t[key])}"')
    alts = "".join(f'<link rel="alternate" hreflang="{c}" href="{url_of(c)}">\n' for c in ORDER) + f'<link rel="alternate" hreflang="x-default" href="{SITE}">'
    langs = "".join(f'<a href="/{c}/" hreflang="{c}" lang="{c}"{' aria-current="page"' if c == code else ""}>{NAMES[c]}</a>' for c in ORDER)
    s = s.replace("<!--NOJSLANGS-->", f'<nav class="nojs-langs" aria-label="{html.escape(t["language"])}">{langs}</nav>')
    # the root page (x-default) sends a visitor to their language page before anything renders
    redirect = ("<script>(function(){var L=" + json.dumps(ORDER) + ',s=null;try{s=localStorage.getItem("xo-lang")}catch(e){}'
        'var b=(navigator.languages||[navigator.language||"en"]).map(function(l){return l.slice(0,2).toLowerCase()}).filter(function(l){return L.indexOf(l)>=0})[0];'
        'var c=(s&&L.indexOf(s)>=0)?s:(b||"en");if(c!=="en"&&/^https?:$/.test(location.protocol))location.replace(location.pathname.replace(/index\\.html$/,"")+c+"/"+location.search+location.hash)})()</script>')
    s = s.replace("<!--ROOTREDIRECT-->", redirect if root else "")
    loc = {"en": "en_GB", "sk": "sk_SK", "cs": "cs_CZ", "pl": "pl_PL", "de": "de_DE", "fr": "fr_FR", "nl": "nl_NL", "es": "es_ES", "it": "it_IT", "pt": "pt_PT", "ro": "ro_RO"}
    s = s.replace("{{oglocale}}", loc[code])
    s = s.replace("<!--HREFLANG-->", alts).replace("{{title}}", html.escape(title_of(t))).replace("{{url}}", SITE if root else url_of(code))
    return s.replace("{{metaDesc}}", html.escape(t["metaDesc"]))

def relocate(page):
    """Root-absolute asset paths: they stay valid on every language page and after the language switch rewrites the URL."""
    page = re.sub(r'\b(src|href)="(?!https?:|#|mailto:|tel:|/|data:)([^"]+)"', r'\1="/\2"', page)
    page = re.sub(r'srcset="([^"]+)"', lambda m: 'srcset="' + ", ".join("/" + p.strip().lstrip("/") for p in m.group(1).split(",")) + '"', page)
    return page.replace("url(fonts/", "url(/fonts/").replace('href="/./"', 'href="/"')

def main():
    import argparse
    ap = argparse.ArgumentParser(description="Zostaví web zo šablóny a prekladov.")
    ap.add_argument("--template", default="src/template.html", help="šablóna (predvolene src/template.html)")
    ap.add_argument("--out", default="index.html", help="výstupný súbor (predvolene index.html)")
    args = ap.parse_args()
    global BANNED
    BANNED = load_banned()
    tr = load()
    tpl = (ROOT / args.template).read_text("utf-8")
    for code, d in tr.items(): check_banned(json.dumps(d, ensure_ascii=False), f"{code}.json")
    check_banned(tpl, "template.html")
    for extra in ("privacy.html", "404.html", "README.md"):
        if (ROOT / extra).exists(): check_banned((ROOT / extra).read_text("utf-8"), extra)
    pub = ROOT / "i18n"; pub.mkdir(exist_ok=True)  # public copies, loaded on a language switch
    for code in ORDER: (pub / f"{code}.json").write_text(json.dumps(tr[code], ensure_ascii=False, separators=(",", ":")), "utf-8")
    # "/" is the x-default page (English + redirect by language); every language incl. English also has /xx/
    for code, root in [(DEFAULT, True)] + [(c, False) for c in ORDER]:
        data = json.dumps({code: tr[code]}, ensure_ascii=False, separators=(",", ":"))
        out = prerender(tpl, tr[code], code, root).replace("/*__I18N__*/null", data).replace("/*__NAMES__*/{}", json.dumps(NAMES, ensure_ascii=False)).replace("/*__ORDER__*/[]", json.dumps(ORDER))
        if "{{" in out or "__I18N__" in out or "__NAMES__" in out or "__ORDER__" in out or "<!--HREFLANG-->" in out: fail("v šablóne ostal nevyplnený zástupný text")
        page = (f'<!doctype html>\n<html lang="{code}"' + ("" if root else f' data-page="{code}"') + '>\n<head>\n<meta charset="utf-8">\n'
                '<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">\n<meta name="color-scheme" content="only light">\n')
        i = out.index("</style>") + len("</style>")
        page += out[:i] + "\n</head>\n<body>\n" + out[i:] + "\n</body>\n</html>\n"
        page = relocate(page)
        if root:
            dest = ROOT / args.out
        else:
            dest = ROOT / code / "index.html"; dest.parent.mkdir(exist_ok=True)
        dest.write_text(page, "utf-8")
    sm = ['<?xml version="1.0" encoding="UTF-8"?>', '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:xhtml="http://www.w3.org/1999/xhtml">']
    for loc in [SITE] + [url_of(c) for c in ORDER]:
        sm.append(f"  <url><loc>{loc}</loc>" + "".join(f'<xhtml:link rel="alternate" hreflang="{c}" href="{url_of(c)}"/>' for c in ORDER)
                  + f'<xhtml:link rel="alternate" hreflang="x-default" href="{SITE}"/><lastmod>{LASTMOD}</lastmod></url>')
    sm.append("</urlset>")
    (ROOT / "sitemap.xml").write_text("\n".join(sm) + "\n", "utf-8")
    print(f"build: {args.out} + {len(ORDER)} jazykových stránok hotové ({len(page)//1024} kB, {len(tr[DEFAULT])} kľúčov)")

if __name__ == "__main__":
    main()
