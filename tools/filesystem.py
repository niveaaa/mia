"""Filesystem tools constrained to configured user-selected roots."""

from __future__ import annotations

import fnmatch
import os
import shutil
import stat
import tempfile
from itertools import islice
from pathlib import Path

from config import ALLOWED_FILESYSTEM_ROOTS, MAX_COPY_BYTES, MAX_FILE_BYTES


def allowed_roots() -> list[Path]:
    roots = []
    for configured_root in ALLOWED_FILESYSTEM_ROOTS:
        root = Path(configured_root).expanduser().resolve()
        if root not in roots:
            roots.append(root)
    return roots


def resolve_user_path(value: str, *, must_exist: bool = False) -> Path:
    """Resolve a path and reject traversal or symlinks outside configured roots."""
    candidate = Path(value).expanduser()
    if not candidate.is_absolute():
        candidate = Path.home() / candidate
    resolved = candidate.resolve(strict=must_exist)
    roots = allowed_roots()
    if not any(resolved == root or root in resolved.parents for root in roots):
        raise ValueError("Path is outside MIA's configured filesystem roots.")
    return resolved


def _readable_file(path: Path) -> None:
    if not path.is_file():
        raise ValueError("Path is not a regular file.")
    if path.stat().st_size > MAX_FILE_BYTES:
        raise ValueError(f"File exceeds the configured {MAX_FILE_BYTES}-byte limit.")


def list_directory(path: str = "~") -> dict:
    directory = resolve_user_path(path, must_exist=True)
    if not directory.is_dir():
        return {"ok": False, "error": "Path is not a directory."}
    entries = []
    selected = list(islice(directory.iterdir(), 501))
    for item in sorted(selected[:500], key=lambda entry: entry.name.casefold()):
        item_type = "symlink" if item.is_symlink() else "directory" if item.is_dir() else "file" if item.is_file() else "other"
        entries.append({"name": item.name, "type": item_type})
    return {"ok": True, "path": str(directory), "entries": entries, "truncated": len(selected) > 500}


def search_files(root: str, pattern: str) -> dict:
    directory = resolve_user_path(root, must_exist=True)
    if not directory.is_dir():
        return {"ok": False, "error": "Search root is not a directory."}
    matches = []
    examined = 0
    for current, dirs, files in os.walk(directory, followlinks=False):
        dirs[:] = [name for name in dirs if not (Path(current) / name).is_symlink()]
        for name in files:
            examined += 1
            if examined > 100_000:
                return {"ok": True, "matches": matches, "truncated": True}
            if fnmatch.fnmatch(name.casefold(), pattern.casefold()):
                candidate = (Path(current) / name)
                try:
                    candidate.resolve(strict=True).relative_to(directory)
                except (OSError, ValueError):
                    continue
                matches.append(str(candidate))
                if len(matches) >= 500:
                    return {"ok": True, "matches": matches, "truncated": True}
    return {"ok": True, "matches": matches, "truncated": False}


def read_file(path: str) -> dict:
    file_path = resolve_user_path(path, must_exist=True)
    _readable_file(file_path)
    try:
        text = file_path.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        return {"ok": False, "error": "File is not UTF-8 text."}
    return {"ok": True, "path": str(file_path), "content": text}


def create_file(path: str, content: str) -> dict:
    file_path = resolve_user_path(path)
    if file_path.exists():
        return {"ok": False, "error": "File already exists; MIA will not overwrite it."}
    if len(content.encode("utf-8")) > MAX_FILE_BYTES:
        return {"ok": False, "error": f"Content exceeds the configured {MAX_FILE_BYTES}-byte limit."}
    if not file_path.parent.is_dir():
        return {"ok": False, "error": "Parent directory does not exist. Create it first."}
    try:
        with file_path.open("x", encoding="utf-8") as handle:
            handle.write(content)
    except FileExistsError:
        return {"ok": False, "error": "File already exists; MIA will not overwrite it."}
    return {"ok": True, "path": str(file_path)}


def edit_file(path: str, old_text: str, new_text: str) -> dict:
    file_path = resolve_user_path(path, must_exist=True)
    _readable_file(file_path)
    if file_path.stat().st_nlink > 1:
        return {"ok": False, "error": "Files with multiple hard links cannot be edited by MIA."}
    original = file_path.read_text(encoding="utf-8")
    count = original.count(old_text)
    if not old_text or count != 1:
        return {"ok": False, "error": "The old text must occur exactly once; file was not changed."}
    updated = original.replace(old_text, new_text, 1)
    if len(updated.encode("utf-8")) > MAX_FILE_BYTES:
        return {"ok": False, "error": f"Updated file exceeds the configured {MAX_FILE_BYTES}-byte limit."}
    mode = stat.S_IMODE(file_path.stat().st_mode)
    temporary_path = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w", encoding="utf-8", dir=file_path.parent, delete=False,
        ) as handle:
            temporary_path = Path(handle.name)
            handle.write(updated)
        os.chmod(temporary_path, mode)
        os.replace(temporary_path, file_path)
    finally:
        if temporary_path is not None:
            temporary_path.unlink(missing_ok=True)
    return {"ok": True, "path": str(file_path)}


