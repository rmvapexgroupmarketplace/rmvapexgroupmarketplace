#!/usr/bin/env python3
"""RMV APEX GROUP™ automatic digital-tools directory builder.

Expected repository layout:
  index.html
  build.py
  tools/
    your-tool-slug/
      tool.json
      index.html

Each tool.json may contain:
  {"name": "Tool name", "description": "What it does",
   "category": "Category", "icon": "🧰", "entry": "index.html"}

Only tools with an existing entry page are listed. No sample tools are created.
The generated website is written to dist/ for static hosting (e.g. Cloudflare Pages).
"""

from __future__ import annotations

import html
import json
import shutil
import sys
from pathlib import Path
from urllib.parse import quote

ROOT = Path(__file__).resolve().parent
TOOLS_DIR = ROOT / "tools"
DIST_DIR = ROOT / "dist"
INDEX_FILE = ROOT / "index.html"

# The homepage currently contains this coming-soon card. The builder replaces
# that card with the live directory when at least one valid tool is found.
PLACEHOLDER_START = '  <div class="card gold">\n   <h3>🛠️ Free tools are being prepared</h3>'
PLACEHOLDER_END = '  </div>\n  <div class="tool-note">The tool directory will be populated automatically after tools are published and deployed.</div>'


def read_tool(folder: Path) -> dict | None:
    metadata_file = folder / "tool.json"
    if not metadata_file.is_file():
        return None

    try:
        metadata = json.loads(metadata_file.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        print(f"WARNING: Skipping {folder.name}: invalid tool.json ({exc})", file=sys.stderr)
        return None

    if not isinstance(metadata, dict):
        print(f"WARNING: Skipping {folder.name}: tool.json must contain an object", file=sys.stderr)
        return None

    entry = str(metadata.get("entry", "index.html")).strip()
    entry_path = (folder / entry).resolve()
    try:
        entry_path.relative_to(folder.resolve())
    except ValueError:
        print(f"WARNING: Skipping {folder.name}: entry must stay inside its tool folder", file=sys.stderr)
        return None

    if not entry_path.is_file():
        print(f"INFO: Skipping {folder.name}: entry page not found ({entry})")
        return None

    name = str(metadata.get("name", folder.name.replace("-", " ").title())).strip()
    description = str(metadata.get("description", "A digital utility from RMV APEX GROUP™.")).strip()
    category = str(metadata.get("category", "Digital Tool")).strip()
    icon = str(metadata.get("icon", "🧰")).strip()

    return {
        "name": name,
        "description": description,
        "category": category,
        "icon": icon,
        "href": f"tools/{quote(folder.name)}/{quote(entry)}",
    }


def discover_tools() -> list[dict]:
    if not TOOLS_DIR.is_dir():
        return []
    found = []
    for folder in sorted(TOOLS_DIR.iterdir(), key=lambda p: p.name.casefold()):
        if folder.is_dir():
            item = read_tool(folder)
            if item:
                found.append(item)
    return found


def render_cards(tools: list[dict]) -> str:
    if not tools:
        return (
            '  <div class="card gold">\n'
            '   <h3>🛠️ Free tools are being prepared</h3>\n'
            '   <p>New browser-based utilities will appear here after they are tested and published. Please check back soon.</p>\n'
            '  </div>\n'
            '  <div class="tool-note">The tool directory will be populated automatically after tools are published and deployed.</div>'
        )

    cards = ['  <div class="tool-grid">']
    for tool in tools:
        name = html.escape(tool["name"])
        description = html.escape(tool["description"])
        category = html.escape(tool["category"])
        icon = html.escape(tool["icon"])
        href = html.escape(tool["href"], quote=True)
        cards.extend([
            '   <article class="tool-card">',
            f'    <div class="eyebrow">{category}</div>',
            f'    <h3>{icon} {name}</h3>',
            f'    <p>{description}</p>',
            f'    <a class="btn primary" href="{href}">Open tool ↗</a>',
            '   </article>',
        ])
    cards.append('  </div>')
    cards.append('  <div class="tool-note">Tools are listed automatically from published tool folders. New tools appear after a successful build and deployment.</div>')
    return "\n".join(cards)


def build() -> None:
    if not INDEX_FILE.is_file():
        raise SystemExit("ERROR: index.html was not found beside build.py.")

    source = INDEX_FILE.read_text(encoding="utf-8")
    start = source.find(PLACEHOLDER_START)
    if start < 0:
        raise SystemExit("ERROR: Could not find the expected Free Tools placeholder in index.html. No files were generated.")

    end = source.find(PLACEHOLDER_END, start)
    if end < 0:
        raise SystemExit("ERROR: Could not find the end of the Free Tools placeholder in index.html. No files were generated.")
    end += len(PLACEHOLDER_END)

    tools = discover_tools()
    updated = source[:start] + render_cards(tools) + source[end:]

    if DIST_DIR.exists():
        shutil.rmtree(DIST_DIR)
    DIST_DIR.mkdir(parents=True)
    (DIST_DIR / "index.html").write_text(updated, encoding="utf-8")

    if TOOLS_DIR.is_dir():
        shutil.copytree(TOOLS_DIR, DIST_DIR / "tools")

    print(f"Build complete: {len(tools)} published tool(s) discovered.")
    print(f"Website output: {DIST_DIR.relative_to(ROOT)}/index.html")
    if not tools:
        print("No tools were added; the homepage keeps its coming-soon message.")


if __name__ == "__main__":
    build()
