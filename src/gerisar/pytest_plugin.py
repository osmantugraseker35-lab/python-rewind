"""``pytest --gerisar``: kalan her testin kaydını bırakır."""

import re
from collections.abc import Generator
from pathlib import Path
from typing import Any

import pytest

from .session import Session

SESSION = pytest.StashKey[Session]()
SAVED = pytest.StashKey[list[Path]]()


def pytest_addoption(parser: pytest.Parser) -> None:
    group = parser.getgroup("gerisar")
    group.addoption(
        "--gerisar",
        nargs="?",
        const="gerisar-kayit",
        metavar="FOLDER",
        help="record failing tests and write the HTML files to this folder (gerisar-kayit)",
    )
    group.addoption(
        "--gerisar-steps",
        "--gerisar-adim",
        type=int,
        default=200_000,
        metavar="NUMBER",
        help="number of last steps to keep per test",
    )
    group.addoption("--gerisar-lang", choices=("en", "tr"), default="en", help="language of the recordings (en)")


def pytest_configure(config: pytest.Config) -> None:
    config.stash[SAVED] = []


@pytest.hookimpl(wrapper=True)
def pytest_runtest_call(item: pytest.Item) -> Generator[None, object, object]:
    if item.config.getoption("--gerisar") is None:
        return (yield)
    session = item.stash[SESSION] = Session([item.config.rootpath], item.config.getoption("--gerisar-steps"))
    with session:
        return (yield)


@pytest.hookimpl(wrapper=True)
def pytest_runtest_makereport(item: pytest.Item, call: Any) -> Generator[None, pytest.TestReport, pytest.TestReport]:
    report = yield
    session = item.stash.get(SESSION, None)
    if call.when == "call" and session is not None:
        del item.stash[SESSION]
        if report.failed and len(session):
            name = re.sub(r"[^\w.\-\[\]]+", "-", item.nodeid.replace("::", "-").replace("/", "-"))[:150]
            path = item.config.rootpath / item.config.getoption("--gerisar") / f"{name}.html"
            session.save(path, item.nodeid, item.config.getoption("--gerisar-lang"))
            report.sections.append(("gerisar", str(path)))
    return report
