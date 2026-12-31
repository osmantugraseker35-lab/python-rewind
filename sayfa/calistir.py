"""Tarayıcıdaki Python'da çalışır: kodu kaydeder, izleyicinin sayfasını döndürür."""

import io
import linecache
import sys
import time
import traceback
from pathlib import Path

sys.path.append("/kutu")

from gerisar.cli import run_file, show
from gerisar.report import export, page
from gerisar.session import Session

monitoring = sys.monitoring
CLOCK = 4
SECONDS = 10


class TimeUp(BaseException):
    """Bitmeyen kod da son adımlarıyla gösterilir."""


def calistir(source: str, girdi: str = "", lang: str = "tr") -> tuple[str | None, str | None]:
    path = Path("program.py")
    path.write_text(source, encoding="utf-8")
    linecache.clearcache()
    sys.stdin = io.StringIO(girdi)
    try:
        compile(source, "program.py", "exec")
    except SyntaxError as error:
        return None, "".join(traceback.format_exception_only(error)).strip()

    end = time.monotonic() + SECONDS

    def tick(code: object, line: int) -> None:
        if time.monotonic() > end:
            # Saat bizim satırlarımızda da çalışıyor, ikinci kez atmasın.
            monitoring.set_events(CLOCK, 0)
            raise TimeUp

    session = Session([Path.cwd()], limit=50_000)
    monitoring.use_tool_id(CLOCK, "sure")
    monitoring.register_callback(CLOCK, monitoring.events.LINE, tick)
    monitoring.set_events(CLOCK, monitoring.events.LINE)
    try:
        with session:
            try:
                run_file(path, [])
            finally:
                monitoring.set_events(CLOCK, 0)
    except SystemExit:
        pass
    except TimeUp:
        session.error = f"{SECONDS} second limit" if lang == "en" else f"{SECONDS} saniye sınırı"
    except BaseException as error:
        show(error)
    finally:
        monitoring.free_tool_id(CLOCK)
    if len(session) == 0:
        return None, "There is no line to run." if lang == "en" else "Çalışacak satır yok."
    made = page(export(session.recorder, "program.py", session.error))
    return made.replace('<html lang="tr">', f'<html lang="{lang}">', 1), None
