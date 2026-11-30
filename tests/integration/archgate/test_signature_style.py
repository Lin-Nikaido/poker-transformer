# Copyright (c) 2026 YourIndependence. All rights reserved.
#
# This software is the confidential and proprietary information of
# YourIndependence. Unauthorized copying, distribution,
# modification, or use outside the organization is strictly prohibited.
#
# For internal use only.
# developer team.

import asyncio
import json
import shutil
import sys
from pathlib import Path

import pytest


GOOD = '''
def empty(): pass
def single(value: tuple[int, int]): pass
def variadic(*values): pass
class Example:
    def method(
        self,
        *,
        observer=None,
    ): pass
    def __init__(
        self,
        value,
    ): pass
    @classmethod
    def build(
        cls,
        value,
    ): pass
async def complex_default(
    first: dict[str, tuple[int, int]],
    /,
    second=lambda left, right: (left, right),
    *,
    third="comma, hash# parenthesis)",
    **kwargs,
): pass
def comments(
    first,  # comment with , ( ) * /
    *,  # another comment
    second=(
        1,
        2,
    ),
): pass
def nested(
    first,
    second,
):
    async def inner(
        first,
        second,
    ): pass
def starred(
    *values,
    **kwargs,
): pass
def final_separator(
    first,
    second,
    /,
): pass
def unicode_default(
    first="\u3042",
    second="\u3044",
): pass
def multiline_annotation(
    first: tuple[
        int,
        int,
    ],
    second="""multiple
lines with , ( ) #""",
): pass
text = "def fake(first, second): pass"
"""def fake_docstring(first, second): pass"""
'''

BAD = """
def inline(first, second): pass
async def grouped(
    self, *, observer=None
): pass
def missing_comma(
    first,
    second
): pass
def same_opening(first,
    second,
): pass
def same_closing(
    first,
    second,): pass
def same_separator(
    first, *,
    second,
): pass
def leading_separator(*,
    first,
    second,
): pass
def grouped_separator(
    *, first,
    second,
): pass
class Example:
    def __init__(self, value): pass
def variadic(*values, **kwargs): pass
def test_example(first, second): pass
def nested():
    def inner(first, second): pass
def positional(first, /, second): pass
"""


@pytest.mark.asyncio
async def test_archgate_signature_style(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    archgate = shutil.which("archgate")
    if archgate is None:
        pytest.skip("Archgate CLI is required for this integration test")
    repository = (await asyncio.to_thread(Path(__file__).resolve)).parents[3]
    adr_directory = tmp_path / ".archgate" / "adrs"
    await asyncio.to_thread(adr_directory.mkdir, parents=True)
    await asyncio.to_thread(
        (tmp_path / ".archgate" / "config.json").write_text,
        "{}",
        encoding="utf-8",
    )
    for suffix in ("md", "rules.ts"):
        filename = f"ARCH-008-keyword-only-arguments.{suffix}"
        await asyncio.to_thread(
            shutil.copyfile,
            repository / "docs" / "adrs" / filename,
            adr_directory / filename,
        )
    source_directory = tmp_path / "src" / "poker"
    await asyncio.to_thread(source_directory.mkdir, parents=True)
    await asyncio.to_thread(
        (source_directory / "good.py").write_text,
        GOOD,
        encoding="utf-8",
    )
    await asyncio.to_thread(
        (source_directory / "bad.py").write_text,
        BAD,
        encoding="utf-8",
    )
    monkeypatch.chdir(tmp_path)
    command = (
        ["cmd.exe", "/c", archgate] if sys.platform == "win32" else [archgate]
    )
    process = await asyncio.create_subprocess_exec(
        *command,
        "check",
        "--adr",
        "ARCH-008",
        "--output",
        "json",
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    stdout, stderr = await process.communicate()
    report = json.loads(stdout)
    assert report["ruleErrors"] == 0, stderr.decode()
    assert any(
        result["ruleId"] == "multiline-function-signatures"
        for result in report["results"]
    ), report
    result = next(
        result
        for result in report["results"]
        if result["ruleId"] == "multiline-function-signatures"
    )
    violations = result["violations"]
    assert result["totalViolations"] == 13
    assert all(
        item["file"].replace("\\", "/").endswith("bad.py")
        for item in violations
    )
    expected_lines = {
        index
        for index, line in enumerate(BAD.splitlines(), start=1)
        if line.lstrip().startswith(("def ", "async def "))
        and "def nested()" not in line
    }
    assert {item["line"] for item in violations} == expected_lines

    await asyncio.to_thread(
        (source_directory / "bad.py").write_text,
        GOOD,
        encoding="utf-8",
    )
    process = await asyncio.create_subprocess_exec(
        *command,
        "check",
        "--adr",
        "ARCH-008",
        "--output",
        "json",
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    stdout, stderr = await process.communicate()
    corrected_report = json.loads(stdout)
    assert corrected_report["ruleErrors"] == 0, stderr.decode()
    assert corrected_report["total"] == report["total"]
    assert not any(
        result["ruleId"] == "multiline-function-signatures"
        and result["status"] in ("fail", "error")
        for result in corrected_report["results"]
    ), corrected_report
