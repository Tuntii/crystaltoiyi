"""Kemal'in kendi testlerini çevrilmiş Kemal'e karşı ölçer.

  crystaltoiyi convert KEMAL --out CIKTI --rules examples/kemal.toml
  crystaltoiyi spec KEMAL/spec --out TESTLER --in CIKTI --rules examples/kemal.toml
  python test/kemal/measure.py KEMAL CIKTI TESTLER [ad ...]

Derlenmeyen testi çıkarıp kalanı koşar; nedenler `CIKTI/olcum/AD.log`da. Testler
CIKTI'ya kopyalanır, KEMAL ve TESTLER değişmez. Tamamı iki dakikadan biraz fazla sürer.
"""
import glob, os, re, shutil, subprocess, sys
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
HELPER = open(HERE + "/spec_helper.iyi", encoding="utf8").read()
NAMES = re.findall(r"^pub (?:class|def) ([A-Za-z_]+)", HELPER, flags=re.M)
# Çevrilmeyen parçaların testleri.
LEFT_OUT = {"all"}
# Kemal'in değil bizim testlerimiz, gerçek sunucuda: `measure.py ... smoke live`.
OWN = ("smoke", "live")
TEST = re.compile(r'^\s*test "', re.M)
LIMIT = 150  # saniye; sunucu yüklüyken tek dosyanın derlemesi 50 saniyeyi aşıyor
# Dosyanın kendi modülü küçük harflidir, testin malzemesi olan `module GuardRules` değil.
FILE = re.compile(r"module [a-z]")
OPENS = re.compile(r"(^(test |module |pub |class |struct |def |private |abstract |describe )|\bdo( \|.*\|)?$|[({[]$)")


def write(path, text):
    with open(path, "w", encoding="utf8", newline="\n") as f:
        f.write(text)


def prepared(s):
    """spec_helper'ın dosyaya gömülen kopyası yerine elle yazılanı import eder."""
    # Yardımcı, import'lardan hemen sonra başlar.
    i, j = re.search(r"^module .*\n(?:\s*\n|import .*\n|include Kemal\n)*", s, re.M).end(), s.find("Spec.after_each do")
    if i < j:
        s = s[:i] + s[s.index("\nend\n", j) + 5:]
    s = re.sub(r"(?:HTTP::Client::)?Response\.from_io\((.+?), decompress: false\)", r"wire(\1)", s)
    # Aşağıdaki `::*` Kemal'in `Log`unu da getirir; testteki kütüphaneninkidir.
    s = re.sub(r'(^|[^\w:."])Log\.', r"\1Std::Log::Log.", s, flags=re.M)
    used = sorted(n for n in NAMES if re.search(rf"\b{n}\b", s))
    head = "import macros::*\nimport kemal_and_others::*\nimport spec_helper::{" + ", ".join(used) + "}\n"
    if re.search(r"\bwire\(", s) and not re.search(r"compat/http::\{[^}]*\bwire\b", s):
        if "import compat/http::{" in s:
            s = s.replace("import compat/http::{", "import compat/http::{wire, ", 1)
        else:
            head += "import compat/http::{wire}\n"
    at = re.search(r"^module .*\n", s, flags=re.M).end()
    return s[:at] + head + s[at:]


def without(lines, numbers):
    """Hatanın düştüğü en dış bloğu çıkarır; (kalan satırlar, çıkan ilk satır)."""
    for number in reversed(numbers):
        a = number - 1
        if lines[a].startswith("import ") or FILE.match(lines[a]):
            continue
        while a >= 0 and (not lines[a].strip() or lines[a][0] in " )}]#" or lines[a] == "end"):
            a -= 1
        if a < 0 or lines[a].startswith("import ") or FILE.match(lines[a]):
            continue
        b = a
        if a < number - 1 or OPENS.search(lines[a]):
            while b + 1 < len(lines) and (b == a or OPENS.search(lines[b]) or not re.match(r"(end|[)}\]])", lines[b])):
                b += 1
        return lines[:a] + lines[b + 1:], lines[a][:70]
    return None, ""


