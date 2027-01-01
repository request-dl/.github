#!/usr/bin/env python3
"""Keeps only the module's own symbols in its graphs.

With `@_exported import X` the compiler puts the symbols of X in the graph of the module that
re-exports it, and its page becomes a copy of the documentation of X.

Usage: filter_symbol_graphs.py <graphs directory> <Module>
"""

import json
import pathlib
import sys


def main():
    directory, module = sys.argv[1:3]
    sources = f"/Sources/{module}/"

    for path in pathlib.Path(directory).glob("*.symbols.json"):
        graph = json.loads(path.read_text(encoding="utf-8"))

        def owned(symbol):
            location = symbol.get("location")
            # Synthesized members have no location; their identifier names the module.
            if location is None:
                return module in symbol["identifier"]["precise"]
            return sources in location["uri"]

        graph["symbols"] = [symbol for symbol in graph["symbols"] if owned(symbol)]
        path.write_text(json.dumps(graph), encoding="utf-8")


if __name__ == "__main__":
    main()
