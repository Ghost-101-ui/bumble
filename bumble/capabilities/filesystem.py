"""filesystem.* — natural-language file manager (vision §7)."""
import fnmatch
import os

from ..registry import capability
from ..permissions import SAFE, CONFIRM

_MAX_READ = 200_000     # bytes; keep the LLM context sane


@capability(
    "filesystem.read", "Read a text file and return its contents.",
    params={"path": {"type": "string"}}, required=["path"],
    risk=SAFE, category="files",
)
def read(path):
    path = os.path.expanduser(path)
    if not os.path.isfile(path):
        return f"Not a file: {path}"
    data = open(path, "r", encoding="utf-8", errors="replace").read(_MAX_READ + 1)
    if len(data) > _MAX_READ:
        return data[:_MAX_READ] + f"\n…[truncated at {_MAX_READ} bytes]"
    return data or "(empty file)"


@capability(
    "filesystem.list", "List a directory's entries with sizes.",
    params={"path": {"type": "string", "description": "Directory (default '.')."}},
    risk=SAFE, category="files",
)
def list_dir(path="."):
    path = os.path.expanduser(path)
    if not os.path.isdir(path):
        return f"Not a directory: {path}"
    rows = []
    for name in sorted(os.listdir(path)):
        full = os.path.join(path, name)
        if os.path.isdir(full):
            rows.append(f"  {name}/")
        else:
            rows.append(f"  {name}  ({_human(os.path.getsize(full))})")
    return "\n".join(rows) or "(empty)"


@capability(
    "filesystem.search",
    "Find files under a directory by name glob, size, and/or text content.",
    params={
        "root": {"type": "string", "description": "Directory to search (default '.')."},
        "name": {"type": "string", "description": "Glob like '*.pdf' (optional)."},
        "contains": {"type": "string", "description": "Text to grep for inside files (optional)."},
        "min_mb": {"type": "number", "description": "Only files at least this many MB (optional)."},
    },
    risk=SAFE, category="files",
)
def search(root=".", name=None, contains=None, min_mb=None):
    root = os.path.expanduser(root)
    min_bytes = int(min_mb * 1_000_000) if min_mb else 0
    hits = []
    for dirpath, _dirs, files in os.walk(root):
        for f in files:
            if name and not fnmatch.fnmatch(f, name):
                continue
            full = os.path.join(dirpath, f)
            try:
                size = os.path.getsize(full)
            except OSError:
                continue
            if size < min_bytes:
                continue
            if contains and not _file_contains(full, contains):
                continue
            hits.append(f"{full}  ({_human(size)})")
            if len(hits) >= 200:
                hits.append("…[stopped at 200 results]")
                return "\n".join(hits)
    return "\n".join(hits) or "No matches."


@capability(
    "filesystem.write",
    "Create or overwrite a text file. Set append=true to add to the end.",
    params={
        "path": {"type": "string"},
        "content": {"type": "string"},
        "append": {"type": "boolean"},
    },
    required=["path", "content"],
    risk=CONFIRM, category="files",
)
def write(path, content, append=False):
    path = os.path.expanduser(path)
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "a" if append else "w", encoding="utf-8") as fh:
        fh.write(content)
    return f"{'Appended to' if append else 'Wrote'} {path} ({len(content)} chars)."


def _file_contains(path, needle):
    try:
        with open(path, "r", encoding="utf-8", errors="ignore") as fh:
            return needle in fh.read()
    except OSError:
        return False


def _human(n):
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if n < 1024:
            return f"{n:.0f}{unit}" if unit == "B" else f"{n:.1f}{unit}"
        n /= 1024
    return f"{n:.1f}PB"
