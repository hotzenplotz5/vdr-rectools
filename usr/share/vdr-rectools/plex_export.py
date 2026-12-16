#!/usr/bin/env python3
"""Optional external media export and explicit cleanup of legacy rectools aliases."""
import argparse
import json
import os
from pathlib import Path
import re
import stat
import sys


def within(path, root):
    return path == root or root in path.parents


def video_root(value):
    root = Path(value).resolve(strict=True)
    if not root.is_dir():
        raise ValueError("VIDEO_DIR is not a directory")
    return root


def export_root(value, root, configured_video):
    if not value or not Path(value).is_absolute():
        raise ValueError("PLEX_EXPORT_DIR must be an existing absolute directory")
    lexical = Path(os.path.abspath(value))
    real = lexical.resolve(strict=True)
    video_lexical = Path(os.path.abspath(configured_video))
    for candidate in (lexical, real):
        for video in (root, video_lexical):
            if within(candidate, video) or within(video, candidate):
                raise ValueError("Plex export and VIDEO_DIR must be disjoint")
    if not real.is_dir():
        raise ValueError("PLEX_EXPORT_DIR is not a directory")
    return real


def ensure_export_directory(root, relative, create=True):
    current = root
    for part in relative.parts:
        current = current / part
        if create:
            try:
                current.mkdir()
            except FileExistsError:
                pass
        elif not current.exists() and not current.is_symlink():
            return None
        # Do not follow redirected child directories.
        if current.is_symlink() or not current.is_dir():
            raise ValueError(f"Unsafe export directory: {current}")
    return current


def safe_link(source, destination):
    try:
        destination.symlink_to(str(source))
    except FileExistsError:
        if destination.is_symlink() and os.readlink(destination) == str(source):
            return
        raise ValueError(f"Export name already occupied: {destination}")


def export_recording(video, export, recording, title):
    root = video_root(video)
    out = export_root(export, root, video)
    rec = Path(recording).resolve(strict=True)
    if not within(rec, root) or rec == root or not rec.is_dir() or rec.suffix != ".rec":
        raise ValueError("Recording must be a .rec directory inside VIDEO_DIR")
    if not title or title in (".", "..") or "/" in title or "\x00" in title:
        raise ValueError("Invalid export title")
    # Never offer the first segment of a multi-segment recording as a full movie.
    segments = sorted(p.name for p in rec.iterdir() if re.fullmatch(r"[0-9]{5}\.ts", p.name))
    aliases = (
        ("00001.ts", title + ".ts"),
        ("00001.srt", title + ".srt"),
        (title + ".nfo", title + ".nfo"),
        ("poster.jpg", "poster.jpg"),
        ("fanart.jpg", "fanart.jpg"),
    )
    if segments != ["00001.ts"] or not (rec / "00001.ts").is_file():
        # A previously exported recording can grow to multiple segments.
        # Withdraw only our exact aliases; do not create an export directory.
        target = ensure_export_directory(out, rec.relative_to(root), create=False)
        if target is not None:
            for source_name, alias_name in aliases:
                destination = target / alias_name
                if destination.is_symlink() and os.readlink(destination) == str(rec / source_name):
                    destination.unlink()
        print(f"PLEX_EXPORT_SKIPPED {rec}: requires a single TS segment")
        return
    target = ensure_export_directory(out, rec.relative_to(root))
    for source_name, alias_name in aliases:
        source, destination = rec / source_name, target / alias_name
        if source.is_file():
            safe_link(source, destination)
        elif source_name != "00001.ts" and destination.is_symlink():
            # Only remove the exact export link we would have generated.
            if os.readlink(destination) == str(source) and not source.exists():
                destination.unlink()
    print(f"PLEX_EXPORT_OK {target}")


def walk_error(exc):
    raise exc


def snapshot(path):
    entry = path.lstat()
    if not stat.S_ISLNK(entry.st_mode):
        return None
    return (entry.st_dev, entry.st_ino, os.readlink(path))


def link_target_path(link, target):
    absolute = Path(os.path.abspath(link.parent / target))
    # Resolve parent aliases but not the final path component.
    return absolute.parent.resolve() / absolute.name


def is_legacy(path, target):
    ext = path.suffix
    if ext not in (".ts", ".srt") or re.fullmatch(r"[0-9]{5}", path.stem):
        return False
    if target not in ("00001" + ext, "./00001" + ext):
        return False
    if not (path.parent / "00001.ts").is_file():
        return False
    original = path.parent / ("00001" + ext)
    if original.is_file():
        return True
    # A missing optional subtitle is removable, but a broken canonical
    # symlink or a non-regular canonical entry needs manual attention.
    return ext == ".srt" and not original.exists() and not original.is_symlink()


def cleanup_plan(root):
    candidates = []
    referenced = set()
    for folder, dirs, names in os.walk(root, followlinks=False, onerror=walk_error):
        directory = Path(folder)
        in_recording = directory.suffix == ".rec"
        entries = [directory / name for name in dirs + names]
        if in_recording or directory.suffix == ".del":
            dirs[:] = []
        for path in entries:
            state = snapshot(path)
            if state is None:
                continue
            referenced.add(link_target_path(path, state[2]))
            if in_recording and is_legacy(path, state[2]):
                candidates.append((path, state))
    return [(path, state) for path, state in candidates if path not in referenced]


def cleanup(video, apply, backup):
    root = video_root(video)
    if apply != bool(backup):
        raise ValueError("--apply requires --backup FILE; preview takes neither")
    plan = cleanup_plan(root)
    for path, state in plan:
        print(f"PLEX_LEGACY {path} -> {state[2]}")
    if not apply:
        print(f"PLEX_CLEANUP_PREVIEW {len(plan)}")
        return
    manifest = Path(backup).absolute()
    parent = manifest.parent.resolve(strict=True)
    manifest = parent / manifest.name
    if within(manifest, root) or within(manifest, Path(os.path.abspath(video))):
        raise ValueError("Backup manifest must be outside VIDEO_DIR")
    # Create an exclusive, durable manifest before removing a single link.
    fd = os.open(manifest, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as handle:
        json.dump({"video_dir": str(root), "links": [
            {"path": str(path.relative_to(root)), "target": state[2]}
            for path, state in plan
        ]}, handle, indent=2, ensure_ascii=True)
        handle.write("\n")
        handle.flush()
        os.fsync(handle.fileno())
    dir_fd = os.open(parent, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(dir_fd)
    finally:
        os.close(dir_fd)
    removed = 0
    for path, state in plan:
        # Revalidate the exact entry and the canonical target before unlinking.
        if path.parent.resolve(strict=True) != path.parent or snapshot(path) != state or not is_legacy(path, state[2]):
            raise ValueError(f"Recording changed during cleanup: {path}; backup: {manifest}")
        path.unlink()
        removed += 1
    print(f"PLEX_CLEANUP_REMOVED {removed}; backup: {manifest}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    export = commands.add_parser("export")
    for arg in ("video", "export_dir", "recording", "title"):
        export.add_argument(arg)
    clean = commands.add_parser("cleanup")
    clean.add_argument("video")
    clean.add_argument("--apply", action="store_true")
    clean.add_argument("--backup")
    args = parser.parse_args()
    try:
        if args.command == "export":
            export_recording(args.video, args.export_dir, args.recording, args.title)
        else:
            cleanup(args.video, args.apply, args.backup)
    except (OSError, ValueError, RuntimeError) as exc:
        print(f"PLEX_ERROR: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
