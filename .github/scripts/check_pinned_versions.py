# ABOUTME: Compares the tool versions pinned in workflows and pre-commit configs with the latest releases
# ABOUTME: Prints a Markdown report of the outdated ones, or nothing when all are current

import json
import re
import subprocess
import urllib.request
from collections.abc import Callable
from pathlib import Path

GITHUB = "https://github.com"
VERSION = r"\d+(?:\.\d+)+"

# A pin is (kind, name, version). Names of kind "git" are repository URLs.
Pin = tuple[str, str, str]

PYTHON_TOOL = re.compile(
    rf"(?<![\w./-])([A-Za-z][\w.-]*)(?:\[[\w,-]+\])?(?:==|@)({VERSION})(?:\.post\d+)?(?![\w.])"
)
GITLEAKS = re.compile(rf"gitleaks-version: *['\"]?({VERSION})")
ACTION = re.compile(
    rf"uses: *([\w.-]+/[\w.-]+)[^@\s]*@[0-9a-f]{{40}} +# *v?({VERSION})"
)
HOOK_REPO = re.compile(
    rf"^ *- repo: *(https://\S+)\n+ *rev: *['\"]?v?({VERSION})", re.MULTILINE
)


def pinned_files(root: Path) -> list[Path]:
    """Return the workflows and pre-commit configs of the repository and its templates."""
    patterns = [".github/workflows/*.yml", ".pre-commit-config.yaml"]
    return sorted(
        path
        for prefix in ["", "*-project/"]
        for pattern in patterns
        for path in root.glob(prefix + pattern)
    )


def find_pins(root: Path) -> dict[Pin, list[str]]:
    """Return each pinned version with the files that use it."""
    pins: dict[Pin, list[str]] = {}
    for path in pinned_files(root):
        lines = path.read_text().splitlines()
        text = "\n".join(line for line in lines if not line.lstrip().startswith("#"))
        found = [("pypi", *match) for match in PYTHON_TOOL.findall(text)]
        found += [
            ("git", f"{GITHUB}/gitleaks/gitleaks", version)
            for version in GITLEAKS.findall(text)
        ]
        found += [
            ("git", f"{GITHUB}/{repository}", version)
            for repository, version in ACTION.findall(text)
        ]
        found += [("git", *match) for match in HOOK_REPO.findall(text)]
        for pin in dict.fromkeys(found):
            pins.setdefault(pin, []).append(str(path.relative_to(root)))
    return pins


def version_key(version: str) -> tuple[int, ...]:
    """Return a version as numbers, without trailing zeros, for comparison."""
    numbers = [int(number) for number in version.split(".")]
    while numbers and numbers[-1] == 0:
        numbers.pop()
    return tuple(numbers)


def newest_tag(listing: str) -> str:
    """Return the highest release version in the output of `git ls-remote --tags`."""
    versions = re.findall(rf"refs/tags/v?({VERSION})$", listing, re.MULTILINE)
    if not versions:
        raise ValueError("No version tag found")
    return max(versions, key=version_key)


def latest_version(kind: str, name: str) -> str:
    """Look up the latest release on PyPI or among a repository's tags."""
    if kind == "git":
        command = ["git", "ls-remote", "--tags", "--refs", name]
        listing = subprocess.run(
            command, capture_output=True, text=True, check=True, timeout=60
        )
        return newest_tag(listing.stdout)
    with urllib.request.urlopen(
        f"https://pypi.org/pypi/{name}/json", timeout=60
    ) as response:
        version = json.load(response)["info"]["version"]
    release = re.fullmatch(rf"({VERSION})(?:\.post\d+)?", version)
    if not release:
        raise ValueError(f"Unexpected version of {name}: {version!r}")
    return release.group(1)


def report(root: Path, latest: Callable[[str, str], str]) -> str:
    """Return a Markdown report of the outdated pins, or an empty string."""
    pins = find_pins(root)
    if not pins:
        raise ValueError("No pinned versions found")
    newest = {(kind, name): latest(kind, name) for kind, name, _ in pins}
    rows = []
    for (kind, name, version), files in sorted(pins.items()):
        available = newest[kind, name]
        if version_key(version) < version_key(available):
            label = name.removeprefix(f"{GITHUB}/")
            places = ", ".join(f"`{file}`" for file in files)
            rows.append(f"| `{label}` | {version} | {available} | {places} |")
    if not rows:
        return ""
    return "\n".join(
        [
            "These pinned versions are behind the latest release:",
            "",
            "| Tool | Pinned | Latest | Used in |",
            "|---|---|---|---|",
            *rows,
            "",
            "Read the release notes, update the versions in a pull request and let the",
            "template tests run. For an action, change the commit as well as the comment.",
            "",
            "`check-pinned-versions.yml` updates this issue once a month while it is open, and",
            "closes it when all versions are current.",
        ]
    )


if __name__ == "__main__":
    text = report(Path(__file__).resolve().parents[2], latest_version)
    if text:
        print(text)
