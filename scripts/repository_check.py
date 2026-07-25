#!/usr/bin/env python3
"""Audit the tracked public repository without printing matched sensitive values."""

from __future__ import annotations

import re
import subprocess
import sys
from dataclasses import dataclass
from html.parser import HTMLParser
from pathlib import Path, PurePosixPath
from typing import Iterable, Sequence
from urllib.parse import unquote, urlsplit


APPROVED_CONFIDENTIAL_ALIAS = "AI Compliance - Confidential"
DEFAULT_PUBLIC_PAGES = (
    "index.html",
    "case-study.html",
    "depology-design-system-case-study.html",
    "property-nlp-case-study.html",
    "recent-mobile-work-case-study.html",
    "travel-to-qin-case-study.html",
    "tutu-future-case-study.html",
    "worldover-case-study.html",
    "worldschooling-case-study.html",
)
ALLOWED_REPOSITORY_FILES = {
    ".gitignore",
    "CNAME",
    "LICENSE",
    "README.md",
    "favicon.png",
    "package-lock.json",
    "package.json",
    "playwright.config.ts",
    "scripts/repository_check.py",
    "tests/public-portfolio.spec.ts",
    "tests/test_repository_check.py",
}

ASSET_SUFFIXES = {
    ".avif",
    ".gif",
    ".ico",
    ".jpeg",
    ".jpg",
    ".mp4",
    ".pdf",
    ".png",
    ".svg",
    ".ttf",
    ".webm",
    ".webp",
    ".woff",
    ".woff2",
}
REFERENCE_SUFFIXES = ASSET_SUFFIXES | {".css", ".html", ".js", ".json"}
RUNTIME_REFERENCE_SUFFIXES = {".css", ".html", ".js", ".json", ".svg"}

BLOCKED_DIRECTORIES = {
    ".private",
    "academic_work",
    "archived-homepages",
    "case_study_original_set_up",
    "case_study_page_html",
    "mobile wireframe",
    "new",
    "node_modules",
    "playwright-report",
    "test-results",
}
BLOCKED_SUFFIXES = {".doc", ".docx", ".key", ".pages", ".ppt", ".pptx", ".zip"}
BLOCKED_EXACT_FILES = {
    ".DS_Store",
    "WORKING_PROGRESS.md",
    "scratch_dep.md",
    "tripmi-case-study.html",
}
BLOCKED_NAME_PATTERNS = (
    re.compile(r".*-prd\.md$", re.IGNORECASE),
    re.compile(r".*roadmap.*\.md$", re.IGNORECASE),
    re.compile(r"^(?:add|clean|fix|migrate|parse|pivot|shorten|update)_.+\.py$", re.IGNORECASE),
    re.compile(r"^(?:interview|preview)-.+\.html$", re.IGNORECASE),
)
SECRET_PATTERNS = (
    re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
    re.compile(r"\bgh(?:o|p|s|u|r)_[A-Za-z0-9]{30,}\b"),
    re.compile(r"\bgithub_pat_[A-Za-z0-9_]{20,}\b"),
    re.compile(r"\bsk-(?:proj-)?[A-Za-z0-9_-]{20,}\b"),
    re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
    re.compile(
        r"(?i)\b(?:api[_-]?key|access[_-]?token|client[_-]?secret|password)\b"
        r"\s*[:=]\s*[\"'][^\"'\r\n]{8,}[\"']"
    ),
    re.compile(
        r"(?i)\b(?:api[_-]?key|access[_-]?token|client[_-]?secret|password)\b"
        r"\s*[:=]\s*(?![\"']|\$\{)[^\s#;]{8,}"
    ),
)
CONFIDENTIAL_ALIAS_PATTERN = re.compile(
    r"\bAI\s+Compliance\s*(?:(?:-|\u2013|\u2014)\s*)?Confidential\b",
    re.IGNORECASE,
)
CSS_URL_PATTERN = re.compile(r"url\(\s*[\"']?([^\"')]+)", re.IGNORECASE)
QUOTED_REFERENCE_PATTERN = re.compile(
    r"[\"']([^\"'<>\s]+\.(?:avif|css|gif|html|ico|jpeg|jpg|js|json|mp4|pdf|png|svg|ttf|webm|webp|woff2?)(?:[?#][^\"']*)?)[\"']",
    re.IGNORECASE,
)


