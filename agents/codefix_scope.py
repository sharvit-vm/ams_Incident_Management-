"""Validate repository-relative edit scopes before a code remediation."""

from pathlib import Path, PurePosixPath, PureWindowsPath


def validate_changed_files(primary: str, allowed: list[str], changed: list[str], reported: list[str]) -> tuple[bool, str]:
    """Check the actual diff and the agent's report against the approved scope."""
    actual = set(changed)
    if not actual:
        return False, "No files were changed by the patch agent."
    if actual - set(allowed):
        return False, "Patch touched files outside the approved edit scope."
    if primary not in actual:
        return False, "Patch did not modify the primary RCA file."
    if set(reported) != actual:
        return False, "Patch summary files_changed does not match the actual git diff."
    return True, "Patch scope matches the approved edit boundary."


def validate_edit_scope(repo_dir: str, paths: list[str], *, max_files: int = 5) -> list[str]:
    """Return a bounded, canonical scope of existing regular repository files.

    Paths cannot escape the repository, traverse symlinks, or address Git metadata.
    An invalid entry invalidates the whole proposal rather than silently widening it.
    """
    if not isinstance(paths, list) or not paths or len(paths) > max_files:
        raise ValueError(f"An edit scope must contain between 1 and {max_files} files")
    root = Path(repo_dir).resolve(strict=True)
    result = []
    for raw in paths:
        if not isinstance(raw, str) or not raw or raw != raw.strip():
            raise ValueError("Invalid edit path")
        text = raw.replace("\\", "/")
        posix = PurePosixPath(text)
        if (posix.is_absolute() or PureWindowsPath(raw).drive or
                any(part in {"..", ".git"} for part in posix.parts) or text in {"", "."}):
            raise ValueError("Edit paths must refer to repository files")
        relative = posix.as_posix()
        current = root
        for part in posix.parts:
            current = current / part
            if current.is_symlink():
                raise ValueError("Symlinks are not allowed in an edit scope")
        resolved = current.resolve(strict=True)
        if not resolved.is_relative_to(root) or not resolved.is_file():
            raise ValueError("Edit target is not a regular repository file")
        if relative not in result:
            result.append(relative)
    return result
