"""``gerisar program.py``"""

import argparse
import io
import re
import runpy
import sys
import traceback
import types
import webbrowser
from collections.abc import Callable
from pathlib import Path
from typing import Any

from .session import Session
from .turkce import TurkishParser

TEXTS = {
    "en": {
        "description": "Records a program. The HTML file it writes lets you step forward and backward through the run.",
        "usage": "gerisar [options] (program.py | -m module) [program arguments]",
        "module": "run a module instead of a file",
        "file": "FILE",
        "number": "NUMBER",
        "folder": "FOLDER",
        "path": "PATH",
        "pattern": "PATTERN",
        "output": "file to write the recording to (default <program>.gerisar.html)",
        "open": "open it in the browser when done",
        "steps": "number of last steps to keep (200000)",
        "include": "folder to trace outside the current one",
        "exclude": "file or folder not to trace",
        "hide": "regular expression for names whose values are not written",
        "lang": "language of the output (en)",
        "help": "show this help",
        "positive": "must be a number greater than zero",
        "invalid": "invalid regular expression",
        "missing": "file not found",
        "nothing": "no line to record ran",
        "saved": "{} steps, {}",
    },
    "tr": {
        "description": "Programı kaydeder. Çıkan HTML dosyasında çalışması ileri geri sarılır.",
        "usage": "gerisar [seçenekler] (program.py | -m modül) [programın argümanları]",
        "module": "dosya yerine modül çalıştır",
        "file": "DOSYA",
        "number": "SAYI",
        "folder": "KLASÖR",
        "path": "YOL",
        "pattern": "DESEN",
        "output": "kaydın yazılacağı dosya (varsayılan <program>.gerisar.html)",
        "open": "bitince tarayıcıda aç",
        "steps": "tutulacak son adım sayısı (200000)",
        "include": "bulunduğun klasör dışında izlenecek klasör",
        "exclude": "izlenmeyecek dosya veya klasör",
        "hide": "değeri yazılmayacak adlar için düzenli ifade",
        "lang": "yazıların dili (en)",
        "help": "bu yardımı göster",
        "positive": "sıfırdan büyük bir sayı olmalı",
        "invalid": "geçersiz düzenli ifade",
        "missing": "dosya bulunamadı",
        "nothing": "izlenecek satır çalışmadı",
        "saved": "{} adım, {}",
    },
}
TAKES_VALUE = {"-c", "--output", "--steps", "--include", "--exclude", "--hide"}
TAKES_VALUE |= {"--cikti", "--adim", "--dahil", "--haric", "--gizle"}


def language(arguments: list[str]) -> str:
    """Yardım ve hata yazıları da seçilen dilde olsun diye ayrıştırmadan önce bakılır."""
    rest = iter(arguments)
    for argument in rest:
        name, _, value = argument.partition("=")
        if name in ("--lang", "--dil"):
            return value or next(rest, "en")
        if argument in TAKES_VALUE:
            next(rest, None)
        elif not argument.startswith("-"):
            break
    return "en"


def parser(lang: str = "en") -> argparse.ArgumentParser:
    t = TEXTS[lang]
    maker = TurkishParser if lang == "tr" else argparse.ArgumentParser
    made = maker(prog="gerisar", description=t["description"], usage=t["usage"], add_help=False)

    def add(english: str, turkish: str, *short: str, **settings: Any) -> None:
        """Yardımda seçilen dilin adı görünür, öteki de çalışır."""
        shown, other = (turkish, english) if lang == "tr" else (english, turkish)
        settings["dest"] = turkish.lstrip("-")
        made.add_argument(*short, shown, **settings)
        made.add_argument(other, **{**settings, "help": argparse.SUPPRESS})

    made.add_argument("-m", dest="module", action="store_true", help=t["module"])
    add("--output", "--cikti", "-c", metavar=t["file"], help=t["output"])
    add("--open", "--ac", "-a", action="store_true", help=t["open"])
    add("--steps", "--adim", type=positive(lang), default=200_000, metavar=t["number"], help=t["steps"])
    add("--include", "--dahil", action="append", default=[], metavar=t["folder"], help=t["include"])
    add("--exclude", "--haric", action="append", default=[], metavar=t["path"], help=t["exclude"])
    add("--hide", "--gizle", type=pattern(lang), metavar=t["pattern"], help=t["hide"])
    made.add_argument("--lang", "--dil", choices=tuple(TEXTS), default="en", help=t["lang"])
    made.add_argument("-h", "--help", action="help", help=t["help"])
    made.add_argument("program", help=argparse.SUPPRESS)
    made.add_argument("arguments", nargs=argparse.REMAINDER, help=argparse.SUPPRESS)
    return made


