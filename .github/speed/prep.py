"""prep.py YAN AD [KURAL]: /arac'taki araçla AD'ı çevirir, release programlarını /keep'e koyar."""
import glob, os, shutil, sys
from concurrent.futures import ThreadPoolExecutor
SIDE = sys.argv[1]; sys.argv = sys.argv[1:]
sys.path.insert(0, "/arac/site")
# `project.py` içe aktarılınca `main()`i de koşar; yalnız işlevleri alınır.
import types
text = open("/arac/site/project.py", encoding="utf8").read()
assert text.rstrip().endswith("\nmain()")
p = types.ModuleType("project")
exec(compile(text.rstrip()[:-6], "project.py", "exec"), p.__dict__)
shutil.copytree("/arac/bench/programs" if p.NAME == "programs" else f"/src/{p.NAME}", p.SRC, symlinks=True)
for shard in ("radix", "toml") if p.NAME == "programs" else ():
    shutil.copytree(f"/src/{shard}", f"{p.SRC}/lib/{shard}", symlinks=True)
shutil.copytree("/arac", "/w/arac", ignore=shutil.ignore_patterns(".git", "bench", "examples", "test"))
with ThreadPoolExecutor(2) as pool:
    tree = pool.submit(p.run, "crystal", "build", "-o", p.TREE, "src/tree.cr", cwd="/w/arac")
    code, text = p.run("iyi", "build", "-o", p.TOOL, "src/main.iyi", cwd="/w/arac")
if code or tree.result()[0]: sys.exit(text + tree.result()[1])
if not p.convert(): sys.exit("convert")
if p.NAME == "kemal":
    p.measure.write(p.SRC + "/tur_app.cr", open("/arac/bench/http/kemal/app.cr").read().replace('require "kemal"', 'require "./src/kemal"'))
    shutil.copy("/arac/site/kemal-app.iyi", p.OUT + "/tur_app.iyi")
    jobs = [("kemal", "tur_app.cr", "tur_app.iyi")]
else:
    jobs = [(os.path.basename(f)[:-3], "src/" + os.path.basename(f), os.path.basename(f)[:-3] + ".iyi") for f in sorted(glob.glob(p.SRC + "/src/*.cr"))]
for name, cr, iyi in jobs:
    print(SIDE, name, p.built("iyi", iyi, f"/keep/{name}-{SIDE}", p.OUT), flush=True)
    if SIDE == "before":
        print("crystal", name, p.built("crystal", cr, f"/keep/{name}-crystal", p.SRC), flush=True)
        shutil.copy(f"/keep/{name}-before", f"/keep/{name}-same")
os.makedirs(f"/keep/src-{SIDE}", exist_ok=True)
shutil.copytree(p.OUT, f"/keep/src-{SIDE}/{p.NAME}", ignore=shutil.ignore_patterns("lib", ".paket", ".build"), dirs_exist_ok=True)
