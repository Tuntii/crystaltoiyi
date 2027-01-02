"""Tur sonuçlarından durağan sayfa yazar: `page.py SONUÇLAR SİTE`. Metinler İngilizce, sayfa herkese açık.
Sonuçtaki yazılar yabancı koddan gelir: her değer `e` ya da `n`den geçer."""
import glob, html, json, os, shutil, sys

REPO = "https://github.com/Tuntii/c2i"
SITE = "https://iyi.tuntii.com/"


def e(value):
    return html.escape(str(value), quote=True)


def n(row, key):
    value = row.get(key)
    return value if type(value) is int and value >= 0 else 0


def share(part, whole):
    return f"{100 * part / whole:.0f}%" if whole else "–"


def rows_of(value):
    return value if isinstance(value, list) else []


def dicts(value):
    return [x for x in rows_of(value) if isinstance(x, dict)]


def num(value, digits=2):
    return f"{value:,.{digits}f}" if type(value) in (int, float) else "–"


def ratio(a, b):
    return f"{b / a:.2f}×" if type(a) in (int, float) and type(b) in (int, float) and a > 0 else "–"


def dig(value, *keys):
    for key in keys:
        value = value.get(key) if isinstance(value, dict) else None
    return value


def when(tour):
    return e(tour["at"].replace("T", " ").replace("Z", " UTC"))


def totals(tour):
    return [sum(n(p, k) for p in tour["projects"]) for k in ("compiled", "modules", "passed", "tests")]


STYLE = """
:root{color-scheme:light dark;--bg:#fff;--ink:#1f2328;--soft:#59636e;--line:#d1d9e0;--mark:#c2410c;--good:#1a7f37;--bad:#b42318;--fill:#f6f8fa}
@media(prefers-color-scheme:dark){:root{--bg:#0d1117;--ink:#e6edf3;--soft:#9198a1;--line:#3d444d;--mark:#fb923c;--good:#4ac26b;--bad:#ff8f85;--fill:#151b23}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:1rem/1.55 system-ui,sans-serif}
main{max-width:62rem;margin:0 auto;padding:2.5rem 1.25rem 4rem}a{color:var(--mark)}a:focus-visible,summary:focus-visible,.wide:focus-visible{outline:2px solid var(--mark);outline-offset:2px}
h1{font-size:1.9rem;line-height:1.2;margin:1.5rem 0 .5rem;text-wrap:balance}h2{font-size:1.25rem;margin:3rem 0 .5rem}p{max-width:42rem;margin:.5rem 0}.soft{color:var(--soft)}
.big{display:flex;flex-wrap:wrap;gap:1rem 3.5rem;margin:2rem 0 0;padding:0}.big div{display:flex;flex-direction:column-reverse}.big dd{margin:0;font-size:2.6rem;line-height:1.15;font-weight:650;font-variant-numeric:tabular-nums}.big dt{color:var(--soft)}
.wide{overflow-x:auto;margin-top:1rem}table{border-collapse:collapse;width:100%;font-variant-numeric:tabular-nums}th,td{padding:.5rem .9rem .5rem 0;border-bottom:1px solid var(--line);text-align:right;white-space:nowrap}
th:first-child,td:first-child{text-align:left}thead th{color:var(--soft);font-weight:500;vertical-align:bottom}tbody th{font-weight:600}.good{color:var(--good)}.bad{color:var(--bad)}
.two{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,24rem),1fr));gap:0 1.25rem}.two h4{margin:.75rem 0 0;font-size:.95rem;font-weight:500;color:var(--soft)}h3{font-size:1.05rem;margin:2rem 0 .25rem}pre code{font:inherit}
.facts{display:grid;grid-template-columns:max-content 1fr;gap:.25rem 1.5rem;margin:1rem 0}.facts dt{color:var(--soft)}.facts dd{margin:0;overflow-wrap:anywhere}ul{padding-left:1.2rem}li{margin:.15rem 0;overflow-wrap:anywhere}
details{border-bottom:1px solid var(--line);padding:.6rem 0}summary{cursor:pointer}pre{white-space:pre-wrap;overflow-wrap:anywhere;background:var(--fill);padding:.75rem;margin:.6rem 0;font:.85rem/1.5 ui-monospace,monospace}
"""


