#!/usr/bin/env python3
"""Update the `prod` branch from a commit of `main` (default: HEAD).

The prod branch holds only what a server needs to run the prebuilt images from Docker Hub:
docker-compose.yml (images only, no build), the configs it mounts (infra/), .env.example with the
image prefix of Docker Hub, helper scripts and the operator's guide as README.md. No source code.

The branch is assembled with git plumbing in a temporary index: the working tree, the current
branch and its index are not touched. Each run adds one commit on top of prod (or creates it);
nothing is pushed.

  python scripts/build-prod-branch.py                         # from HEAD
  python scripts/build-prod-branch.py --source v0.2.0 --image-prefix docker.io/edwardgordin
  git push origin prod
"""
from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys
import tempfile

# (path in main, path in prod); a trailing "/" takes the whole directory
FILES = [
    ("docker-compose.yml", "docker-compose.yml"),
    ("infra/", "infra/"),
    ("scripts/gen-env.py", "scripts/gen-env.py"),
    ("scripts/upload_documents.py", "scripts/upload_documents.py"),
    ("docs/funds/api.md", "docs/funds/api.md"),
    ("docs/funds/import-format.md", "docs/funds/import-format.md"),
    ("docs/api.md", "docs/api.md"),
    ("docs/import-format.md", "docs/import-format.md"),
    ("deploy/prod/README.md", "README.md"),
    (".gitattributes", ".gitattributes"),
]

PROD_GITIGNORE = """# Secrets — never commit real values
.env
.env.*
!.env.example
*.pem
*.key
secrets/
backups/
"""

# build-only settings make no sense on a server that only pulls images
BUILD_ONLY = re.compile(r"^(PIP_INDEX_URL|PIP_TRUSTED_HOST|NPM_REGISTRY)=")


def git(*args: str, env: dict | None = None, input: bytes | None = None) -> str:
    res = subprocess.run(["git", *args], capture_output=True, env=env, input=input)
    if res.returncode != 0:
        sys.exit(f"git {' '.join(args)}: {res.stderr.decode(errors='replace').strip()}")
    return res.stdout.decode().strip()


def blob(content: str) -> str:
    return git("hash-object", "-w", "--stdin", input=content.encode())


def prod_env_example(text: str, prefix: str, version: str) -> str:
    out: list[str] = []
    comments: list[str] = []  # comment lines right above the next variable
    for line in text.splitlines():
        if line.startswith("#"):
            comments.append(line)
            continue
        if BUILD_ONLY.match(line):
            comments = []  # drop the variable together with its description
            continue
        if line.startswith("SPM_IMAGE_PREFIX="):
            line = f"SPM_IMAGE_PREFIX={prefix}"
        elif line.startswith("SPM_VERSION="):
            line = f"SPM_VERSION={version}"
        out += comments + [line]
        comments = []
    return "\n".join(out + comments) + "\n"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--source", default="HEAD", help="commit/tag of main to take files from (default HEAD)")
    ap.add_argument("--branch", default="prod")
    ap.add_argument("--image-prefix", default="docker.io/edwardgordin", help="SPM_IMAGE_PREFIX for .env.example")
    ap.add_argument("--version", help="SPM_VERSION for .env.example (default: the one in main's .env.example)")
    args = ap.parse_args()

    os.chdir(git("rev-parse", "--show-toplevel"))
    source = git("rev-parse", "--verify", f"{args.source}^{{commit}}")
    short = source[:10]

    env_text = git("show", f"{source}:.env.example")
    version = args.version or (re.search(r"^SPM_VERSION=(.+)$", env_text, re.M) or [None, "latest"])[1].strip()

    entries: list[str] = []  # lines for `git update-index --index-info`
    for src, dst in FILES:
        listing = git("ls-tree", "-r", source, "--", src.rstrip("/"))
        if not listing:
            sys.exit(f"{src} is missing in {short}: commit it to main first")
        for line in listing.splitlines():
            meta, path = line.split("\t", 1)
            target = dst + path[len(src):] if src.endswith("/") else dst
            entries.append(f"{meta}\t{target}")
    entries.append(f"100644 blob {blob(prod_env_example(env_text, args.image_prefix, version))}\t.env.example")
    entries.append(f"100644 blob {blob(PROD_GITIGNORE)}\t.gitignore")

    with tempfile.TemporaryDirectory() as tmp:
        env = dict(os.environ, GIT_INDEX_FILE=os.path.join(tmp, "index"))
        git("read-tree", "--empty", env=env)
        git("update-index", "--index-info", env=env, input=("\n".join(entries) + "\n").encode())
        tree = git("write-tree", env=env)

    ref = f"refs/heads/{args.branch}"
    parent = subprocess.run(["git", "rev-parse", "--verify", "-q", ref], capture_output=True, text=True).stdout.strip()
    if parent and git("rev-parse", f"{parent}^{{tree}}") == tree:
        print(f"{args.branch} is already up to date with {short}")
        return 0
    message = (
        f"prod: deployment files from main {short} (images {args.image_prefix}, {version})\n\n"
        "Generated by scripts/build-prod-branch.py; do not edit this branch by hand."
    )
    commit = git("commit-tree", tree, *(["-p", parent] if parent else []), "-m", message)
    git("update-ref", ref, commit, *([parent] if parent else []))
    print(f"{args.branch} -> {commit[:10]} ({len(entries)} files from {short}). Publish: git push origin {args.branch}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
