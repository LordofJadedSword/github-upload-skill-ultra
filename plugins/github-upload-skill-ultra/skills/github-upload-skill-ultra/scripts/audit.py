"""Review a worktree, staged tree, or outgoing commit history (Python 3.9+)."""

import argparse
import codecs
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import sys


LIMIT = 2 * 1024 * 1024
RULES = {
    "credential": [
        r"(?:github_pat_|gh[pousr]_|sk-(?:proj-)?)[A-Za-z0-9_-]{16,}",
        r"AKIA[A-Z0-9]{16}|-----BEGIN (?:[A-Z0-9]+ )*PRIVATE KEY-----",
        r"""(?i)\b(?:password|passwd|pwd|(?:api|private|access)[_-]?key|(?:access[_-]?)?token|client[_-]?secret)["']?\s*[:=]\s*["']?[^\s"'#,$`{}]{4,}""",
        r"(?i)\b(?:https?|postgres(?:ql)?|mysql|mongodb(?:\+srv)?)://[^\s/@]+:[^\s/@]+@",
    ],
    "personal-data": [
        r"[\w.+-]{1,64}@[\w.-]{1,253}\.[A-Za-z]{2,}",
        r"(?<!\d)(?:\+?86[- ]?)?1[3-9]\d{9}(?!\d)",
        r"(?<!\d)\d{6}(?:19|20)\d{9}[\dXx](?!\w)",
    ],
    "local-path": [
        r"""(?i)(?<![\w/])[a-z]:[\\/][^\s"'<>|]+""",
        r"""(?<![\w.:/])/(?:home|Users|private|tmp|var|etc|opt|mnt|srv|root|Volumes|usr)/[^\s"']+""",
        r"""(?<!\\)\\\\[\w.-]+\\[\w.$-]+""",
    ],
    "manual-review": [r"(?m)^version https://git-lfs\.github\.com/spec/v1\s*$"],
}
PATTERNS = {key: [re.compile(expr) for expr in exprs] for key, exprs in RULES.items()}


def classify_path(path):
    parts = path.lower().split("/")
    name = parts[-1]
    flags = set()
    if name == ".env" or name.startswith(".env.") or name in {
        ".npmrc", ".pypirc", ".netrc", "_netrc", "id_rsa", "id_ed25519", "credentials.json"
    } or name.endswith((".pem", ".key", ".p12", ".pfx")):
        flags.add("credential-file")
    if name.endswith(("~", ".swp", ".tmp", ".bak", ".log", ".pyc")) or name in {
        ".ds_store", "thumbs.db"
    } or "__pycache__" in parts:
        flags.add("temporary-file")
    if any(p in {".pytest_cache", ".nyc_output", "htmlcov", "coverage", "test-results",
                 "playwright-report", ".coverage"} for p in parts) or name == "coverage.xml":
        flags.add("test-output")
    if name.endswith((".db", ".sqlite", ".sqlite3", ".dump", ".sql", ".pcap", ".har")):
        flags.add("manual-review")
    for category, patterns in PATTERNS.items():
        if any(pattern.search(path) for pattern in patterns):
            flags.add(category)
    return flags


def classify_bytes(data):
    if len(data) > LIMIT:
        return {"manual-review"}
    if data.startswith((codecs.BOM_UTF32_LE, codecs.BOM_UTF32_BE)):
        encoding = "utf-32"
    elif data.startswith((codecs.BOM_UTF16_LE, codecs.BOM_UTF16_BE)):
        encoding = "utf-16"
    else:
        encoding = "utf-8-sig"
    try:
        content = data.decode(encoding)
    except UnicodeError:
        return {"manual-review"}
    if "\x00" in content:
        return {"manual-review"}
    return {key for key, patterns in PATTERNS.items()
            if any(pattern.search(content) for pattern in patterns)}