def table(label, heads, rows):
    head = "".join(f'<th scope="col">{h}</th>' for h in heads)
    body = "".join(f'<tr><th scope="row">{r[0]}</th>' + "".join(f"<td>{c}</td>" for c in r[1:]) + "</tr>\n" for r in rows)
    return f'<div class="wide" tabindex="0" role="region" aria-label="{label}"><table><thead><tr>{head}</tr></thead><tbody>\n{body}</tbody></table></div>'


def folded(summary, inner):
    return f"<details><summary>{summary}</summary>{inner}</details>\n"


def pre(text):
    return f"<pre><code>{e(text)}</code></pre>"


def facts(pairs):
    return '<dl class="facts">' + "".join(f"<dt>{k}</dt><dd>{v}</dd>" for k, v in pairs) + "</dl>"


def frame(title, about, body, up="../", at=""):
    home = f'<a href="{up}" aria-label="All projects">' if up else ""
    logo = f'<picture><source srcset="{up}logo-dark.svg" media="(prefers-color-scheme: dark)"><img src="{up}logo-light.svg" width="245" height="48" alt="crystaltoiyi"></picture>'
    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width">
<title>{title}</title><meta name="description" content="{about}">
<link rel="canonical" href="{SITE}{at}"><meta property="og:type" content="website"><meta property="og:site_name" content="crystaltoiyi">
<meta property="og:title" content="{title}"><meta property="og:description" content="{about}"><meta property="og:url" content="{SITE}{at}"><meta name="twitter:card" content="summary">
<link rel="icon" href="data:,"><style>{STYLE}</style></head><body><main>
<header>{home}{logo}{"</a>" if up else ""}</header>
{body}
</main></body></html>
"""


def tool_link(tour):
    short = e(tour["tool"][:7])
    return f'<a href="{REPO}/commit/{e(tour["tool"])}">{short}</a>' if tour.get("public") else f"{short} (not yet merged)"


def smoke(p):
    if p.get("smoke") is True and n(p, "compiled") < n(p, "modules"):
        return "passes in part"
    return '<span class="good">passes</span>' if p.get("smoke") is True else '<span class="bad">fails</span>'


def project(p):
    name = f'<a href="{e(p["name"])}/">{e(p["name"])}</a> <span class="soft">{e(p["tag"])}</span>'
    if p.get("status") == "failed":
        return [name, '<span class="bad">did not convert</span>', "–", "–", "–", "–"]
    ran = p.get("status") == "measured"
    return [name, f'{n(p, "compiled")} / {n(p, "modules")}', share(n(p, "compiled"), n(p, "modules")), smoke(p),
            f'{n(p, "passed")} / {n(p, "tests")}' if ran else "not finished", share(n(p, "passed"), n(p, "tests")) if ran else "–"]


PROGRAM = {"calls": "method calls", "arrays": "array reads and writes", "floats": "floating point", "words": "strings and a hash", "objects": "allocation", "routes": "the radix shard, converted: route lookups", "settings": "the toml shard, converted: parsing, most of it raising and rescuing errors"}


def program_table(tour):
    rows = []
    for r in dicts(dig(tour, "speed", "programs")):
        name = str(r.get("name"))
        a, b = dig(r, "crystal", "cpu_s", "min"), dig(r, "iyi", "cpu_s", "min")
        ma, mb = dig(r, "crystal", "peak_kb"), dig(r, "iyi", "peak_kb")
        label = f'{e(name)} <span class="soft">{e(PROGRAM.get(name, ""))}</span>'
        if b is None:
            rows.append([label, '<span class="bad">no result</span>', "–", "–", "–", "–"])
        else:
            rows.append([label, num(a), num(b), ratio(a, b), num(ma / 1024, 1) if type(ma) is int else "–", num(mb / 1024, 1) if type(mb) is int else "–"])
    return table("Programs", ["Program", "Crystal, s", "iyi, s", "iyi / Crystal", "Crystal, MB", "iyi, MB"], rows) if rows else '<p class="soft">No program was measured in this run.</p>'


def kemal(tour):
    return next((p for p in tour["projects"] if p["name"] == "kemal"), {})


def kemal_table(tour):
    rows = []
    for r in dicts(dig(kemal(tour), "bench", "routes")):
        a, b = dig(r, "crystal", "us", "median"), dig(r, "iyi", "us", "median")
        rows.append([f'<code>{e(r.get("route"))}</code>', num(a, 1), num(b, 1), ratio(a, b), num(dig(r, "crystal", "rps", "median"), 0), num(dig(r, "iyi", "rps", "median"), 0)])
    return table("Kemal", ["Route", "Crystal, µs per request", "iyi, µs per request", "iyi / Crystal", "Crystal, requests/s", "iyi, requests/s"], rows) if rows else '<p class="soft">Kemal was not measured in this run.</p>'


def index(tours):
    last = tours[-1]
    compiled, modules, passed, tests = totals(last)
    past = []
    for t in reversed(tours):
        c, m, p, a = totals(t)
        past.append([f'<a href="runs/{e(t["file"])}">{when(t)}</a>', e(t["tool"][:7]), f"{c} / {m}", f"{p} / {a}", f'{n(t, "seconds") // 60} min'])
    return frame("crystaltoiyi: how much Crystal converts to iyi", "Crystal projects converted to iyi every four hours: what compiles, which of their own tests pass, and how fast the result is.", f"""<h1>How much Crystal converts to iyi</h1>
