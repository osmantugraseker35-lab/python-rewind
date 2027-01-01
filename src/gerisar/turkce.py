"""argparse'ın kendi yazıları Türkçe."""

import argparse
import re
import sys
from typing import Any, NoReturn

_WORDS = (
    (r"^usage: ", "kullanım: "),
    (r"^positional arguments:$", "argümanlar:"),
    (r"^options:$", "seçenekler:"),
    (r"show this help message and exit", "bu yardımı göster"),
    (r"show program's version number and exit", "sürümü göster"),
    (r"^argument (.+?): ", r"\1: "),
    (r"the following arguments are required: ", "şu argümanlar gerekli: "),
    (r"unrecognized arguments: ", "tanınmayan argümanlar: "),
    (r"ambiguous option: (\S+) could match ", r"belirsiz seçenek: \1, şunlara uyuyor: "),
    (r"expected one argument", "bir değer bekliyor"),
    (r"invalid choice: (.+?) \(choose from (.+)\)", r"geçersiz seçim: \1 (seçenekler: \2)"),
    (r"ignored explicit argument ", "değer almaz: "),
)


def translate_usage(text: str) -> str:
    for pattern, turkish in _WORDS:
        text = re.sub(pattern, turkish, text, flags=re.MULTILINE)
    return text


class TurkishParser(argparse.ArgumentParser):
    def __init__(self, *arguments: Any, **keywords: Any) -> None:
        super().__init__(*arguments, **keywords)
        # 3.14 başlıkları renklendiriyor, o zaman yazılar eşleşmez.
        self.color = False

    def format_usage(self) -> str:
        return translate_usage(super().format_usage())

    def format_help(self) -> str:
        return translate_usage(super().format_help())

    def error(self, message: str) -> NoReturn:
        self.print_usage(sys.stderr)
        self.exit(2, f"{self.prog}: hata: {translate_usage(message)}\n")
