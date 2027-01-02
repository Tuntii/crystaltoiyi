"""Kabın içinde tek projeyi ölçer: `project.py AD [KURAL]`. Her adımdan sonra o ana kadarki
sonucu bir satır JSON yazar; süre dolarsa son satır geçerlidir. Ağ yoktur."""
import glob, json, os, re, shutil, statistics, subprocess, sys, time, urllib.request
from concurrent.futures import ThreadPoolExecutor

sys.path.insert(0, "/arac/test/kemal")
import measure

NAME, RULES = sys.argv[1], sys.argv[2:3]
SRC, OUT, TESTS, TOOL = f"/w/{NAME}", "/w/cikti", "/w/testler", "/w/crystaltoiyi"
TREE = "/w/c2i-tree"
START = time.time()
said = {"name": NAME, "status": "failed", "errors": [], "steps": {}}


def step(name, since):
    said["steps"][name] = round(time.time() - since, 1)


def tell(**more):
    said.update(more, seconds=round(time.time() - START))
    print(json.dumps(said, ensure_ascii=False), flush=True)


def run(*args, cwd="/w", timeout=600, **env):
    try:
        r = subprocess.run(args, cwd=cwd, timeout=timeout, env={**os.environ, **env}, capture_output=True)
        return r.returncode, (r.stdout + r.stderr).decode("utf8", "replace")
    except subprocess.TimeoutExpired:
        return 124, f"{timeout} s timeout"


def convert():
    rules = ["--rules", f"/arac/{RULES[0]}"] if RULES else []
    std = run("crystal", "env", "CRYSTAL_PATH")[1].strip()
    for more in ([], ["--no-annotate"]):
        shutil.rmtree(OUT, ignore_errors=True)
        code, text = run(TOOL, "convert", SRC, "--out", OUT, "--tree", TREE, *rules, *more, CRYSTAL_PATH=std)
        if code == 0:
            break
    else:
        return tell(errors=[["convert", text.strip()[-400:]]]) or False
    ok, modules = map(int, re.search(r"derlenen: (\d+) / (\d+)", text).groups())
    manual, blockers, files = map(int, re.search(r"elle: (\d+), engel: (\d+), iyi olmayan dosya: (\d+)", text).groups())
    left = open(f"{OUT}/KALAN.md", encoding="utf8").read()
    texts = {m[1]: m[2].strip() for m in re.finditer(r"^### (\S+)\n\n```text\n(.*?)\n```$", left, flags=re.M | re.S)}
    first = {k: re.search(r"Error: (.*)", t) for k, t in texts.items()}
    errors = [[k, (m[1] if m else texts[k][:300])[:300]] for k, m in first.items()]
    listed = [{"name": m, "error": texts.get(m, "")[:2500]} for m in sorted({*written(), *texts})]
    by_hand = [[r["file"], r["line"], r["id"], r["kind"], r["code"][:200]] for r in json.load(open(f"{OUT}/kalan.json", encoding="utf8")) if r["kind"] != "auto"]
    code, text = (0, "") if NAME == "programs" else run(TOOL, "spec", f"{SRC}/spec", "--out", TESTS, "--in", OUT, *rules, timeout=1800)
    if code:
        errors.append(["spec", text.strip()[-300:]])
    tell(status="converted", annotated=not more, modules=modules, compiled=ok, manual=manual, blockers=blockers, files_left=files, errors=errors, listed=listed, by_hand=by_hand[:400])
    return True


def written():
    """Projenin ve paketlerinin modülleri. `glob` olmaz: `lib/`deki bağlar kendine döner."""
    for folder, inner, files in os.walk(OUT):
        inner[:] = [i for i in inner if i not in ("lib", "compat", ".paket", "spec", "olcum")]
        for f in files:
            if f.endswith(".iyi") and not f.endswith(("_test.iyi", "_run.iyi")):
                yield os.path.relpath(f"{folder}/{f}", OUT)


def opened(names):
    """(derlendi mi, çıkış kodu, yazdığı)"""
    measure.write(OUT + "/tur_duman.iyi", "module tur_duman\n\n" + "".join(f"import {n[:-4]}\n" for n in names) + '\nputs "ayakta"\n')
    code, text = run("iyi", "build", "-o", "/w/duman", "tur_duman.iyi", cwd=OUT, timeout=120)
    os.remove(OUT + "/tur_duman.iyi")
    return (False, code, text) if code else (True, *run("/w/duman", timeout=10))