<p><a href="{REPO}">crystaltoiyi</a> converts Crystal projects to <a href="https://github.com/iyilang/iyi">iyi</a>. Every four hours this server converts the projects below from scratch, with no fixes by hand, and runs their own tests on the result.</p>
<p class="soft">Last run <time datetime="{e(last["at"])}">{when(last)}</time>, tool {tool_link(last)}, iyi {e(last["iyi"])}, Crystal {e(last["crystal"])}.</p>
<dl class="big"><div><dt>modules compile ({compiled} of {modules})</dt><dd>{share(compiled, modules)}</dd></div>
<div><dt>original tests pass ({passed} of {tests})</dt><dd>{share(passed, tests)}</dd></div>
<div><dt>projects converted so far</dt><dd>{len(last["projects"])}</dd></div></dl>
<h2>Projects</h2>
<p>Open a project for every module, every test file and every compiler message.</p>
{table("Projects", ["Project", "Modules that compile", "", "Smoke test", "Original tests that pass", ""], [project(p) for p in last["projects"]])}
<p class="soft">The smoke test links every module that compiles into one program and starts it; "in part" means some modules were left out because they do not compile. A module that is a command-line program and needs arguments is started on its own, next to its Crystal original. For Kemal it also sends real requests: routes, static files, server-sent events and WebSocket. Tests that do not compile count as not passing. Project versions are pinned, so a number changes only when the tool does.</p>
<h2>Crystal and iyi, side by side</h2>
<p>The same program, written in Crystal and converted by the tool. Processor time of the best of 11 rounds, lower is better.</p>
{program_table(last)}
<h3>Kemal and converted Kemal</h3>
<p>Processor time the server spends on one request, median of 5 rounds.</p>
{kemal_table(last)}
<p><a href="speed/">Every round, build times, sizes and both sources</a></p>
<h2>Earlier runs</h2>
{table("Earlier runs", ["Started", "Tool", "Modules", "Tests", "Took"], past)}
<p class="soft">Each run links to its full data as JSON.</p>""", up="")


def said(p):
    name = f'{e(p["name"])} {e(p["tag"])}'
    if p.get("status") == "failed":
        return f"{name}, a Crystal project that does not convert to iyi yet, with every compiler message."
    tests = f' and {n(p, "passed")} of {n(p, "tests")} of its own tests pass' if p.get("status") == "measured" else ""
    return f'{name} converted from Crystal to iyi: {n(p, "compiled")} of {n(p, "modules")} modules compile{tests}.'


def sitemap(tour):
    """Her tur bütün sayfaları yeniden yazar: `lastmod` turun saatidir."""
    pages = ["", "speed/", *(f'{e(p["name"])}/' for p in tour["projects"])]
    rows = "".join(f'<url><loc>{SITE}{x}</loc><lastmod>{e(tour["at"])}</lastmod></url>\n' for x in pages)
    return f'<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n{rows}</urlset>\n'


def llms(tour):
    """Dil modelleri için özet: llmstxt.org."""
    compiled, modules, passed, tests = totals(tour)
    rows = "".join(f'- [{e(p["name"])}]({SITE}{e(p["name"])}/): {said(p)}\n' for p in tour["projects"])
    return f"""# crystaltoiyi

