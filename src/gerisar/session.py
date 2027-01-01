"""Hangi dosyaların izleneceği, çıktının yakalanması ve kaydın yazılması."""

import sys
import sysconfig
from collections.abc import Callable, Iterable
from pathlib import Path
from typing import Any

from .recorder import SECRET, Recorder
from .report import export, page
from .values import exception

INSTALLED = ("site-packages", "dist-packages")
STDLIB = Path(sysconfig.get_path("stdlib")).resolve()
OWN = Path(__file__).resolve().parent


def own_files(roots: Iterable[Path], exclude: Iterable[Path] = ()) -> Callable[[str], bool]:
    """Verilen klasörlerin altındaki, kurulmuş paketlere ait olmayan dosyalar."""
    folders = [root.resolve() for root in roots]

    excluded = [item.resolve() for item in exclude]

    def wanted(name: str) -> bool:
        if name.startswith("<"):
            return False
        try:
            path = Path(name).resolve()
        except OSError:
            return False
        if path.is_relative_to(STDLIB) or path.is_relative_to(OWN) or any(part in INSTALLED for part in path.parts):
            return False
        if any(path.is_relative_to(item) for item in excluded):
            return False
        return any(path.is_relative_to(folder) for folder in folders)

    return wanted


class Listener:
    """Yazılanı olduğu gibi geçirir, hangi adımda yazıldığını not eder."""

    def __init__(self, stream: Any, mark: str, recorder: Recorder) -> None:
        self._stream = stream
        self._mark = mark
        self._recorder = recorder

    def write(self, text: str) -> int:
        output = self._recorder.output
        step = max(self._recorder.now() - 1, 0)
        if output and output[-1][:2] == (step, self._mark):
            output[-1] = step, self._mark, output[-1][2] + text
        else:
            output.append((step, self._mark, text))
        written: int = self._stream.write(text)
        return written

    def writelines(self, lines: Iterable[str]) -> None:
        for line in lines:
            self.write(line)

    def __getattr__(self, name: str) -> Any:
        return getattr(self._stream, name)


class Session:
    """``with`` bloğunda çalışan her şeyi kaydeder."""

    def __init__(
        self, roots: Iterable[Path], limit: int = 200_000, secret: str | None = None, *, exclude: Iterable[Path] = ()
    ) -> None:
        pattern = f"{SECRET}|{secret}" if secret else SECRET
        self.recorder = Recorder(own_files(roots, exclude), limit, pattern)
        self.error: str | None = None

    def __enter__(self) -> "Session":
        self.streams = sys.stdout, sys.stderr
        sys.stdout = Listener(sys.stdout, "o", self.recorder)
        sys.stderr = Listener(sys.stderr, "e", self.recorder)
        self.recorder.start()
        return self

    def __exit__(self, _type: object, error: BaseException | None, _trace: object) -> None:
        self.recorder.stop()
        for name, stream in zip(("stdout", "stderr"), self.streams):
            if isinstance(getattr(sys, name), Listener):
                setattr(sys, name, stream)
        if error is not None and not isinstance(error, SystemExit):
            self.error = exception(error)

    def __len__(self) -> int:
        return len(self.recorder.step_line)

    def save(self, path: Path, program: str, lang: str = "en") -> None:
        if self.recorder.failure is not None:
            raise RuntimeError("kayıt yarıda kaldı") from self.recorder.failure
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(page(export(self.recorder, program, self.error), lang), encoding="utf-8")
