#!/usr/bin/env python3
"""Catches what `docc convert --warnings-as-errors` lets through.

Usage: check_docc_archive.py <archive.doccarchive> <Module> <catalog.docc>
"""

import json
import pathlib
import re
import sys

LEAK = re.compile(r"<doc:|\]\(doc:|``[A-Za-z_]")
LINK = re.compile(r"<doc:([^>\s]+)>")


def texts(node):
    """Every rendered text of a page."""
    if isinstance(node, dict):
        if node.get("type") == "text":
            yield node.get("text", "")
        for value in node.values():
            yield from texts(value)
    elif isinstance(node, list):
        for item in node:
            yield from texts(item)


def uncurated_articles(catalog):
    """Articles that no `## Topics` section links."""
    articles, linked = {}, set()
    for path in pathlib.Path(catalog).rglob("*.md"):
        text = path.read_text(encoding="utf-8")
        if not text.lstrip().startswith("# ``") and "@TechnologyRoot" not in text:
            articles[path.stem] = path
        in_topics = False
        for line in text.splitlines():
            if line.startswith("## "):
                in_topics = line.strip() == "## Topics"
            if in_topics:
                linked.update(target.split("/")[-1] for target in LINK.findall(line))
    return [path for stem, path in sorted(articles.items()) if stem not in linked]


def main():
    archive, module, catalog = sys.argv[1:4]
    docs = pathlib.Path(archive, "data", "documentation")
    root_path = docs / f"{module.lower()}.json"
    if not root_path.exists():
        print(f"{archive}: error: the main page of {module} was not generated")
        return 1

    errors = [f"{path}: error: article is not curated" for path in uncurated_articles(catalog)]

    for path in [root_path, *(docs / module.lower()).rglob("*.json")]:
        page = json.loads(path.read_text(encoding="utf-8"))
        role = page.get("metadata", {}).get("role")
        if path != root_path and role not in ("article", "collection"):
            continue
        for text in texts([page.get("abstract", []), page.get("primaryContentSections", [])]):
            if LEAK.search(text):
                errors.append(f"{path}: error: link syntax shows as text: {text.strip()[:80]!r}")

    root = json.loads(root_path.read_text(encoding="utf-8"))
    for section in root.get("topicSections", []):
        # DocC always lists the extended modules by itself.
        if not section.get("generated") or section.get("title") == "Extended Modules":
            continue
        for ref in section.get("identifiers", []):
            title = root.get("references", {}).get(ref, {}).get("title", ref)
            errors.append(f"{archive}: error: not curated in any Topics section: {title}")

    for error in sorted(set(errors)):
        print(error)
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