@dataclass(frozen=True, order=True)
class Finding:
    code: str
    path: str
    detail: str

    def __str__(self) -> str:
        return f"{self.code}: {self.path}: {self.detail}"


class LocalReferenceParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.references: list[str] = []

    def handle_starttag(self, _tag: str, attrs: list[tuple[str, str | None]]) -> None:
        for name, value in attrs:
            if not value:
                continue
            if name in {"href", "src", "poster", "data-src", "data-href"}:
                self.references.append(value)
            elif name == "srcset":
                self.references.extend(
                    candidate.strip().split()[0]
                    for candidate in value.split(",")
                    if candidate.strip()
                )


def read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="replace")


def collect_references(path: Path) -> set[str]:
    text = read_text(path)
    references: set[str] = set()
    suffix = path.suffix.lower()

    if suffix in {".html", ".svg"}:
        parser = LocalReferenceParser()
        parser.feed(text)
        references.update(parser.references)

    if suffix in {".css", ".html", ".svg"}:
        references.update(match.group(1) for match in CSS_URL_PATTERN.finditer(text))
    references.update(match.group(1) for match in QUOTED_REFERENCE_PATTERN.finditer(text))
    return references


def resolve_local_reference(
    source: PurePosixPath, reference: str, *, site_root: bool = False
) -> str | None:
    reference = reference.strip()
    if not reference or reference.startswith(("#", "//")):
        return None

    parsed = urlsplit(reference)
    if parsed.scheme or parsed.netloc or not parsed.path:
        return None

    decoded_path = unquote(parsed.path)
    if decoded_path.startswith("/"):
        candidate = PurePosixPath(decoded_path.lstrip("/"))
    elif site_root and not decoded_path.startswith(("./", "../")):
        candidate = PurePosixPath(decoded_path)
    else:
        candidate = source.parent / decoded_path

    normalized_parts: list[str] = []
    for part in candidate.parts:
        if part in {"", "."}:
            continue
        if part == "..":
            if not normalized_parts:
                return "../outside-repository"
            normalized_parts.pop()
        else:
            normalized_parts.append(part)

    return PurePosixPath(*normalized_parts).as_posix()


def is_blocked_path(relative_path: str) -> bool:
    path = PurePosixPath(relative_path)
    if path.name in BLOCKED_EXACT_FILES:
        return True
    if any(part.lower() in BLOCKED_DIRECTORIES for part in path.parts):
        return True
    if path.suffix.lower() in BLOCKED_SUFFIXES:
        return True
    if path.suffix.lower() == ".pdf" and relative_path != "assets/Joe_Tao_Resume.pdf":
        return True
    return any(pattern.fullmatch(path.name) for pattern in BLOCKED_NAME_PATTERNS)


def runtime_sources(tracked_files: Iterable[str]) -> Iterable[str]:
    for relative_path in tracked_files:
        path = PurePosixPath(relative_path)
        if path.parts and path.parts[0] in {"scripts", "tests"}:
            continue
        if path.name in {"package.json", "package-lock.json"}:
            continue
        if path.suffix.lower() in RUNTIME_REFERENCE_SUFFIXES:
            yield relative_path


