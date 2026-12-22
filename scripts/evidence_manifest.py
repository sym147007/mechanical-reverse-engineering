#!/usr/bin/env python3
"""Snapshot and verify file identity within a local evidence directory."""

import argparse
import hashlib
import json
import os
import re
import stat
import sys
import tempfile
from pathlib import Path, PurePosixPath


def fingerprint(path):
    before = path.stat()
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    after = path.stat()
    if (before.st_size, before.st_mtime_ns) != (after.st_size, after.st_mtime_ns):
        raise ValueError(f"File changed while being read: {path.name}")
    return {"bytes": after.st_size, "sha256": digest.hexdigest()}


def is_link(path):
    # Reparse points include Windows junctions on Python versions before 3.12.
    try:
        attributes = getattr(path.lstat(), "st_file_attributes", 0)
    except FileNotFoundError:
        return False
    return path.is_symlink() or bool(attributes & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0))


def manifest_path(root, name):
    relative = PurePosixPath(name)
    if (
        not name
        or not relative.parts
        or "\\" in name
        or ":" in name
        or relative.is_absolute()
        or name != relative.as_posix()
        or any(part in (".", "..") for part in relative.parts)
    ):
        raise ValueError("Manifest path must be a normalized relative POSIX path inside root")
    target = root.joinpath(*relative.parts)
    for path in (target, *target.parents):
        if path == root:
            break
        if is_link(path):
            raise ValueError(f"Linked manifest path is unsupported: {name}")
    target.resolve().relative_to(root)
    return target


def scan_error(error):
    raise error


def scan(root, excluded):
    entries = {}
    for directory, dirs, files in os.walk(root, followlinks=False, onerror=scan_error):
        for name in sorted(dirs + files):
            path = Path(directory) / name
            if is_link(path):
                raise ValueError(f"Linked path is unsupported: {path.relative_to(root)}")
            if path.is_dir():
                continue
            if path == excluded:
                continue
            if not path.is_file():
                raise ValueError(f"Unsupported evidence entry: {path.relative_to(root)}")
            entries[path.relative_to(root).as_posix()] = fingerprint(path)
    return dict(sorted(entries.items()))


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"Duplicate JSON key: {key}")
        result[key] = value
    return result


def load_manifest(path, root):
    data = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique_object)
    if not isinstance(data, dict) or type(data.get("schema_version")) is not int:
        raise ValueError("Invalid manifest schema")
    if data["schema_version"] != 1 or data.get("kind") != "file-identity-snapshot":
        raise ValueError("Unsupported manifest schema or kind")
    entries = data.get("files")
    if not isinstance(entries, dict):
        raise ValueError("Manifest files must be an object")
    for name, entry in entries.items():
        target = manifest_path(root, name)
        if target == path:
            raise ValueError("Manifest cannot list itself")
        if not isinstance(entry, dict):
            raise ValueError(f"Invalid file entry: {name}")
        if type(entry.get("bytes")) is not int or entry["bytes"] < 0:
            raise ValueError(f"Invalid file size: {name}")
        if not isinstance(entry.get("sha256"), str) or not re.fullmatch(
            r"[0-9a-f]{64}", entry["sha256"]
        ):
            raise ValueError(f"Invalid SHA-256: {name}")
    return entries


def snapshot(root, path, replace):
    if path.exists() and not replace:
        raise ValueError("Manifest exists. Preserve its baseline or explicitly use --replace")
    entries = scan(root, path)
    data = {"schema_version": 1, "kind": "file-identity-snapshot", "files": entries}
    temporary_path = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w", encoding="utf-8", newline="\n", dir=path.parent, delete=False
        ) as stream:
            temporary_path = Path(stream.name)
            json.dump(data, stream, ensure_ascii=False, indent=2)
            stream.write("\n")
        if replace:
            os.replace(temporary_path, path)
        else:
            # Hard-link creation fails if another writer creates this baseline first.
            os.link(temporary_path, path)
        return {"status": "snapshot-created", "file_count": len(entries)}
    finally:
        if temporary_path and temporary_path.exists():
            temporary_path.unlink()


def verify(root, path):
    expected = load_manifest(path, root)
    actual = scan(root, path)
    missing = sorted(set(expected) - set(actual))
    added = sorted(set(actual) - set(expected))
    changed = sorted(
        name for name in set(expected) & set(actual) if expected[name] != actual[name]
    )
    matched = not (missing or added or changed)
    return {
        "status": "identity-consistent" if matched else "identity-mismatch",
        "file_count": len(actual),
        "missing": missing,
        "added": added,
        "changed": changed,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    subparsers = parser.add_subparsers(dest="command", required=True)
    for command in ("snapshot", "verify"):
        subparser = subparsers.add_parser(command)
        subparser.add_argument("--root", type=Path, required=True)
        subparser.add_argument("--manifest", required=True)
        if command == "snapshot":
            subparser.add_argument("--replace", action="store_true")
    args = parser.parse_args()
    try:
        root = args.root.resolve(strict=True)
        if not root.is_dir():
            raise ValueError("Root must be an existing directory")
        path = manifest_path(root, args.manifest)
        if args.command == "snapshot":
            result = snapshot(root, path, args.replace)
        else:
            result = verify(root, path)
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 2 if result["status"] == "identity-mismatch" else 0
    except (OSError, ValueError) as error:
        print(json.dumps({"status": "error", "detail": str(error)}, ensure_ascii=False))
        return 2


if __name__ == "__main__":
    sys.exit(main())
