#!/usr/bin/env python3
"""Fail a pull request to Isct-Data that changes anything but data.

Isct-Data owns only its data, listed in `ops/data-paths.txt`; its code, contracts, schemas,
documents and CI come from isct-data-ops, which the NAS mirrors onto main. A change to those must
be made in isct-data-ops, or the mirror and the NAS would run without it (see README). The list is
read from the base branch, so a pull request cannot widen it for itself.

Standard library and git only.
"""
import argparse
import subprocess
import sys

LIST = "ops/data-paths.txt"


def data_paths(text):
    """The data paths a list names: a line ending in / is a directory, any other line one file."""
    return [line.strip() for line in text.splitlines() if line.strip() and not line.lstrip().startswith("#")]


def outside(names, paths):
    """The changed paths that are not data."""
    return [name for name in names
            if not any(name == path or (path.endswith("/") and name.startswith(path)) for path in paths)]


def git(*args):
    return subprocess.run(["git", *args], check=True, capture_output=True, text=True).stdout


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base", help="the base branch ref, e.g. origin/main")
    args = parser.parse_args()
    paths = data_paths(git("show", f"{args.base}:{LIST}"))
    names = git("diff", "--name-only", "--no-renames", f"{args.base}...HEAD").split("\n")
    offending = outside([name for name in names if name], paths)
    if offending:
        print("This pull request changes paths isct-data-ops maintains (README: 更新の受け付け). "
              "Make these changes in isct-data-ops; only data can change here:", file=sys.stderr)
        print("\n".join(f"  {name}" for name in offending), file=sys.stderr)
        return 1
    print(f"Only data paths changed ({len([name for name in names if name])} files).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