> crystaltoiyi (c2i) converts Crystal projects to iyi, a language that began as a fork of Crystal. This site converts real projects from scratch every four hours, with no fixes by hand, and runs their own tests on the result.

Last run {when(tour)}, iyi {e(tour["iyi"])}, Crystal {e(tour["crystal"])}: {compiled} of {modules} modules compile, {passed} of {tests} original tests pass.

- [Source and how to run it]({REPO})
- [The iyi language](https://github.com/iyilang/iyi)
- [Speed]({SITE}speed/): the same programs in Crystal and converted to iyi

## Projects

{rows}"""


def detail(p, tours):
    last = tours[-1]
    source = f'https://github.com/{e(p["repo"])}/tree/{e(p["sha"])}'
    head = f"""<p><a href="../">All projects</a></p><h1>{e(p["name"])} {e(p["tag"])}</h1>
<p class="soft">Run {when(last)}, tool {tool_link(last)}. Original source: <a href="{source}">{e(p["repo"])} at {e(p["sha"][:7])}</a>.</p>"""
    body = []
    listed, files = dicts(p.get("listed")), dicts(p.get("files"))
    if p.get("status") == "failed":
        body.append("<h2>Did not convert</h2>" + "".join(pre(x[1]) for x in rows_of(p.get("errors")) if isinstance(x, list) and len(x) == 2))
    else:
        ran = p.get("status") == "measured"
        body.append(f"""<dl class="big"><div><dt>modules compile ({n(p, "compiled")} of {n(p, "modules")})</dt><dd>{share(n(p, "compiled"), n(p, "modules"))}</dd></div>
<div><dt>original tests pass ({n(p, "passed")} of {n(p, "tests")})</dt><dd>{share(n(p, "passed"), n(p, "tests")) if ran else "–"}</dd></div></dl>""")
        dropped = n(p, "tests") - n(p, "passed") - n(p, "failed")
        body.append(facts([("Smoke test", smoke(p)), ("Tests that ran and failed", n(p, "failed")), ("Tests that did not compile or finish", max(dropped, 0)),
                           ("Places left to do by hand", n(p, "manual")), ("Constructs with no equivalent", n(p, "blockers")), ("Files left in Crystal", n(p, "files_left"))]))
        if p.get("smoke_said"):
            body.append(folded("What the smoke test said", pre(p["smoke_said"])))
        body.append("<h2>Modules</h2>")
        for m in sorted(listed, key=lambda m: not m.get("error")):
            name = f'<code>{e(m.get("name"))}</code>'
            body.append(folded(f'{name} <span class="bad">does not compile</span>', pre(m["error"])) if m.get("error") else f'<p>{name} <span class="good">compiles</span></p>')
        body.append("<h2>Test files</h2>")
        if not files:
            body.append('<p class="soft">No test result in this run.</p>')
        for f in files:
            line = f'<code>{e(f.get("name"))}</code> {n(f, "passed")} of {n(f, "tests")} pass' + (f', <span class="bad">{n(f, "failed")} fail</span>' if n(f, "failed") else "")
            lost = [x for x in rows_of(f.get("dropped")) if isinstance(x, list) and len(x) == 2]
            inner = ("<p>Removed because the compiler refused them:</p><ul>" + "".join(f"<li><code>{e(a)}</code><br>{e(b)}</li>" for a, b in lost) + "</ul>" if lost else "") + (pre(f["said"]) if f.get("said") else "")
            body.append(folded(line, inner) if inner else f"<p>{line}</p>")
        hand = [x for x in rows_of(p.get("by_hand")) if isinstance(x, list) and len(x) == 5]
        if hand:
            body.append("<h2>Left to do by hand</h2><ul>" + "".join(f"<li><code>{e(a)}:{e(b)}</code> {e(c)}<br><code>{e(code)}</code></li>" for a, b, c, _, code in hand) + "</ul>")
    steps = p.get("steps") if isinstance(p.get("steps"), dict) else {}
    if steps:
        body.append("<h2>Time taken</h2>" + facts([(e(k), f"{num(v, 1)} s") for k, v in steps.items()]))
    past = []
    for t in reversed(tours):
        old = next((q for q in t["projects"] if q["name"] == p["name"]), None)
        if old:
            past.append([when(t), e(t["tool"][:7]), f'{n(old, "compiled")} / {n(old, "modules")}', f'{n(old, "passed")} / {n(old, "tests")}'])
    body.append("<h2>Earlier runs</h2>" + table("Earlier runs", ["Started", "Tool", "Modules", "Tests"], past))
    if p["name"] == "kemal":
        body.insert(1, '<p><a href="../speed/">How fast it is next to the original</a></p>')
    return frame(f'{e(p["name"])}: Crystal to iyi', said(p), head + "\n".join(body), at=f'{e(p["name"])}/')


def rounds(label, unit, found, digits):
    rows = []
    for kind, title in (("crystal", "Crystal"), ("iyi", "iyi")):
        s = found.get(kind) if isinstance(found.get(kind), dict) else {}
        rows.append([title, num(s.get("median"), digits), num(s.get("min"), digits), num(s.get("max"), digits), " ".join(num(v, digits) for v in rows_of(s.get("all")))])
    return table(label, [unit, "Median", "Lowest", "Highest", "Every round"], rows)


def builds(a, b):
    rows = []
    for title, x in (("Crystal", a), ("iyi", b)):
        x = x if isinstance(x, dict) else {}
        size, peak = x.get("bytes"), x.get("peak_kb")
        rows.append([title, num(x.get("build_s"), 1), num(size / 1e6, 2) if type(size) is int else "–", num(peak / 1024, 1) if type(peak) is int else "–"])
    return table("Build", ["", "Build, s", "Program size, MB", "Peak memory, MB"], rows)


def speed(tours):
    last = tours[-1]
    body = [f"""<p><a href="../">All projects</a></p><h1>Crystal and iyi, side by side</h1>
<p class="soft">Run {when(last)}, tool {tool_link(last)}, iyi {e(last["iyi"])}, Crystal {e(last["crystal"])}, {e(last.get("machine") or "")}, at most 4 cores.</p>
<p>Both sides are built with <code>--release</code> and take turns. The number to compare is processor time, counted by the kernel, start-up included. This server does other work too, and that can only add time: the programs are compared by their lowest round of 11, Kemal by the median of 5. Differences of a few percent mean nothing, and requests per second move with the load.</p>
<h2>Programs</h2>{program_table(last)}"""]
    for r in dicts(dig(last, "speed", "programs")):
        name = str(r.get("name"))
        body.append(f"<h3>{e(name)}: {e(PROGRAM.get(name, ''))}</h3>")
        if r.get("said"):
            body.append(pre(r["said"]))
        if dig(r, "iyi", "cpu_s"):
            body.append(f'<p class="soft">Both print <code>{e(str(r.get("output"))[:80])}</code>.</p>')
            body.append(rounds(f"{e(name)} rounds", "Processor time, s", {k: r[k].get("cpu_s") for k in ("crystal", "iyi")}, 2))
            body.append(builds(r["crystal"], r["iyi"]))
        body.append(folded("Both sources", f'<div class="two"><div><h4>Crystal, written by hand</h4>{pre(r.get("crystal_source") or "")}</div><div><h4>iyi, as the tool wrote it</h4>{pre(r.get("iyi_source") or "")}</div></div>'))
    k = kemal(last)
    body.append(f"<h2>Kemal and converted Kemal</h2>{kemal_table(last)}")
    if k.get("bench_said"):
        body.append(pre(k["bench_said"]))
    if dig(k, "bench", "apps"):
        body.append(builds(dig(k, "bench", "apps", "crystal"), dig(k, "bench", "apps", "iyi")))
        body.append('<p class="soft">Load comes from <code>wrk -t2 -c64 -d2s</code> on the same machine. Peak memory is after all three routes.</p>')
    for r in dicts(dig(k, "bench", "routes")):
        body.append(f'<h3><code>{e(r.get("route"))}</code></h3>')
        for key, unit, digits in (("us", "Processor time, µs per request", 1), ("rps", "Requests per second", 0)):
            body.append(rounds(unit, unit, {x: dig(r, x, key) for x in ("crystal", "iyi")}, digits))
    past = []
    for t in reversed(tours):
        cells = {str(r.get("name")): ratio(dig(r, "crystal", "cpu_s", "min"), dig(r, "iyi", "cpu_s", "min")) for r in dicts(dig(t, "speed", "programs"))}
        first = next(iter(dicts(dig(kemal(t), "bench", "routes"))), {})
        past.append([when(t), *(cells.get(x, "–") for x in PROGRAM), ratio(dig(first, "crystal", "us", "median"), dig(first, "iyi", "us", "median"))])
    body.append("<h2>Earlier runs</h2><p>iyi / Crystal: above 1× iyi spends more, below 1× it spends less.</p>" + table("Earlier runs", ["Started", *PROGRAM, "Kemal <code>/</code>"], past))
    return frame("Crystal and iyi, side by side", "The same programs in Crystal and converted to iyi: processor time, memory, build time and size, every round shown.", "\n".join(body), at="speed/")


def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path + ".yeni", "w", encoding="utf8", newline="\n") as f:
        f.write(text)
    os.replace(path + ".yeni", path)


def publish(results, site):
    """`site/runs` sonuç klasörüne bağdır: her turun ham verisi oradan okunur."""
    tours = []
    for path in sorted(glob.glob(results + "/*.json"))[-42:]:
        tours.append({**json.load(open(path, encoding="utf8")), "file": os.path.basename(path)})
    assets = os.path.dirname(os.path.dirname(os.path.abspath(__file__))) + "/assets"
    for name in ("logo-light.svg", "logo-dark.svg"):
        shutil.copy(f"{assets}/{name}", site)
    for p in tours[-1]["projects"]:
        write(f'{site}/{p["name"]}/index.html', detail(p, tours))
    write(f"{site}/speed/index.html", speed(tours))
    write(f"{site}/index.html", index(tours))
    write(f"{site}/sitemap.xml", sitemap(tours[-1]))
    write(f"{site}/llms.txt", llms(tours[-1]))
    write(f"{site}/robots.txt", f"User-agent: *\nAllow: /\n\nSitemap: {SITE}sitemap.xml\n")


if __name__ == "__main__":
    publish(*sys.argv[1:3])