def create_directory(path: str) -> dict:
    directory = resolve_user_path(path)
    try:
        directory.mkdir(parents=True, exist_ok=False)
    except FileExistsError:
        return {"ok": False, "error": "That file or directory already exists."}
    return {"ok": True, "path": str(directory)}


def _source_and_destination(source: str, destination: str) -> tuple[Path, Path]:
    source_path = resolve_user_path(source, must_exist=True)
    destination_path = resolve_user_path(destination)
    if destination_path.exists():
        raise ValueError("Destination already exists; MIA will not overwrite it.")
    if source_path.is_dir() and source_path in destination_path.parents:
        raise ValueError("A directory cannot be moved or copied into itself.")
    source_stat = source_path.stat()
    if not stat.S_ISREG(source_stat.st_mode):
        raise ValueError("Only regular files can be moved, copied, or renamed.")
    if source_stat.st_size > MAX_COPY_BYTES:
        raise ValueError(f"File exceeds the configured {MAX_COPY_BYTES}-byte copy limit.")
    if source_stat.st_nlink > 1:
        raise ValueError("Files with multiple hard links cannot be moved, copied, or renamed by MIA.")
    if not destination_path.parent.is_dir():
        raise ValueError("Destination parent directory does not exist.")
    return source_path, destination_path


def rename_file(source: str, destination: str) -> dict:
    source_path, destination_path = _source_and_destination(source, destination)
    try:
        os.link(source_path, destination_path, follow_symlinks=False)
    except FileExistsError:
        return {"ok": False, "error": "Destination already exists; MIA will not overwrite it."}
    source_path.unlink()
    return {"ok": True, "source": str(source_path), "destination": str(destination_path)}


def move_file(source: str, destination: str) -> dict:
    source_path, destination_path = _source_and_destination(source, destination)
    _copy_no_overwrite(source_path, destination_path)
    source_path.unlink()
    return {"ok": True, "source": str(source_path), "destination": str(destination_path)}


def copy_file(source: str, destination: str) -> dict:
    source_path, destination_path = _source_and_destination(source, destination)
    _copy_no_overwrite(source_path, destination_path)
    return {"ok": True, "source": str(source_path), "destination": str(destination_path)}


def _copy_no_overwrite(source_path: Path, destination_path: Path) -> None:
    temporary_path = None
    try:
        with tempfile.NamedTemporaryFile(dir=destination_path.parent, delete=False) as handle:
            temporary_path = Path(handle.name)
        shutil.copyfile(source_path, temporary_path, follow_symlinks=False)
        shutil.copystat(source_path, temporary_path, follow_symlinks=False)
        try:
            os.link(temporary_path, destination_path, follow_symlinks=False)
        except FileExistsError as exc:
            raise ValueError("Destination already exists; MIA will not overwrite it.") from exc
    finally:
        if temporary_path is not None:
            temporary_path.unlink(missing_ok=True)


def delete_file(path: str) -> dict:
    target = resolve_user_path(path, must_exist=True)
    if target.is_dir():
        return {"ok": False, "error": "Directory deletion is not supported; only individual files can be deleted."}
    if target.stat().st_nlink > 1:
        return {"ok": False, "error": "Files with multiple hard links cannot be deleted by MIA."}
    target.unlink()
    return {"ok": True, "path": str(target), "message": "File deleted."}


def get_file_info(path: str) -> dict:
    target = resolve_user_path(path, must_exist=True)
    details = target.stat()
    return {
        "ok": True, "path": str(target), "type": "directory" if target.is_dir() else "file",
        "size_bytes": details.st_size, "modified_epoch": details.st_mtime,
    }


def find_large_files(root: str, minimum_mb: int = 100, limit: int = 20) -> dict:
    directory = resolve_user_path(root, must_exist=True)
    if not directory.is_dir():
        return {"ok": False, "error": "Search root is not a directory."}
    minimum_bytes = minimum_mb * 1024 * 1024
    found = []
    examined = 0
    for current, dirs, files in os.walk(directory, followlinks=False):
        dirs[:] = [name for name in dirs if not (Path(current) / name).is_symlink()]
        for name in files:
            examined += 1
            if examined > 100_000:
                break
            candidate = Path(current) / name
            try:
                candidate.resolve(strict=True).relative_to(directory)
                size = candidate.stat(follow_symlinks=False).st_size
            except (OSError, ValueError):
                continue
            if size >= minimum_bytes:
                found.append({"path": str(candidate), "size_bytes": size})
        if examined > 100_000:
            break
    found.sort(key=lambda item: item["size_bytes"], reverse=True)
    return {"ok": True, "files": found[:limit], "truncated": len(found) > limit or examined > 100_000}
