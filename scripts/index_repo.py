#!/usr/bin/env python3
import argparse
import json
import mimetypes
from pathlib import Path
from urllib.request import Request, urlopen

IGNORED_DIRS = {".git", ".idea", ".vscode", "node_modules", "vendor", "__pycache__"}
MAX_FILE_BYTES = 1_000_000


def request(url: str, method: str, body: dict, token: str | None = None) -> dict:
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = Request(
        url,
        method=method,
        headers=headers,
        data=json.dumps(body).encode(),
    )
    with urlopen(req) as response:
        return json.load(response)


def main() -> None:
    parser = argparse.ArgumentParser(description="Index a local repository into Voca")
    parser.add_argument("path", type=Path)
    parser.add_argument("--url", default="http://localhost")
    parser.add_argument("--repository")
    parser.add_argument("--username", default="admin")
    parser.add_argument("--password", required=True)
    args = parser.parse_args()

    root = args.path.resolve()
    repository = args.repository or root.name
    login = request(
        f"{args.url}/api/login",
        "POST",
        {"username": args.username, "password": args.password},
    )

    indexed = 0
    for path in root.rglob("*"):
        if not path.is_file() or any(part in IGNORED_DIRS for part in path.parts):
            continue
        if path.stat().st_size > MAX_FILE_BYTES:
            continue
        mime = mimetypes.guess_type(path.name)[0] or ""
        if mime.startswith(("image/", "audio/", "video/")):
            continue
        try:
            content = path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue
        request(
            f"{args.url}/api/code",
            "PUT",
            {
                "repository": repository,
                "path": str(path.relative_to(root)),
                "language": path.suffix.lstrip(".") or "text",
                "content": content,
            },
            login["token"],
        )
        indexed += 1
        print(f"indexed {path.relative_to(root)}")
    print(f"done: {indexed} files indexed into {repository}")


if __name__ == "__main__":
    main()
