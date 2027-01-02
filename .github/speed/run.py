"""Programları dönüşümlü ölçer. `same`, `before`un aynısıdır: ikisinin farkı ölçümün gürültüsüdür."""
import glob, json, os, re, statistics as st, subprocess, time, urllib.request
SIDES = ["before", "same", "after", "second", "crystal"]
def turn(n): return SIDES[n % 5:] + SIDES[:n % 5]
def cpu(pid): return sum(map(int, open(f"/proc/{pid}/stat").read().rsplit(")", 1)[1].split()[11:13]))
def tell(what, took):
    base = {f: f(took["before"]) for f in (min, st.median)}
    for s in SIDES:
        v = took[s]
        print("HIZ", json.dumps({"what": what, "side": s, "min": round(min(v), 3), "median": round(st.median(v), 3),
              "min_pct": round(100 * (min(v) / base[min] - 1), 1), "median_pct": round(100 * (st.median(v) / base[st.median] - 1), 1)}), flush=True)
for path in sorted(glob.glob("/keep/*-before")):
    name = os.path.basename(path)[:-7]
    if name in ("kemal", "src"): continue
    took, said = {s: [] for s in SIDES}, {}
    for n in range(12):
        for s in turn(n):
            with open("/tmp/out", "w+b") as out:
                p = subprocess.Popen([f"/keep/{name}-{s}"], stdout=out, stderr=subprocess.STDOUT)
                _, status, used = os.wait4(p.pid, 0); p.returncode = status
                out.seek(0); said.setdefault(s, set()).add((status, out.read()))
            took[s].append(used.ru_utime + used.ru_stime)
    print("CIKTI", name, "same" if len(set().union(*said.values())) == 1 else {k: [str(x)[:200] for x in v] for k, v in said.items()}, flush=True)
    tell(name, took)
took = {}
for n in range(12 if os.path.exists("/keep/kemal-before") else 0):
    for s in turn(n):
        server = subprocess.Popen([f"/keep/kemal-{s}"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        port = 4001 if s == "crystal" else 4002
        time.sleep(0.7)
        try:
            for route, want in (("/", "Merhaba"), ("/users/7", "user 7"), ("/json", '{"name":"iyi","ok":true,"sayi":42}')):
                url = f"http://127.0.0.1:{port}{route}"
                assert urllib.request.urlopen(url, timeout=3).read().decode() == want
                b = cpu(server.pid)
                text = subprocess.run(["wrk", "-t2", "-c64", "-d2s", url], capture_output=True, text=True).stdout
                spent = cpu(server.pid) - b
                assert "Non-2xx" not in text and "Socket errors" not in text, text
                took.setdefault(route, {}).setdefault(s, []).append(spent * 10000 / int(re.search(r"(\d+) requests in", text)[1]))
        finally:
            server.kill(); server.wait()
for route, t in took.items(): tell("kemal " + route, t)
# koşu 4
