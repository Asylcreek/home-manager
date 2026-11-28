#!/usr/bin/env python3
"""Download and upload Kaneo task images using KANEO_API_KEY."""

import argparse
import json
import mimetypes
import os
import re
import sys
import tempfile
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

BASE_URL = "https://kaneo.asylcreek.xyz"
ALLOWED_HOST = "kaneo.asylcreek.xyz"
ASSET_PATH_RE = re.compile(r"^/api/asset/[A-Za-z0-9_-]+$")
ASSET_ID_RE = re.compile(r"^[A-Za-z0-9_-]+$")

MIME_EXTENSIONS = {
    "image/png": ".png",
    "image/jpeg": ".jpg",
    "image/webp": ".webp",
    "image/gif": ".gif",
    "image/svg+xml": ".svg",
    "image/avif": ".avif",
}


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise urllib.error.HTTPError(
            req.full_url, code, f"Refusing redirect ({code})", headers, fp
        )


def _require_api_key() -> str:
    api_key = os.environ.get("KANEO_API_KEY")
    if not api_key:
        sys.exit("KANEO_API_KEY is not set")
    return api_key


def _request(url, *, method, headers, data=None, timeout=30):
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    opener = urllib.request.build_opener(_NoRedirect())
    try:
        with opener.open(req, timeout=timeout) as resp:
            return resp.read(), resp.headers
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", errors="replace").strip()
        sys.exit(f"{method} {url} failed ({e.code}): {body or e.reason}")
    except urllib.error.URLError as e:
        sys.exit(f"{method} {url} failed: {e.reason}")


def _resolve_asset_url(raw: str) -> str:
    raw = raw.strip()
    if ASSET_ID_RE.match(raw):
        url = f"{BASE_URL}/api/asset/{raw}"
    elif raw.startswith("/"):
        url = urllib.parse.urljoin(BASE_URL, raw)
    else:
        url = raw

    parsed = urllib.parse.urlparse(url)
    if (
        parsed.scheme != "https"
        or parsed.netloc != ALLOWED_HOST
        or not ASSET_PATH_RE.match(parsed.path)
        or parsed.params
        or parsed.query
        or parsed.fragment
    ):
        sys.exit(
            f"Refusing to send KANEO_API_KEY to non-asset URL: {raw} "
            f"(expected {BASE_URL}/api/asset/<id>)"
        )
    return url


def _extension_for_content_type(content_type: str | None) -> str:
    if not content_type:
        return ""
    mime = content_type.split(";", 1)[0].strip().lower()
    if mime in MIME_EXTENSIONS:
        return MIME_EXTENSIONS[mime]
    return mimetypes.guess_extension(mime) or ""


def cmd_download(args) -> None:
    api_key = _require_api_key()
    url = _resolve_asset_url(args.asset)
    body, resp_headers = _request(
        url,
        method="GET",
        headers={"x-api-key": api_key},
        timeout=30,
    )

    if args.output:
        out_path = args.output
        out_path.parent.mkdir(parents=True, exist_ok=True)
        fd = os.open(out_path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "wb") as f:
            f.write(body)
        print(out_path)
    else:
        ext = _extension_for_content_type(resp_headers.get("Content-Type"))
        fd, tmp_path = tempfile.mkstemp(prefix="kaneo-asset-", suffix=ext)
        with os.fdopen(fd, "wb") as f:
            f.write(body)
        print(tmp_path)


def cmd_upload(args) -> None:
    api_key = _require_api_key()

    if not args.file.is_file():
        sys.exit(f"File not found: {args.file}")

    data = args.file.read_bytes()
    if not data:
        sys.exit(f"File is empty: {args.file}")

    mime = args.content_type or mimetypes.guess_type(args.file.name)[0]
    if not mime and args.file.suffix.lower() == ".webp":
        mime = "image/webp"
    if not mime:
        sys.exit(f"Could not detect MIME type for {args.file.name}; pass --content-type")

    task_id = urllib.parse.quote(args.task_id, safe="")
    meta = {
        "filename": args.file.name,
        "contentType": mime,
        "size": len(data),
        "surface": args.surface,
    }
    api_headers = {
        "x-api-key": api_key,
        "Content-Type": "application/json",
    }

    # 1. Request presigned upload URL
    up_raw, _ = _request(
        f"{BASE_URL}/api/task/image-upload/{task_id}",
        method="PUT",
        headers=api_headers,
        data=json.dumps(meta).encode(),
        timeout=30,
    )
    up = json.loads(up_raw)

    upload_url = up["uploadUrl"]
    if urllib.parse.urlparse(upload_url).scheme != "https":
        sys.exit(f"Refusing non-HTTPS uploadUrl: {upload_url}")

    # 2. PUT raw bytes to presigned storage URL (never send API key)
    _request(
        upload_url,
        method="PUT",
        headers=up.get("headers") or {},
        data=data,
        timeout=60,
    )

    # 3. Finalize upload
    fin_raw, _ = _request(
        f"{BASE_URL}/api/task/image-upload/{task_id}/finalize",
        method="POST",
        headers=api_headers,
        data=json.dumps({**meta, "key": up["key"]}).encode(),
        timeout=30,
    )
    fin = json.loads(fin_raw)
    print(fin["url"])


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="command", required=True)

    dl = sub.add_parser("download", help="Download a Kaneo asset to a private temp file")
    dl.add_argument("asset", help="Asset URL, relative /api/asset/<id> path, or asset ID")
    dl.add_argument("--output", "-o", type=Path, help="Optional destination path")
    dl.set_defaults(func=cmd_download)

    up = sub.add_parser("upload", help="Upload an image to a Kaneo task")
    up.add_argument("task_id", help="Target Kaneo task ID")
    up.add_argument("file", type=Path, help="Path to the image file")
    up.add_argument(
        "--surface",
        choices=("description", "comment"),
        default="description",
        help="Where the image will be embedded (default: description)",
    )
    up.add_argument("--content-type", help="Override detected MIME type")
    up.set_defaults(func=cmd_upload)

    args = p.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