def audit_repository(
    root: Path,
    tracked_files: Sequence[str],
    *,
    public_pages: Sequence[str] = DEFAULT_PUBLIC_PAGES,
) -> list[Finding]:
    root = root.resolve()
    tracked = {PurePosixPath(path).as_posix() for path in tracked_files}
    approved_pages = {PurePosixPath(page).as_posix() for page in public_pages}
    findings: set[Finding] = set()
    referenced_assets: set[str] = set()

    for page in public_pages:
        if page not in tracked or not (root / page).is_file():
            findings.add(Finding("missing-public-page", page, "required page is not tracked"))

    for relative_path in tracked:
        if PurePosixPath(relative_path).suffix.lower() == ".html" and relative_path not in approved_pages:
            findings.add(
                Finding(
                    "unapproved-public-page",
                    relative_path,
                    "HTML entry point is outside the public-page allowlist",
                )
            )

    for relative_path in sorted(tracked):
        path = root / relative_path
        if not path.is_file():
            findings.add(Finding("missing-tracked-file", relative_path, "tracked path is absent"))
            continue
        if is_blocked_path(relative_path):
            findings.add(Finding("blocked-path", relative_path, "public surface rule violation"))
        if path.stat().st_size > 20 * 1024 * 1024:
            findings.add(Finding("oversized-file", relative_path, "file exceeds 20 MiB"))

        searchable_content = (
            relative_path + "\n" + path.read_bytes().decode("latin-1", errors="ignore")
        )
        if any(pattern.search(searchable_content) for pattern in SECRET_PATTERNS):
            findings.add(
                Finding("potential-secret", relative_path, "sensitive value pattern detected")
            )
        for match in CONFIDENTIAL_ALIAS_PATTERN.finditer(searchable_content):
            if match.group(0) != APPROVED_CONFIDENTIAL_ALIAS:
                findings.add(
                    Finding(
                        "confidential-alias-format",
                        relative_path,
                        f"use exact label: {APPROVED_CONFIDENTIAL_ALIAS}",
                    )
                )

    runtime_candidates = set(runtime_sources(tracked))
    reachable_runtime: set[str] = set()
    pending_runtime = [
        page for page in public_pages if page in tracked and (root / page).is_file()
    ]

    while pending_runtime:
        relative_path = pending_runtime.pop()
        if relative_path in reachable_runtime:
            continue
        reachable_runtime.add(relative_path)
        source = PurePosixPath(relative_path)
        for reference in collect_references(root / relative_path):
            resolved = resolve_local_reference(
                source,
                reference,
                site_root=source.suffix.lower() in {".js", ".json"},
            )
            if resolved is None:
                continue
            if resolved not in tracked or not (root / resolved).is_file():
                findings.add(
                    Finding(
                        "missing-reference",
                        relative_path,
                        f"local target is absent: {resolved}",
                    )
                )
                continue
            if PurePosixPath(resolved).suffix.lower() in ASSET_SUFFIXES:
                referenced_assets.add(resolved)
            if resolved in runtime_candidates and resolved not in reachable_runtime:
                pending_runtime.append(resolved)

    for relative_path in runtime_candidates - reachable_runtime:
        findings.add(
            Finding(
                "orphan-runtime-file",
                relative_path,
                "runtime source is not reachable from an approved public page",
            )
        )

    for relative_path in tracked:
        path = PurePosixPath(relative_path)
        if path.parts and path.parts[0] == "assets" and path.suffix.lower() in ASSET_SUFFIXES:
            if relative_path not in referenced_assets:
                findings.add(
                    Finding("orphan-asset", relative_path, "asset is not referenced by public runtime")
                )

    allowed_files = (
        approved_pages
        | ALLOWED_REPOSITORY_FILES
        | reachable_runtime
        | referenced_assets
    )
    for relative_path in tracked - allowed_files:
        findings.add(
            Finding(
                "unapproved-file",
                relative_path,
                "tracked path is outside the explicit public repository allowlist",
            )
        )

    return sorted(findings)


def tracked_files(root: Path) -> list[str]:
    result = subprocess.run(
        ["git", "ls-files", "-z"],
        cwd=root,
        check=True,
        capture_output=True,
    )
    return [path.decode("utf-8") for path in result.stdout.split(b"\0") if path]


def main() -> int:
    root = Path(__file__).resolve().parents[1]
    files = tracked_files(root)
    findings = audit_repository(root, files)
    if findings:
        print(f"Repository check failed with {len(findings)} finding(s):", file=sys.stderr)
        for finding in findings:
            print(f"- {finding}", file=sys.stderr)
        return 1

    asset_count = sum(
        1
        for relative_path in files
        if PurePosixPath(relative_path).suffix.lower() in ASSET_SUFFIXES
    )
    print(
        f"Repository check passed: {len(files)} tracked files, "
        f"{len(DEFAULT_PUBLIC_PAGES)} public pages, {asset_count} assets."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
