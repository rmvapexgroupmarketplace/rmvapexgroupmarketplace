#!/usr/bin/env python3
"""Generate RMV APEX GROUP's central tools.json from annotated HTML files.

Tool HTML files are discovered recursively under ./tools/. Add metadata to each
file's <head> using the rmv-tool-* names documented in the repository README.
Existing registry entries outside ./tools/ are preserved for backwards
compatibility (for example, a legacy tool currently stored in the repository
root). Existing IDs are retained when a tool's path remains unchanged.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import datetime, timezone
from html.parser import HTMLParser
from pathlib import Path
from typing import Any

CACHE_STATUSES = {
    "published",
    "beta",
    "coming-soon",
    "maintenance",
    "archived",
}
ID_PATTERN = re.compile(r"^RMV-TOOL-(\d+)$", re.IGNORECASE)
MANAGED_PREFIX = "../tools/"


class ToolMetadataParser(HTMLParser):
    """Read metadata tags without executing or rendering the HTML document."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.metadata: dict[str, str] = {}
        self.title_parts: list[str] = []
        self.in_title = False

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        values = {key.lower(): (value or "").strip() for key, value in attrs}
        if tag.lower() == "meta":
            name = values.get("name", "").lower()
            content = values.get("content", "").strip()
            if name.startswith("rmv-tool-") and content:
                self.metadata[name] = content
        elif tag.lower() == "title":
            self.in_title = True

    def handle_endtag(self, tag: str) -> None:
        if tag.lower() == "title":
            self.in_title = False

    def handle_data(self, data: str) -> None:
        if self.in_title and data.strip():
            self.title_parts.append(data.strip())


def read_metadata(path: Path) -> dict[str, str]:
    parser = ToolMetadataParser()
    try:
        parser.feed(path.read_text(encoding="utf-8-sig"))
    except UnicodeDecodeError as exc:
        raise ValueError(f"{path}: HTML must be UTF-8 encoded ({exc})") from exc
    metadata = dict(parser.metadata)
    if not metadata.get("rmv-tool-name") and parser.title_parts:
        metadata["rmv-tool-name"] = " ".join(parser.title_parts)
    return metadata


def normalise_keywords(value: str) -> list[str]:
    seen: set[str] = set()
    result: list[str] = []
    for item in value.split(","):
        keyword = item.strip()
        key = keyword.casefold()
        if keyword and key not in seen:
            seen.add(key)
            result.append(keyword)
    return result


