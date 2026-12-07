#!/usr/bin/env python3
"""Refresh only the generated public-project table in the profile README."""
from __future__ import annotations

import html
import json
import sys
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import quote
from urllib.request import Request, urlopen

PROJECTS = (
    ("AI Server Agent", "ach1992/ai-server-agent", "MCP-powered Linux operations, development and diagnostics."),
    ("WP AI Bridge", "AChWorks/wp-ai-bridge", "Connect ChatGPT to WordPress through OAuth, MCP and native Abilities."),
    ("MCP Gateway", "AChWorks/mcp-gateway", "Self-hosted access and operations gateway for MCP clients."),
    ("WP Native Builder", "AChWorks/wp-native-builder", "WordPress-native site design and implementation Skill."),
    ("Simple Tun Link", "ach1992/simple-tun-link", "Extensible point-to-point L3 tunnel links for Linux."),
    ("Telyx", "AChWorks/telyx", "Telegram management, testing and automation."),
)
BEGIN = "<!-- PROJECTS:START -->"
END = "<!-- PROJECTS:END -->"
ROOT = Path(__file__).resolve().parent.parent


def api(path: str, *, missing_ok: bool = False):
    request = Request(
        "https://api.github.com/" + path,
        headers={"Accept": "application/vnd.github+json", "User-Agent": "ach-profile-refresh"},
    )
    try:
        with urlopen(request, timeout=20) as response:
            return json.load(response)
    except HTTPError as exc:
        if missing_ok and exc.code == 404:
            return None
        raise


def escape_label(text: str) -> str:
    # Encode untrusted display labels rather than allowing Markdown/HTML syntax.
    return "".join(f"&#{ord(c)};" if c in "&<>[]()|`*_~!\\\r\n" else html.escape(c) for c in text)


def build_table(fetch=api) -> str:
    rows = ["| Project / latest full release | Focus |", "| :--- | :--- |"]
    for name, repo, description in PROJECTS:
        url = f"https://github.com/{repo}"
        info = fetch(f"repos/{repo}")
        if info.get("private") is not False or info.get("full_name", "").lower() != repo.lower():
            raise ValueError(f"Unexpected or nonpublic repository: {repo}")
        count = info.get("stargazers_count")
        if type(count) is not int or count < 0:
            raise ValueError(f"Invalid star count for {repo}")
        stars = str(count)
        data = fetch(f"repos/{repo}/releases/latest", missing_ok=True)
        if data is None:
            release = f"[No full release]({url}/releases)"
        else:
            tag = data.get("tag_name")
            if data.get("draft") is not False or data.get("prerelease") is not False or not isinstance(tag, str) or not tag:
                raise ValueError(f"Invalid full release data for {repo}")
            release = f"[{escape_label(tag)}]({url}/releases/tag/{quote(tag, safe='')})"
        rows.append(f"| **[{name}]({url})**<br><sub>{release} · ★ {stars}</sub> | {description} |")
    return "\n".join(rows)


def replace_table(readme: str, table: str) -> str:
    if readme.count(BEGIN) != 1 or readme.count(END) != 1:
        raise ValueError("Expected exactly one pair of project-table markers")
    left, remainder = readme.split(BEGIN)
    if END not in remainder:
        raise ValueError("Project-table markers are in the wrong order")
    _, right = remainder.split(END)
    return left + BEGIN + "\n\n" + table + "\n\n" + END + right


def main():
    path = ROOT / "README.md"
    try:
        original = path.read_text(encoding="utf-8")
        updated = replace_table(original, build_table())
        if updated != original:
            path.write_text(updated, encoding="utf-8")
            print("Updated public-project table")
        else:
            print("Public-project table is unchanged")
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
        print(f"Profile refresh failed; existing snapshot retained: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
