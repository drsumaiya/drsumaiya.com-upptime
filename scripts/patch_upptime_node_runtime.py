#!/usr/bin/env python3
"""Keep Upptime-generated GitHub workflows on patched Node.js releases."""

from __future__ import annotations

import re
from pathlib import Path

FLOORS = {
    22: (22, 23, 4),
    24: (24, 22, 1),
    26: (26, 12, 1),
}

NODE_VERSION_LINE = re.compile(
    r"^(?P<prefix>\s*node-version:\s*)(?P<quote>['\"]?)(?P<version>[^\s'\"]+)"
    r"(?P=quote)(?P<suffix>\s*(?:#.*)?)$",
    re.MULTILINE,
)


def _version_parts(value: str) -> tuple[int, int, int]:
    value = value.removeprefix("v")
    parts = value.split(".")
    if not parts or not parts[0].isdigit():
        raise ValueError(f"Unsupported node-version value: {value!r}")

    numbers = [int(parts[0])]
    for part in parts[1:3]:
        numbers.append(int(part) if part.isdigit() else 0)
    numbers.extend([0] * (3 - len(numbers)))
    return numbers[0], numbers[1], numbers[2]


def _required_floor(value: str) -> str | None:
    major, minor, patch = _version_parts(value)

    if major <= 20:
        return "22.23.4"
    if major in (21, 23):
        return "24.22.1"
    if major == 25:
        return "26.12.1"
    if major not in FLOORS:
        raise ValueError(f"Unsupported Node.js major version in workflow: {value!r}")

    floor = FLOORS[major]
    if (major, minor, patch) < floor:
        return ".".join(str(part) for part in floor)
    return None


def patch_workflow_text(text: str) -> tuple[str, int]:
    """Upgrade explicit setup-node pins below the requested security floors."""
    changes = 0

    def replace(match: re.Match[str]) -> str:
        nonlocal changes
        floor = _required_floor(match.group("version"))
        if floor is None:
            return match.group(0)
        changes += 1
        return f'{match.group("prefix")}"{floor}"{match.group("suffix")}'

    return NODE_VERSION_LINE.sub(replace, text), changes


def main() -> int:
    workflow_dir = Path(".github/workflows")
    changed_files: list[str] = []

    for path in sorted((*workflow_dir.glob("*.yml"), *workflow_dir.glob("*.yaml"))):
        original = path.read_text(encoding="utf-8")
        updated, _ = patch_workflow_text(original)
        if updated != original:
            path.write_text(updated, encoding="utf-8", newline="")
            changed_files.append(path.name)

    if changed_files:
        print("Pinned patched Node.js versions in: " + ", ".join(changed_files))
    else:
        print("No generated workflow runtime changes required.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
