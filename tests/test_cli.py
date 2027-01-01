import base64
import json
import re
import subprocess
import sys
import zlib
from pathlib import Path
from typing import Any

import pytest

pytest_plugins = ["pytester"]


def python(folder: Path, *arguments: str) -> subprocess.CompletedProcess[str]:
    command = [sys.executable, "-X", "utf8", *arguments]
    return subprocess.run(command, cwd=folder, capture_output=True, text=True, encoding="utf-8", timeout=60)


def run(folder: Path, *arguments: str) -> subprocess.CompletedProcess[str]:
    return python(folder, "-m", "gerisar", *arguments)


def read(path: Path) -> dict[str, Any]:
    packed = re.search(r'id="veri">([^<]+)<', path.read_text(encoding="utf-8"))
    assert packed
    data: dict[str, Any] = json.loads(zlib.decompress(base64.b64decode(packed[1])))
    return data


def test_program_behaves_as_if_run_by_python(tmp_path: Path) -> None:
    (tmp_path / "yan.py").write_text("DEGER = 5\n", encoding="utf-8")
    (tmp_path / "ana.py").write_text(
        "import sys, json, yan\nprint(__name__, sys.argv, yan.DEGER, __file__.endswith('ana.py'))\n"
        "json.dumps({'a': 1})\nprint('hata akışı', file=sys.stderr)\nsys.exit(7)\n",
        encoding="utf-8",
    )
    plain = python(tmp_path, "ana.py", "x", "--ac")
    recorded = run(tmp_path, "ana.py", "x", "--ac")
    assert plain.stdout == "__main__ ['ana.py', 'x', '--ac'] 5 True\n"
    assert (recorded.returncode, recorded.stdout) == (plain.returncode, plain.stdout)
    assert plain.returncode == 7
    assert recorded.stderr == "hata akışı\ngerisar: 8 steps, ana.gerisar.html\n"
    data = read(tmp_path / "ana.gerisar.html")
    assert [each["name"] for each in data["files"]] == ["ana.py", "yan.py"]
    assert [each[1:] for each in data["output"]] == [
        ["o", plain.stdout],
        ["e", "hata akışı\n"],
    ]
    assert data["error"] is None


def test_error_is_shown_like_python_does(tmp_path: Path) -> None:
    (tmp_path / "ana.py").write_text("def f():\n    return 1 / 0\nf()\n", encoding="utf-8")
    plain = python(tmp_path, str(tmp_path / "ana.py"))
    recorded = run(tmp_path, str(tmp_path / "ana.py"))
    assert recorded.returncode == 1
    assert recorded.stderr.startswith(plain.stderr)
    assert read(tmp_path / "ana.gerisar.html")["error"] == "ZeroDivisionError('division by zero')"


def test_module_limit_and_output_path(tmp_path: Path) -> None:
    package = tmp_path / "paket"
    package.mkdir()
    (package / "__init__.py").write_text("", encoding="utf-8")
    (package / "__main__.py").write_text("t = 0\nfor i in range(1000):\n    t += i\nprint(t)\n", encoding="utf-8")
    recorded = run(tmp_path, "-c", "kayit/x.html", "--adim", "50", "-m", "paket")
    assert (recorded.returncode, recorded.stdout) == (0, "499500\n")
    data = read(tmp_path / "kayit" / "x.html")
    assert 50 <= len(data["step"]["line"]) <= 100
    assert data["first"] + len(data["step"]["line"]) == 2006


@pytest.mark.parametrize("arguments", [[], ["yok.py"], ["--adim", "0", "a.py"], ["--gizle", "(", "a.py"]])
def test_wrong_usage(tmp_path: Path, arguments: list[str]) -> None:
    (tmp_path / "a.py").write_text("x = 1\n", encoding="utf-8")
    assert run(tmp_path, *arguments).returncode == 2


@pytest.mark.parametrize(
    ("arguments", "lang", "saved", "missing"),
    [
        ([], "en", "gerisar: 2 steps, a.gerisar.html", "file not found"),
        (["--lang", "tr"], "tr", "gerisar: 2 adım, a.gerisar.html", "dosya bulunamadı"),
        (["--dil=tr"], "tr", "gerisar: 2 adım, a.gerisar.html", "dosya bulunamadı"),
    ],
)
def test_language(tmp_path: Path, arguments: list[str], lang: str, saved: str, missing: str) -> None:
    (tmp_path / "a.py").write_text("x = 1\n", encoding="utf-8")
    assert saved in run(tmp_path, *arguments, "a.py").stderr
    assert f'<html lang="{lang}">' in (tmp_path / "a.gerisar.html").read_text(encoding="utf-8")
    assert missing in run(tmp_path, *arguments, "yok.py").stderr


def test_program_arguments_are_not_read_as_ours(tmp_path: Path) -> None:
    (tmp_path / "a.py").write_text("import sys\nprint(sys.argv[1:])\n", encoding="utf-8")
    done = run(tmp_path, "a.py", "--lang", "tr")
    assert done.stdout == "['--lang', 'tr']\n" and "steps" in done.stderr