def worktree(root, directory):
    with os.scandir(directory) as entries:
        for entry in entries:
            path = Path(entry.path)
            if entry.name.lower() == ".git" and directory == root:
                continue
            relative = path.relative_to(root).as_posix()
            flags = classify_path(relative)
            info = entry.stat(follow_symlinks=False)
            if (entry.name.lower() == ".git" or stat.S_ISLNK(info.st_mode)
                    or getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT):
                flags.add("manual-review")
            elif stat.S_ISDIR(info.st_mode):
                if flags:
                    yield relative, flags
                yield from worktree(root, path)
                continue
            elif stat.S_ISREG(info.st_mode) and info.st_size <= LIMIT:
                with path.open("rb") as stream:
                    flags.update(classify_bytes(stream.read(LIMIT + 1)))
            else:
                flags.add("manual-review")
            yield relative, flags


def git(root, *args):
    return subprocess.run(["git", "--no-replace-objects", "-C", str(root), *args], check=True,
                          stdout=subprocess.PIPE, stderr=subprocess.PIPE).stdout


def resolve(root, revision, kind):
    return git(root, "rev-parse", "--verify", "--end-of-options",
               revision + "^{" + kind + "}").decode("ascii").strip()


def tree(root, oid, blob_flags):
    records = git(root, "ls-tree", "-r", "-l", "-z", "--full-tree", oid)
    for record in records.split(b"\0"):
        if not record:
            continue
        header, raw_path = record.split(b"\t", 1)
        mode, _, blob, size = header.split()
        path = os.fsdecode(raw_path)
        flags = classify_path(path)
        if mode in (b"100644", b"100755") and int(size) <= LIMIT:
            if blob not in blob_flags:
                blob_flags[blob] = classify_bytes(git(root, "cat-file", "blob", blob.decode("ascii")))
            flags.update(blob_flags[blob])
        else:
            flags.add("manual-review")
        yield path, flags


def history(root, tip, base):
    if git(root, "rev-parse", "--is-shallow-repository").strip() == b"true":
        raise ValueError("Full history is required")
    tip_id = resolve(root, tip, "commit")
    revisions = [tip_id]
    if base:
        revisions.append("^" + resolve(root, base, "commit"))
    commits = git(root, "rev-list", *revisions).decode("ascii").splitlines()
    seen_trees = set()
    blob_flags = {}
    for commit in commits:
        raw = git(root, "cat-file", "commit", commit)
        yield {"commit": commit, "item": "metadata-and-message"}, classify_bytes(raw)
        oid = resolve(root, commit, "tree")
        if oid in seen_trees:
            continue
        seen_trees.add(oid)
        for path, flags in tree(root, oid, blob_flags):
            yield {"commit": commit, "path": path}, flags


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", nargs="?", default=".")
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--tree", metavar="REV", help="scan the full Git tree at REV")
    modes.add_argument("--history", metavar="TIP", help="scan reachable commits and their trees")
    parser.add_argument("--base", metavar="REMOTE_COMMIT", help="exclude history reachable from a verified remote base")
    args = parser.parse_args()
    if args.base is not None and args.history is None:
        parser.error("--base requires --history")
    root = Path(args.directory).resolve()
    reviewed = flagged = 0
    try:
        if args.history is not None:
            results = history(root, args.history, args.base)
        else:
            files = (tree(root, resolve(root, args.tree, "tree"), {}) if args.tree is not None
                     else worktree(root, root))
            results = (({"path": path}, flags) for path, flags in files)
        for location, flags in results:
            reviewed += 1
            if flags:
                flagged += 1
                print(json.dumps({**location, "flags": sorted(flags)}, ensure_ascii=True))
    except (OSError, ValueError, subprocess.CalledProcessError, RecursionError):
        print("Audit incomplete. Check access, Git revisions and availability of full history.", file=sys.stderr)
        return 2
    print(f"Reviewed: {reviewed} | Flagged: {flagged}")
    return int(bool(flagged))


if __name__ == "__main__":
    sys.exit(main())