def program(name):
    """Komut satırı programı olan modül: argümansız Crystal aslı da açılmıyorsa, ikisi aynı argümanlarla
    karşılaştırılır. None: program değil ya da aslı açılıyor; yoksa ikisi aynı şeyi mi yaptı."""
    # Program kendi shard'ını adıyla çağırabilir.
    path_of = f"lib:{SRC}/src:" + run("crystal", "env", "CRYSTAL_PATH")[1].strip()
    for path in glob.glob(f"{SRC}/src/**/{os.path.basename(name)[:-4]}.cr", recursive=True):
        asked = [int(i) for i in re.findall(r"\bARGV\[(\d+)\]", open(path, encoding="utf8").read())]
        if not asked or run("crystal", "build", "-o", "/w/asil", path, cwd=SRC, timeout=200, CRYSTAL_PATH=path_of)[0] or run("/w/asil", timeout=10)[0] == 0:
            continue
        measure.write("/w/bos", "")
        given = ["/w/bos"] * (max(asked) + 1)
        want = run("/w/asil", *given, timeout=10)
        built, code, text = opened([name])
        if built:
            code, text = run("/w/duman", *given, timeout=10)
        return want[0] == 0 and (code, text.removesuffix("ayakta\n").strip()) == (0, want[1].strip())
    return None


def smoke():
    """Derlenen bütün modüller tek programda bağlanıp açılıyor mu."""
    bad = {e[0] for e in said["errors"]}
    names = sorted(n for n in written() if n not in bad)
    if not names:
        return tell(smoke=False, smoke_said="no module compiles")
    built, code, text = opened(names)
    note = ""
    if built and code:
        alone = {n: same for n in names if (same := program(n)) is not None}
        if alone and all(alone.values()):
            built, code, text = opened([n for n in names if n not in alone])
            note = f"{', '.join(alone)}: a program that needs arguments, in Crystal too. Started on its own with the same arguments as the original, it printed the same."
    why = re.search(r"Error: (.*)", text)
    tell(smoke=code == 0 and "ayakta" in text, smoke_said=note if code == 0 else (why[1] if why else text.strip()[-200:])[:300])


def by_file(rows):
    """Dosya dosya sonuç; derlenmeyen her testin nedeni `measure`un günlüğünden gelir."""
    made = []
    for name, total, passed, failed in rows:
        log = open(f"{OUT}/olcum/{name}.log", encoding="utf8").read()
        dropped = re.findall(r"^DERLENMEDI (.*?) :: (.*)$", log, flags=re.M)
        rest = re.sub(r"^DERLENMEDI .*\n", "", log, flags=re.M).strip()
        stuck = re.search(r"^TAKILDI: (.*)\n?", rest, flags=re.M)
        if stuck:
            rest = f"{stuck[1]}\n{rest.replace(stuck[0], '')}"
        made.append({"name": name, "tests": total, "passed": passed, "failed": failed, "dropped": [[a[:120], b[:250]] for a, b in dropped[:150]],
                     "said": rest[:3000] if passed < total and (failed or stuck or not dropped) else ""})
    return made


