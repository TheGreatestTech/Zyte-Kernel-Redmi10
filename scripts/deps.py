#!/usr/bin/env python3
"""Print the dependency set of the current build as JSON.

The same set is stored in dependencies.json when a build is versioned, so it
can be compared with the state of the last build:

    root      the root implementation (BakaSU) version
    nomount   the NoMount version
    susfs     the SUSFS version
    kernel    the kernel commit that is being built
    patches   a fingerprint of the applied patch files

The patch set is a dependency too: editing a patch changes the kernel
without changing any of the versions above.
"""
import hashlib
import json
import os
import pathlib
import sys


def patches_fingerprint(root):
    """A short digest of the patch files that are actually applied."""
    patches = pathlib.Path(root) / "patches"
    if not patches.is_dir():
        return ""
    digest = hashlib.sha256()
    for f in sorted(patches.glob("*.selene.patch")):
        digest.update(f.name.encode())
        digest.update(b"\0")
        digest.update(f.read_bytes())
        digest.update(b"\0")
    return digest.hexdigest()[:16]


def current_deps(root=None):
    if root is None:
        root = os.environ.get("ZYTE_ROOT") or pathlib.Path(__file__).resolve().parent.parent
    deps = {
        "root": os.environ.get("ROOT_VERSION", ""),
        "nomount": os.environ.get("NOMOUNT_VERSION", ""),
        "susfs": os.environ.get("SUSFS_VERSION", ""),
        "kernel": os.environ.get("KERNEL_COMMIT", ""),
        "patches": patches_fingerprint(root),
    }
    return {k: v for k, v in deps.items() if v}


def main():
    argv = sys.argv[1:]
    if argv and argv[0] == "--compare":
        # Compare the current dependencies with a previous state and report
        # what changed. Exit code 0 means "identical", 1 means "changed".
        path = argv[1] if len(argv) > 1 else "dependencies.json"
        try:
            with open(path) as fh:
                previous = json.load(fh)
        except (OSError, ValueError):
            previous = {}
        current = current_deps()
        changed = sorted(k for k, v in current.items() if previous.get(k, "") != v)
        removed = sorted(k for k in previous if k not in current)
        if not changed and not removed:
            print("all dependencies are unchanged")
            return 0
        for key in changed:
            print(f"  {key}: {previous.get(key, '<none>')} -> {current[key]}")
        for key in removed:
            print(f"  {key}: {previous[key]} -> <gone>")
        return 1
    json.dump(current_deps(), sys.stdout, indent=2, sort_keys=True)
    sys.stdout.write("\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