def positive(lang: str) -> Callable[[str], int]:
    def parse(text: str) -> int:
        if not text.isdecimal() or int(text) == 0:
            raise argparse.ArgumentTypeError(TEXTS[lang]["positive"])
        return int(text)

    return parse


def pattern(lang: str) -> Callable[[str], str]:
    def parse(text: str) -> str:
        try:
            re.compile(text)
        except re.error as error:
            raise argparse.ArgumentTypeError(f"{TEXTS[lang]['invalid']}: {error}") from None
        return text

    return parse


def main(arguments: list[str] | None = None) -> None:
    for stream in (sys.stdout, sys.stderr):
        if isinstance(stream, io.TextIOWrapper):
            stream.reconfigure(errors="backslashreplace")
    given = sys.argv[1:] if arguments is None else arguments
    chosen = language(given)
    made = parser(chosen if chosen in TEXTS else "en")
    options = made.parse_args(given)
    t = TEXTS[options.lang]
    path = Path(options.program)
    if not options.module and not path.is_file():
        made.error(f"{t['missing']}: {path}")
    target = Path(options.cikti or f"{options.program if options.module else path.stem}.gerisar.html")

    roots = [Path.cwd(), *map(Path, options.dahil)]
    if not options.module:
        roots.append(path.resolve().parent)
    session = Session(roots, options.adim, options.gizle, exclude=map(Path, options.haric))
    code = 0
    try:
        with session:
            if options.module:
                run_module(options.program, options.arguments)
            else:
                run_file(path, options.arguments)
    except SystemExit as exit:
        code = exit.code if isinstance(exit.code, int) else 0 if exit.code is None else 1
        if isinstance(exit.code, str):
            print(exit.code, file=sys.stderr)
    except KeyboardInterrupt:
        # Sonsuz döngüyü durduran da kaydı görmek ister.
        code = 130
    except BaseException as error:
        code = 1
        show(error)
    if len(session) == 0:
        print(f"gerisar: {t['nothing']}", file=sys.stderr)
    else:
        session.save(target, path.name if not options.module else options.program, options.lang)
        steps = f"{len(session):,}"
        if options.lang == "tr":
            steps = steps.replace(",", ".")
        print(f"gerisar: {t['saved'].format(steps, target)}", file=sys.stderr)
        if options.ac:
            webbrowser.open(target.resolve().as_uri())
    sys.exit(code)


def run_file(path: Path, arguments: list[str]) -> None:
    name = str(path.resolve())
    with io.open_code(name) as file:
        code = compile(file.read(), name, "exec", dont_inherit=True)
    module = types.ModuleType("__main__")
    module.__file__ = name
    module.__dict__["__builtins__"] = __builtins__
    sys.modules["__main__"] = module
    sys.argv = [str(path), *arguments]
    sys.path.insert(0, str(path.resolve().parent))
    exec(code, module.__dict__)


def run_module(name: str, arguments: list[str]) -> None:
    sys.argv = [name, *arguments]
    sys.path.insert(0, str(Path.cwd()))
    runpy.run_module(name, run_name="__main__", alter_sys=True)


def show(error: BaseException) -> None:
    """Python'ın kendi hata dökümü, bizim çerçevelerimiz olmadan."""
    trace = error.__traceback__
    own = str(Path(__file__).resolve().parent)
    while trace and (trace.tb_frame.f_code.co_filename.startswith(own) or "runpy" in trace.tb_frame.f_code.co_filename):
        trace = trace.tb_next
    traceback.print_exception(type(error), error, trace)