def tests():
    if NAME == "kemal":
        since = time.time()
        text = run(sys.executable, "/arac/test/kemal/measure.py", SRC, OUT, TESTS, "smoke", "live", timeout=200)[1]
        own = re.findall(r"^(\w+): (\d+) test, (\d+) geçti, (\d+) kaldı", text, flags=re.M)
        live = len(own) == 2 and all(r[1] == r[2] for r in own)
        step("smoke", since)
        tell(smoke=said["smoke"] and live, smoke_said=said["smoke_said"] if live or not said["smoke"] else text.strip()[-1500:])
        since = time.time()
        text = run(sys.executable, "/arac/test/kemal/measure.py", SRC, OUT, TESTS, timeout=1800)[1]
        rows = [(n, int(t), int(p), int(f)) for n, t, p, f in re.findall(r"^(\S+): (\d+) test, (\d+) geçti, (\d+) kaldı", text, flags=re.M)]
        whole = "TOPLAM" in text
    else:
        since = time.time()
        os.makedirs(OUT + "/olcum", exist_ok=True)
        names = []
        for path in sorted(glob.glob(TESTS + "/*_test.iyi")):
            shutil.copy(path, OUT)
            names.append(os.path.basename(path)[:-9])
        # Testlerin okuduğu dosyalar.
        shutil.copytree(f"{SRC}/spec", f"{OUT}/spec", dirs_exist_ok=True)
        real, sys.stdout = sys.stdout, sys.stderr
        try:
            with ThreadPoolExecutor(4) as pool:
                rows = [(n, *r) for n, r in zip(names, pool.map(lambda n: measure.measure(OUT, n), names))]
        finally:
            sys.stdout = real
        whole = True
    step("tests", since)
    if whole:
        tell(status="measured", tests=sum(r[1] for r in rows), passed=sum(r[2] for r in rows), failed=sum(r[3] for r in rows), files=by_file(rows))


def cpu(pid):
    return sum(map(int, open(f"/proc/{pid}/stat").read().rsplit(")", 1)[1].split()[11:13]))


def high_water(pid):
    """En çok kullandığı bellek, KB. `ru_maxrss` olmaz: onu başlatan Python'unkini de sayar."""
    found = re.search(r"VmHWM:\s*(\d+)", open(f"/proc/{pid}/status").read())
    return int(found[1]) if found else 0


def spread(values):
    return {"median": round(statistics.median(values), 2), "min": round(min(values), 2), "max": round(max(values), 2), "all": [round(v, 2) for v in values]}


def built(kind, source, target, cwd):
    """(derleme bilgisi, hata)"""
    since = time.time()
    code, text = run(kind, "build", "--release", "-o", target, source, cwd=cwd, timeout=400)
    if code:
        return None, f"{kind} {source}: {text.strip()[-600:]}"
    return {"build_s": round(time.time() - since, 1), "bytes": os.path.getsize(target)}, ""


ROUTES = (("/", "Merhaba"), ("/users/7", "user 7"), ("/json", '{"name":"iyi","ok":true,"sayi":42}'))