def measure(out, name):
    path = f"{out}/{name}_test.iyi"
    text = open(path, encoding="utf8").read()
    total, dropped, stuck = len(TEST.findall(text)), [], "still not building after 110 rounds"
    for _ in range(110):
        try:
            ran = subprocess.run(["iyi", "test", "-v", f"{name}_test.iyi"], capture_output=True, timeout=LIMIT, cwd=out)
        except subprocess.TimeoutExpired:
            said, stuck = "", f"no answer in {LIMIT} s"
            break
        said = (ran.stdout + ran.stderr).decode("utf8", "replace")
        # Satır başı: bir testin adı da "does not build" diyebilir.
        if not re.search(r"^\S+: does not build", said, flags=re.M):
            stuck = ""
            break
        why = re.search(r"Error: (.*)", said)
        why = why[1][:170] if why else "?"
        numbers = [int(x) for x in re.findall(re.escape(f"{name}_test.iyi") + r":(\d+)", said)]
        rest, first = without(text.split("\n"), numbers)
        if rest is None:
            # Testin çağırdığı makronun içindeki hata: testin satırını yalnız uzun iz söyler.
            ran = subprocess.run(["iyi", "check", "--error-trace", f"{name}_test.iyi"], capture_output=True, timeout=LIMIT, cwd=out)
            numbers = [int(x) for x in re.findall(r"^In " + re.escape(f"{name}_test.iyi") + r":(\d+)", ran.stderr.decode("utf8", "replace"), flags=re.M)]
            rest, first = without(text.split("\n"), numbers)
        if rest is None:
            stuck = why
            break
        dropped.append(f"DERLENMEDI {first} :: {why}\n")
        text = "\n".join(rest)
        write(path, text)
    left = len(TEST.findall(text))
    passed = failed = 0
    if not stuck:
        counts = re.search(r"named tests: (\d+) passed, (\d+) failed", said)
        if counts:
            passed, failed = int(counts[1]), int(counts[2])
        elif re.search(r"^1 passed", said, flags=re.M):
            passed = left
        else:
            stuck = "no result: " + said.strip()[-120:].replace("\n", " ")
    # Döngüyle üretilen testler kaynakta bir satırdır, koşunca çok: payda geçenden az olamaz.
    total = max(total, total - left + passed + failed)
    write(f"{out}/olcum/{name}.log", "".join(dropped) + (f"TAKILDI: {stuck}\n" if stuck else "") + said)
    print(f"{name}: {total} test, {passed} geçti, {failed} kaldı" + (f", TAKILDI: {stuck}" if stuck else ""), flush=True)
    return total, passed, failed


def main():
    sys.stdout.reconfigure(encoding="utf8")
    kemal, out, tests, *only = sys.argv[1:]
    os.makedirs(out + "/olcum", exist_ok=True)
    write(out + "/spec_helper.iyi", HELPER)
    for own in OWN:
        shutil.copy(f"{HERE}/{own}.iyi", f"{out}/{own}_test.iyi")
    for folder in ("asset", "static"):
        shutil.copytree(f"{kemal}/spec/{folder}", f"{out}/{folder}", dirs_exist_ok=True)
    names = sorted(os.path.basename(p)[:-9] for p in glob.glob(tests + "/*_test.iyi"))
    names = only or [n for n in names if n not in LEFT_OUT]
    for name in names:
        if name not in OWN:
            write(f"{out}/{name}_test.iyi", prepared(open(f"{tests}/{name}_test.iyi", encoding="utf8").read()))
    with ThreadPoolExecutor(4) as pool:
        found = list(pool.map(lambda n: measure(out, n), names))
    total, passed, failed = (sum(column) for column in zip(*found))
    print(f"TOPLAM {total} test: {passed} geçti, {failed} kaldı, {total - passed - failed} derlenmedi ya da ölçülemedi")


if __name__ == "__main__":
    main()
