"""Deneme sayfasını ``dist`` klasörüne kurar: ``uv run python sayfa/kur.py``"""

import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
PACKAGE = HERE.parent / "src" / "gerisar"
TARGET = HERE.parent / "dist-sayfa"
PYODIDE = ("pyodide.mjs", "pyodide.asm.mjs", "pyodide.asm.wasm", "python_stdlib.zip", "pyodide-lock.json")

shutil.rmtree(TARGET, ignore_errors=True)
(TARGET / "pyodide").mkdir(parents=True)
for name in ("index.html", "sayfa.css", "sayfa.js", "kayitlar.js", "isci.js", "calistir.py"):
    shutil.copy(HERE / name, TARGET)
for name in PYODIDE:
    shutil.copy(HERE / "node_modules" / "pyodide" / name, TARGET / "pyodide")
shutil.copytree(HERE / "ornekler", TARGET / "ornekler", ignore=shutil.ignore_patterns("__pycache__"))

for example in sorted((HERE / "ornekler").glob("*.py")):
    # Kasa örneği bilerek hata verir, çıkış koduna bakılmaz.
    command = [sys.executable, "-X", "utf8", "-m", "gerisar", "-c", str(TARGET / f"{example.stem}.html"), example.name]
    subprocess.run(command, cwd=example.parent, capture_output=True, check=False)
    assert (TARGET / f"{example.stem}.html").is_file(), example

with zipfile.ZipFile(TARGET / "gerisar.zip", "w", zipfile.ZIP_DEFLATED) as archive:
    for path in sorted(PACKAGE.rglob("*")):
        if path.is_file() and "__pycache__" not in path.parts:
            archive.write(path, path.relative_to(PACKAGE.parent).as_posix())
print(TARGET)