def test_secrets_never_reach_the_file(tmp_path: Path) -> None:
    (tmp_path / "a.py").write_text(
        "import os\nparola = os.environ.get('X', 'cok' + 'gizli')\npin = 'dort' + 'hane'\nx = 1\n", encoding="utf-8"
    )
    run(tmp_path, "--gizle", "^pin$", "a.py")
    texts = " ".join(read(tmp_path / "a.gerisar.html")["texts"])
    assert "cokgizli" not in texts and "dorthane" not in texts


def test_block_is_recorded_even_when_it_fails(tmp_path: Path) -> None:
    (tmp_path / "a.py").write_text(
        "from gerisar import kaydet\ndef f(x):\n    return 10 / x\nwith kaydet('blok.html'):\n    f(5)\n    f(0)\n",
        encoding="utf-8",
    )
    done = python(tmp_path, "a.py")
    assert done.returncode == 1 and "ZeroDivisionError" in done.stderr
    data = read(tmp_path / "blok.html")
    assert "f" in [name for name, _, _ in data["codes"]]
    assert data["step"]["kind"].count("h") >= 1


def test_pytest_keeps_only_failing_tests(pytester: pytest.Pytester) -> None:
    pytester.makepyfile("""
        import pytest
        def bol(a, b):
            return a / b
        def test_gecen():
            assert bol(4, 2) == 2
        @pytest.mark.parametrize("b", [1, 0])
        def test_kalan(b):
            assert bol(4, b) == 4
    """)
    result = pytester.runpytest_subprocess("--gerisar", "-p", "no:cacheprovider")
    result.assert_outcomes(passed=2, failed=1)
    saved = list((pytester.path / "gerisar-kayit").iterdir())
    assert [path.name for path in saved] == ["test_pytest_keeps_only_failing_tests.py-test_kalan[0].html"]
    data = read(saved[0])
    assert data["error"] == "ZeroDivisionError('division by zero')"
    assert {name for name, _, _ in data["codes"]} == {"test_kalan", "bol"}


def test_excluded_paths(tmp_path: Path) -> None:
    (tmp_path / "lib").mkdir()
    (tmp_path / "lib/x.py").write_text("a = 7")
    (tmp_path / "yan.py").write_text("b = 2")
    (tmp_path / "ana.py").write_text("from lib.x import a\nfrom yan import b\nprint(a+b)")
    result = run(tmp_path, "--dahil", "lib", "--haric", "lib", "--haric", "yan.py", "ana.py")
    assert result.stdout.strip() == "9"
    assert [item["name"] for item in read(tmp_path / "ana.gerisar.html")["files"]] == ["ana.py"]


def test_english_option_names(tmp_path: Path) -> None:
    (tmp_path / "a.py").write_text("x = 1\n", encoding="utf-8")
    done = run(tmp_path, "--output", "k.html", "--steps", "9", "--hide", "^x$", "--include", ".", "a.py")
    assert done.returncode == 0, done.stderr
    assert (tmp_path / "k.html").is_file()
    assert run(tmp_path, "--exclude", "a.py", "a.py").returncode == 0
    old = run(tmp_path, "--cikti", "e.html", "--adim", "9", "--gizle", "^x$", "--dahil", ".", "a.py")
    assert old.returncode == 0 and (tmp_path / "e.html").is_file()


@pytest.mark.parametrize(
    ("lang", "shown", "hidden"),
    [
        ("en", ["--output", "--steps", "--hide", "--include", "--exclude", "--open"], ["--cikti", "--adim", "--gizle"]),
        ("tr", ["--cikti", "--adim", "--gizle", "--dahil", "--haric", "--ac"], ["--output", "--steps", "--hide"]),
    ],
)
def test_help_shows_names_of_the_language(tmp_path: Path, lang: str, shown: list[str], hidden: list[str]) -> None:
    text = run(tmp_path, "--lang", lang, "--help").stdout
    assert all(name in text for name in shown), text
    assert not any(name in text for name in hidden), text


def test_usage_errors_in_turkish(tmp_path: Path) -> None:
    help_text = run(tmp_path, "--lang", "tr", "--help").stdout
    assert help_text.startswith("kullanım: gerisar") and "seçenekler:" in help_text
    failed = run(tmp_path, "--lang", "tr")
    assert failed.returncode == 2
    assert "gerisar: hata: şu argümanlar gerekli: program" in failed.stderr
    assert "usage:" not in failed.stderr and "error:" not in failed.stderr
    assert "--adim: bir değer bekliyor" in run(tmp_path, "--lang", "tr", "--adim").stderr


def test_kdv_file_with_bom_turkish_name_and_input(tmp_path: Path) -> None:
    source = 'ad = input()\nprint("Merhaba", ad)\n1 / 0\n'
    (tmp_path / "bölme programı.kdv").write_text(source, encoding="utf-8-sig", newline="\n")
    command = [sys.executable, "-X", "utf8", "-m", "gerisar", "bölme programı.kdv"]
    result = subprocess.run(
        command, cwd=tmp_path, input="Ece\n", capture_output=True, text=True, encoding="utf-8", timeout=60
    )
    assert result.returncode == 1 and result.stdout == "Merhaba Ece\n", result.stderr
    assert "bölme programı.kdv" in result.stderr and "1 / 0" in result.stderr
    assert read(tmp_path / "bölme programı.gerisar.html")["files"] == [{"name": "bölme programı.kdv", "source": source}]
