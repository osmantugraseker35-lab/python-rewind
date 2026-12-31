"""``gerisar program.py``"""

import argparse
import io
import re
import runpy
import sys
import traceback
import types
import webbrowser
from pathlib import Path

from .session import Session


def parser() -> argparse.ArgumentParser:
    made = argparse.ArgumentParser(
        prog="gerisar",
        description="Programı kaydeder. Çıkan HTML dosyasında çalışması ileri geri sarılır.",
        usage="gerisar [seçenekler] (program.py | -m modül) [programın argümanları]",
        add_help=False,
    )
    made.add_argument("-m", dest="module", action="store_true", help="dosya yerine modül çalıştır")
    made.add_argument(
        "-c", "--cikti", metavar="DOSYA", help="kaydın yazılacağı dosya (varsayılan <program>.gerisar.html)"
    )
    made.add_argument("-a", "--ac", action="store_true", help="bitince tarayıcıda aç")
    made.add_argument(
        "--adim", type=positive, default=200_000, metavar="SAYI", help="tutulacak son adım sayısı (200000)"
    )
    made.add_argument(
        "--dahil", action="append", default=[], metavar="KLASÖR", help="bulunduğun klasör dışında izlenecek klasör"
    )
    made.add_argument("--haric", action="append", default=[], metavar="YOL", help="izlenmeyecek dosya veya klasör")
    made.add_argument("--gizle", type=pattern, metavar="DESEN", help="değeri yazılmayacak adlar için düzenli ifade")
    made.add_argument("-h", "--help", action="help", help="bu yardımı göster")
    made.add_argument("program", help=argparse.SUPPRESS)
    made.add_argument("arguments", nargs=argparse.REMAINDER, help=argparse.SUPPRESS)
    return made


def positive(text: str) -> int:
    if not text.isdecimal() or int(text) == 0:
        raise argparse.ArgumentTypeError("sıfırdan büyük bir sayı olmalı")
    return int(text)


def pattern(text: str) -> str:
    try:
        re.compile(text)
    except re.error as error:
        raise argparse.ArgumentTypeError(f"geçersiz düzenli ifade: {error}") from None
    return text


def main(arguments: list[str] | None = None) -> None:
    for stream in (sys.stdout, sys.stderr):
        if isinstance(stream, io.TextIOWrapper):
            stream.reconfigure(errors="backslashreplace")
    made = parser()
    options = made.parse_args(arguments)
    path = Path(options.program)
    if not options.module and not path.is_file():
        made.error(f"dosya bulunamadı: {path}")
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
        print("gerisar: izlenecek satır çalışmadı", file=sys.stderr)
    else:
        session.save(target, path.name if not options.module else options.program)
        steps = f"{len(session):,}".replace(",", ".")
        print(f"gerisar: {steps} adım, {target}", file=sys.stderr)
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
