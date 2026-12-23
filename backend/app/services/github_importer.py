"""Safe public GitHub PR diff & source file URL importer (SSRF-guarded)."""

from __future__ import annotations

import re
from dataclasses import dataclass
from urllib.parse import urlparse

import httpx

PR_URL_RE = re.compile(r"^/([^/]+)/([^/]+)/pull/(\d+)(?:/.*)?$")
BLOB_URL_RE = re.compile(r"^/([^/]+)/([^/]+)/blob/([^/]+)/(.+)$")

EXT_LANGUAGE_MAP: dict[str, str] = {
    "py": "python",
    "ts": "typescript",
    "tsx": "tsx",
    "js": "javascript",
    "jsx": "javascript",
    "java": "java",
    "go": "go",
    "sql": "sql",
    "cs": "csharp",
    "rb": "ruby",
    "rs": "rust",
    "php": "php",
}

ALLOWED_HOSTS = {"github.com", "raw.githubusercontent.com"}


@dataclass(frozen=True)
class ImportedGitHubSource:
    title: str
    filename: str
    language: str
    input_mode: str  # "code" | "diff"
    code: str


def _infer_language(filename: str) -> str:
    ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    return EXT_LANGUAGE_MAP.get(ext, "python")


def _infer_language_from_diff(diff_text: str) -> str:
    for line in diff_text.splitlines():
        if line.startswith("+++ b/"):
            path = line[6:].strip()
            ext = path.rsplit(".", 1)[-1].lower() if "." in path else ""
            if ext in EXT_LANGUAGE_MAP:
                return EXT_LANGUAGE_MAP[ext]
    return "python"


def resolve_github_target(url: str) -> tuple[str, str, str, str]:
    """Convert a public GitHub URL into (fetch_url, title, filename, input_mode)."""
    parsed = urlparse(url.strip())
    if parsed.scheme != "https" or parsed.hostname not in ALLOWED_HOSTS:
        raise ValueError(
            "Only public https://github.com/... or https://raw.githubusercontent.com/... URLs are allowed."
        )

    if parsed.hostname == "raw.githubusercontent.com":
        filename = parsed.path.rsplit("/", 1)[-1] or "imported_file.py"
        return url.strip(), f"GitHub: {filename}", filename, "code"

    pr_match = PR_URL_RE.match(parsed.path)
    if pr_match:
        owner, repo, pr_num = pr_match.groups()
        fetch_url = f"https://github.com/{owner}/{repo}/pull/{pr_num}.diff"
        return fetch_url, f"PR #{pr_num} ({owner}/{repo})", f"{repo}-pr-{pr_num}.diff", "diff"

    blob_match = BLOB_URL_RE.match(parsed.path)
    if blob_match:
        owner, repo, ref, file_path = blob_match.groups()
        fetch_url = f"https://raw.githubusercontent.com/{owner}/{repo}/{ref}/{file_path}"
        filename = file_path.rsplit("/", 1)[-1]
        return fetch_url, f"{repo}: {filename}", filename, "code"

    raise ValueError(
        "Unsupported GitHub URL format. Paste a Pull Request URL (/pull/123), a file URL (/blob/main/...), or a raw.githubusercontent.com link."
    )


async def fetch_github_source(url: str, *, max_chars: int = 60_000) -> ImportedGitHubSource:
    """Fetch a public GitHub PR diff or file safely with timeout and size guard."""
    fetch_url, title, filename, input_mode = resolve_github_target(url)

    async with httpx.AsyncClient(timeout=20.0, follow_redirects=True) as client:
        response = await client.get(
            fetch_url,
            headers={"Accept": "text/plain", "User-Agent": "DevLens-AI-Portfolio/1.0"},
        )
        response.raise_for_status()
        content = response.text

    if not content.strip():
        raise ValueError("The fetched GitHub resource was empty.")
    if len(content) > max_chars:
        content = content[:max_chars]

    language = _infer_language_from_diff(content) if input_mode == "diff" else _infer_language(filename)
    return ImportedGitHubSource(
        title=title,
        filename=filename,
        language=language,
        input_mode=input_mode,
        code=content,
    )
