"""Reject local files even when a later commit removes them."""
import re
import subprocess
import sys


def git(*args):
    return subprocess.check_output(["git", *args])


def check(commit, path):
    parts = path.lower().split("/")
    name = parts[-1]
    if "node_modules" in parts:
        return "Remove installed dependencies"
    if name == ".env.example":
        content = git("show", f"{commit}:{path}")
        if re.search(rb"(?im)^\s*(?:export\s+)?\w*(?:secret|password|token|api_key)\s*=[ \t]*\S", content):
            return "Leave credentials blank in environment examples"
    elif name == ".env" or name.startswith(".env."):
        return "Remove local environment files"
    return None


def main(base, head):
    for sha in git("rev-list", f"{base}..{head}").decode().splitlines():
        paths = git("diff-tree", "--root", "-m", "-r", "--no-commit-id",
                    "--no-renames", "--diff-filter=AMT", "--name-only", "-z", sha)
        for path in set(paths.decode(errors="surrogateescape").split("\0")) - {""}:
            error = check(sha, path)
            if error:
                sys.exit(f"{error} in commit {sha[:12]} and update the PR branch.")


if __name__ == "__main__":
    main(*sys.argv[1:])