def bench(seconds=2, rounds=5):
    """Kemal ve çevrilmişi dönüşümlü. Asıl sayı istek başına işlemci süresidir (µs):
    istek/sn dolu makinede yanıltır, o yanıltmaz."""
    app = open("/arac/bench/http/kemal/app.cr").read()
    measure.write(SRC + "/tur_app.cr", app.replace('require "kemal"', 'require "./src/kemal"'))
    shutil.copy("/arac/site/kemal-app.iyi", OUT + "/tur_app.iyi")
    apps = {}
    for kind, source, where in (("crystal", "tur_app.cr", SRC), ("iyi", "tur_app.iyi", OUT)):
        apps[kind], problem = built(kind, source, f"/w/app-{kind}", where)
        if problem:
            return tell(bench_said=problem)
    took, rate = {}, {}
    for _ in range(rounds):
        for kind, port in (("crystal", 4001), ("iyi", 4002)):
            server = subprocess.Popen([f"/w/app-{kind}"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            try:
                time.sleep(0.7)
                for route, want in ROUTES:
                    url = f"http://127.0.0.1:{port}{route}"
                    got = urllib.request.urlopen(url, timeout=3).read().decode()
                    if got != want:
                        return tell(bench_said=f"{kind} {route}: {got[:100]!r}")
                    before = cpu(server.pid)
                    text = run("wrk", "-t2", "-c64", f"-d{seconds}s", url)[1]
                    spent = cpu(server.pid) - before
                    if "Non-2xx" in text:
                        return tell(bench_said=f"{kind} {route}: Non-2xx")
                    took.setdefault((route, kind), []).append(spent * 10000 / int(re.search(r"(\d+) requests in", text)[1]))
                    rate.setdefault((route, kind), []).append(float(re.search(r"Requests/sec:\s*([\d.]+)", text)[1]))
                apps[kind]["peak_kb"] = max(high_water(server.pid), apps[kind].get("peak_kb", 0))
            except (OSError, TypeError) as e:
                return tell(bench_said=f"{kind}: {e}")
            finally:
                server.kill()
                server.wait()
    routes = [{"route": r, **{k: {"us": spread(took[r, k]), "rps": spread(rate[r, k])} for k in apps}} for r, _ in ROUTES]
    tell(bench={"routes": routes, "apps": apps, "rounds": rounds, "seconds": seconds})


def programs(rounds=11):
    """`bench/programs`: Crystal'de yazılı küçük programlar, araçla çevrilmiş hâlleriyle dönüşümlü;
    ikisi gerçek bir shard'ı (radix, toml) kullanır, o da araçla çevrilir.
    Çıktısı farklı olanın süresi yazılmaz. Süre çekirdeğin sayımıdır (`wait4`)."""
    made = []
    for path in sorted(glob.glob(SRC + "/src/*.cr")):
        name = os.path.basename(path)[:-3]
        row = {"name": name, "crystal_source": open(path, encoding="utf8").read(), "said": ""}
        made.append(row)
        if not os.path.exists(f"{OUT}/{name}.iyi"):
            row["said"] = "did not convert"
            continue
        row["iyi_source"] = open(f"{OUT}/{name}.iyi", encoding="utf8").read()
        for kind, source, where in (("crystal", f"src/{name}.cr", SRC), ("iyi", f"{name}.iyi", OUT)):
            row[kind], problem = built(kind, source, f"/w/{name}-{kind}", where)
            row["said"] = row["said"] or problem
        if row["said"]:
            continue
        spent, peak, outputs = {"crystal": [], "iyi": []}, {"crystal": 0, "iyi": 0}, {}
        for _ in range(rounds):
            for kind in spent:
                with open("/w/cikti.txt", "w+b") as out:
                    p = subprocess.Popen([f"/w/{name}-{kind}"], stdout=out, stderr=subprocess.STDOUT)
                    ends, over = time.time() + 60, 0
                    while not over:
                        # `exec`ten önce okunan bellek Python'undur.
                        try:
                            if os.readlink(f"/proc/{p.pid}/exe") == f"/w/{name}-{kind}":
                                peak[kind] = max(peak[kind], high_water(p.pid))
                        except OSError:
                            pass  # program bitti
                        if time.time() > ends:
                            p.kill()
                        time.sleep(0.005)
                        over, status, used = os.wait4(p.pid, os.WNOHANG)
                    p.returncode = status
                    out.seek(0)
                    outputs[kind] = f"{out.read(500).decode('utf8', 'replace').strip()} (exit {status})"
                spent[kind].append(used.ru_utime + used.ru_stime)
            if outputs["crystal"] != outputs["iyi"]:
                row["said"] = f"different output: Crystal {outputs['crystal']!r}, iyi {outputs['iyi']!r}"
                break
        else:
            row["output"] = outputs["crystal"]
            for kind in spent:
                row[kind].update(cpu_s=spread(spent[kind]), peak_kb=peak[kind])
        tell(programs=made)
    tell(status="measured", programs=made)


def main():
    shutil.copytree("/arac/bench/programs" if NAME == "programs" else f"/src/{NAME}", SRC, symlinks=True)
    for shard in ("radix", "toml") if NAME == "programs" else ():
        shutil.copytree(f"/src/{shard}", f"{SRC}/lib/{shard}", symlinks=True)
    shutil.copytree("/arac", "/w/arac", ignore=shutil.ignore_patterns(".git", "bench", "examples", "test"))
    since = time.time()
    with ThreadPoolExecutor(2) as pool:
        tree = pool.submit(run, "crystal", "build", "-o", TREE, "src/tree.cr", cwd="/w/arac")
        code, text = run("iyi", "build", "-o", TOOL, "src/main.iyi", cwd="/w/arac")
    code, text = (code, text) if code else tree.result()
    step("tool", since)
    if code:
        return tell(errors=[["tool", text.strip()[-400:]]])
    since = time.time()
    ok = convert()
    step("convert", since)
    if ok and NAME == "programs":
        programs()
    elif ok:
        smoke()
        tests()
        if NAME == "kemal":
            since = time.time()
            bench()
            step("benchmark", since)
            tell()


main()