def load_registry(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {"categories": [], "statuses": sorted(CACHE_STATUSES), "tools": []}
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except (json.JSONDecodeError, UnicodeDecodeError) as exc:
        raise ValueError(f"Cannot read existing registry {path}: {exc}") from exc
    if not isinstance(data, dict) or not isinstance(data.get("tools"), list):
        raise ValueError("Existing tools.json must be an object containing a 'tools' array.")
    return data


def relative_registry_path(repo_root: Path, html_path: Path) -> str:
    # Registry paths are resolved by the existing portal relative to
    # central-portal/index.html, so ../tools/... is the correct form.
    relative_to_root = html_path.resolve().relative_to(repo_root.resolve()).as_posix()
    return "../" + relative_to_root


def build_registry(repo_root: Path) -> dict[str, Any]:
    tools_dir = repo_root / "tools"
    registry_path = repo_root / "central-portal" / "tools.json"
    if not tools_dir.is_dir():
        raise ValueError("The tools/ folder does not exist. Create it before publishing tools.")
    if not registry_path.parent.is_dir():
        raise ValueError("The central-portal/ folder does not exist.")

    existing = load_registry(registry_path)
    old_tools = existing["tools"]

    old_by_path: dict[str, dict[str, Any]] = {}
    preserved: list[dict[str, Any]] = []
    used_ids: dict[str, str] = {}
    max_numeric_id = 0

    for item in old_tools:
        if not isinstance(item, dict):
            raise ValueError("Every existing registry entry must be a JSON object.")
        item_id = str(item.get("id", "")).strip()
        item_path = str(item.get("path", "")).strip()
        if item_id:
            folded_id = item_id.casefold()
            if folded_id in used_ids:
                raise ValueError(f"Duplicate existing tool ID: {item_id}")
            used_ids[folded_id] = item_path
        match = ID_PATTERN.match(item_id)
        if match:
            max_numeric_id = max(max_numeric_id, int(match.group(1)))
        if item_path.startswith(MANAGED_PREFIX):
            old_by_path[item_path] = item
        else:
            # Preserve legacy/root-level entries instead of silently deleting them.
            preserved.append(item)

    generated: list[dict[str, Any]] = []
    errors: list[str] = []
    discovered = sorted(
        (p for p in tools_dir.rglob("*.html") if p.is_file() and not p.is_symlink()),
        key=lambda p: p.as_posix().casefold(),
    )

    for html_path in discovered:
        try:
            meta = read_metadata(html_path)
        except ValueError as exc:
            errors.append(str(exc))
            continue

        # Only HTML files explicitly marked as RMV tools enter the catalogue.
        if not any(key.startswith("rmv-tool-") for key in meta):
            continue

        name = meta.get("rmv-tool-name", "").strip()
        category = meta.get("rmv-tool-category", "").strip()
        description = meta.get("rmv-tool-description", "").strip()
        if not name or not category or not description:
            errors.append(
                f"{html_path}: add rmv-tool-name, rmv-tool-category and rmv-tool-description metadata."
            )
            continue

        status = meta.get("rmv-tool-status", "published").strip().lower()
        if status not in CACHE_STATUSES:
            errors.append(
                f"{html_path}: unsupported status '{status}'. Allowed: {', '.join(sorted(CACHE_STATUSES))}."
            )
            continue

        registry_path_value = relative_registry_path(repo_root, html_path)
        old = old_by_path.get(registry_path_value, {})
        supplied_id = meta.get("rmv-tool-id", "").strip()
        tool_id = supplied_id or str(old.get("id", "")).strip()
        if not tool_id:
            max_numeric_id += 1
            tool_id = f"RMV-TOOL-{max_numeric_id:05d}"

        previous_owner = used_ids.get(tool_id.casefold())
        if previous_owner is not None and previous_owner != registry_path_value:
            errors.append(
                f"{html_path}: tool ID '{tool_id}' is already assigned to '{previous_owner}'."
            )
            continue
        used_ids[tool_id.casefold()] = registry_path_value

        record: dict[str, Any] = dict(old)
        record.update(
            {
                "id": tool_id,
                "name": name,
                "category": category,
                "status": status,
                "path": registry_path_value,
                "version": meta.get("rmv-tool-version", "1.0.0").strip() or "1.0.0",
                "description": description,
                "keywords": normalise_keywords(meta.get("rmv-tool-keywords", "")),
            }
        )

        # Keep the previous date if the public-facing data has not changed.
        comparison_fields = ("id", "name", "category", "status", "path", "version", "description", "keywords")
        unchanged = all(old.get(key) == record.get(key) for key in comparison_fields)
        record["updated"] = old.get("updated") if unchanged and old.get("updated") else datetime.now(timezone.utc).date().isoformat()
        generated.append(record)

    if errors:
        raise ValueError("Registry generation stopped; fix these issues first:\n- " + "\n- ".join(errors))

    generated_paths = {str(item.get("path", "")).strip() for item in generated}
    today = datetime.now(timezone.utc).date().isoformat()
    for old_path, old_record in old_by_path.items():
        if old_path not in generated_paths:
            # Do not silently erase a previously registered tool if its file is
            # removed or its RMV metadata is removed. Archive it without a link.
            archived = dict(old_record)
            if archived.get("status") != "archived":
                archived["status"] = "archived"
                archived["updated"] = today
            preserved.append(archived)

    all_tools = preserved + generated
    all_ids: set[str] = set()
    all_paths: set[str] = set()
    for item in all_tools:
        item_id = str(item.get("id", "")).strip().casefold()
        item_path = str(item.get("path", "")).strip().casefold()
        if item_id and item_id in all_ids:
            raise ValueError(f"Duplicate tool ID in final registry: {item.get('id')}")
        if item_path and item_path in all_paths:
            raise ValueError(f"Duplicate tool path in final registry: {item.get('path')}")
        if item_id:
            all_ids.add(item_id)
        if item_path:
            all_paths.add(item_path)

    old_categories = existing.get("categories", [])
    categories = {str(value).strip() for value in old_categories if str(value).strip()} if isinstance(old_categories, list) else set()
    categories.update(str(item.get("category", "")).strip() for item in all_tools if str(item.get("category", "")).strip())

    result = dict(existing)
    result["categories"] = sorted(categories, key=str.casefold)
    result["statuses"] = ["published", "beta", "coming-soon", "maintenance", "archived"]
    result["tools"] = all_tools
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path.cwd(), help="Repository root (default: current directory)")
    parser.add_argument("--check", action="store_true", help="Validate and report changes without writing tools.json")
    args = parser.parse_args()

    root = args.root.resolve()
    registry_path = root / "central-portal" / "tools.json"
    try:
        result = build_registry(root)
        rendered = json.dumps(result, ensure_ascii=False, indent=2) + "\n"
        if args.check:
            current = registry_path.read_text(encoding="utf-8-sig") if registry_path.exists() else ""
            if current != rendered:
                print("Registry validation passed; tools.json would be updated.")
            else:
                print("Registry is already up to date.")
        else:
            registry_path.write_text(rendered, encoding="utf-8")
            print(f"Updated {registry_path.relative_to(root)} with {len(result['tools'])} tool record(s).")
        return 0
    except (OSError, ValueError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
