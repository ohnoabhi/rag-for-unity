"""Milestone 1: acquire raw documentation and write the corpus manifest.

Reads a corpus config (configs/corpus_m1.json), collects each listed page from
one of two sources, and records where every byte came from:

  archive  -> copied out of Unity's official offline ZIP (Manual + Scripting API)
  http     -> fetched from an allowlisted docs URL (package docs, e.g. Addressables)

Outputs
  data/raw/<topic>/<document_id>.html      raw bytes, local only (gitignored)
  data/manifest.jsonl                      one Document record per collected page
  reports/acquisition_<corpus_id>.md       what was collected, skipped or failed

Re-running is incremental: a page whose bytes hash the same as last time is left
alone, so its acquisition_date stays the date its content was first seen.
Nothing is dropped silently: every config entry ends up either in the manifest
or in the report's problem list.

Usage:  python scripts/acquire.py configs/corpus_m1.json
"""

from __future__ import annotations

import hashlib
import json
import re
import sys
import time
import urllib.error
import urllib.request
import zipfile
from datetime import date
from html import unescape
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
USER_AGENT = "rag-for-unity-learning-project/0.1 (curated allowlist, rate limited)"
HTTP_DELAY_SECONDS = 1.5  # be polite: one request every 1.5 s


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def extract_title(html: str) -> str:
    """Page title from <h1>, falling back to <title>. Good enough for a manifest;
    real parsing is milestone 2's job."""
    for pattern in (r"<h1[^>]*>(.*?)</h1>", r"<title[^>]*>(.*?)</title>"):
        m = re.search(pattern, html, re.S | re.I)
        if m:
            text = re.sub(r"<[^>]+>", "", m.group(1))
            return " ".join(unescape(text).split())
    return ""


def extract_canonical(html: str) -> str | None:
    """The page's own <link rel="canonical"> URL, if it declares one."""
    m = re.search(r'<link[^>]*rel="canonical"[^>]*href="([^"]+)"', html, re.I)
    return m.group(1) if m else None


def fetch_http(url: str) -> tuple[bytes, str]:
    """Return (body, final_url). final_url differs from url if we were redirected."""
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=30) as resp:
        return resp.read(), resp.geturl()


def load_previous_manifest(path: Path) -> dict[str, dict]:
    if not path.exists():
        return {}
    records = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            rec = json.loads(line)
            records[rec["document_id"]] = rec
    return records


def main(config_path: str) -> int:
    config = json.loads(Path(config_path).read_text(encoding="utf-8"))
    corpus_id = config["corpus_id"]
    engine_version = config["engine_version"]
    archive_cfg = config["archive"]
    manifest_path = ROOT / "data" / "manifest.jsonl"
    report_path = ROOT / "reports" / f"acquisition_{corpus_id}.md"
    today = date.today().isoformat()

    previous = load_previous_manifest(manifest_path)
    records: list[dict] = []
    problems: list[str] = []  # missing files, failed fetches, redirects, duplicates
    stats = {"new": 0, "changed": 0, "unchanged": 0}
    seen_hashes: dict[str, str] = {}  # sha256 -> document_id, for dedup
    seen_ids: set[str] = set()

    archive_path = ROOT / archive_cfg["path"]
    archive = zipfile.ZipFile(archive_path) if archive_path.exists() else None
    if archive is None:
        problems.append(f"Archive not found: {archive_cfg['path']} (all archive sources skipped)")
    archive_sha = sha256(archive_path.read_bytes()) if archive else None

    last_http = 0.0
    for src in config["sources"]:
        doc_id = src["document_id"]
        if doc_id in seen_ids:
            problems.append(f"{doc_id}: duplicate document_id in config, second entry skipped")
            continue
        seen_ids.add(doc_id)

        # --- 1. get the raw bytes --------------------------------------------
        try:
            if src["origin"] == "archive":
                if archive is None:
                    problems.append(f"{doc_id}: skipped, archive missing")
                    continue
                member = archive_cfg["root"] + src["archive_path"]
                try:
                    raw = archive.read(member)
                except KeyError:
                    problems.append(f"{doc_id}: not in archive: {member}")
                    continue
                canonical_url = archive_cfg["url_base"] + src["archive_path"]
                provenance = {"archive_file": archive_cfg["path"], "archive_member": member,
                              "archive_sha256": archive_sha}
            elif src["origin"] == "http":
                wait = HTTP_DELAY_SECONDS - (time.monotonic() - last_http)
                if wait > 0:
                    time.sleep(wait)
                raw, final_url = fetch_http(src["url"])
                last_http = time.monotonic()
                if final_url != src["url"]:
                    # A redirect can silently swap in another version's page.
                    problems.append(f"{doc_id}: redirected {src['url']} -> {final_url}; rejected")
                    continue
                canonical_url = src["url"]
                provenance = {}
            else:
                problems.append(f"{doc_id}: unknown origin {src['origin']!r}")
                continue
        except (urllib.error.URLError, TimeoutError) as exc:
            problems.append(f"{doc_id}: fetch failed: {exc}")
            continue

        # --- 2. sanity checks ------------------------------------------------
        html = raw.decode("utf-8", errors="replace")
        title = extract_title(html)
        if len(raw) < 500 or not title:
            problems.append(f"{doc_id}: looks empty or unparseable ({len(raw)} bytes, title={title!r})")
            continue
        declared = extract_canonical(html)
        if declared and src["origin"] == "archive":
            canonical_url = declared  # trust the page's own canonical over our guess
        if f"/{engine_version}/" not in canonical_url and not src.get("package"):
            problems.append(f"{doc_id}: canonical URL {canonical_url} is not engine {engine_version}; rejected")
            continue
        digest = sha256(raw)
        if digest in seen_hashes:
            problems.append(f"{doc_id}: identical content to {seen_hashes[digest]} (sha256 {digest[:12]}); skipped")
            continue
        seen_hashes[digest] = doc_id

        # --- 3. write raw file + manifest record -----------------------------
        raw_rel = Path("data") / "raw" / src["topic"] / f"{doc_id}.html"
        prev = previous.get(doc_id)
        if prev and prev["sha256"] == digest and (ROOT / raw_rel).exists():
            stats["unchanged"] += 1
            acquisition_date = prev["acquisition_date"]
        else:
            stats["changed" if prev else "new"] += 1
            acquisition_date = today
            (ROOT / raw_rel).parent.mkdir(parents=True, exist_ok=True)
            (ROOT / raw_rel).write_bytes(raw)

        package = src.get("package")  # e.g. {"name": "com.unity.addressables", "version": "2.2.2"}
        records.append({
            "document_id": doc_id,
            "canonical_url": canonical_url,
            "title": title,
            "source_type": src["source_type"],
            "engine_version": engine_version,
            "package_name": package["name"] if package else None,
            "package_version": package["version"] if package else None,
            "topic": src["topic"],
            "acquisition_date": acquisition_date,
            "sha256": digest,
            "raw_path": raw_rel.as_posix(),
            "clean_text_path": None,  # filled in by milestone 2
            "corpus_id": corpus_id,
            **provenance,
        })

    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    with manifest_path.open("w", encoding="utf-8", newline="\n") as f:
        for rec in records:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")

    write_report(report_path, config, records, problems, stats, archive_sha, today)
    print(f"{len(records)} documents in manifest ({stats}); {len(problems)} problems. Report: {report_path.relative_to(ROOT)}")
    return 1 if problems else 0


def write_report(path: Path, config: dict, records: list[dict], problems: list[str],
                 stats: dict, archive_sha: str | None, today: str) -> None:
    by_topic: dict[str, int] = {}
    by_type: dict[str, int] = {}
    for r in records:
        by_topic[r["topic"]] = by_topic.get(r["topic"], 0) + 1
        by_type[r["source_type"]] = by_type.get(r["source_type"], 0) + 1
    lines = [
        f"# Acquisition report: {config['corpus_id']}",
        "",
        f"- Run date: {today}",
        f"- Engine version: {config['engine_version']}",
        f"- Archive: `{config['archive']['path']}` from {config['archive']['download_url']}",
        f"- Archive sha256: `{archive_sha}`" if archive_sha else "- Archive: missing",
        f"- Config entries: {len(config['sources'])}; in manifest: {len(records)}",
        f"- New: {stats['new']}, changed: {stats['changed']}, unchanged: {stats['unchanged']}",
        "",
        "## By topic", "",
        *[f"- {t}: {n}" for t, n in sorted(by_topic.items())],
        "", "## By source type", "",
        *[f"- {t}: {n}" for t, n in sorted(by_type.items())],
        "", "## Problems", "",
        *([f"- {p}" for p in problems] or ["None."]),
        "", "## Documents", "",
        "| document_id | title | source_type | sha256 |",
        "|---|---|---|---|",
        *[f"| {r['document_id']} | {r['title']} | {r['source_type']} | `{r['sha256'][:12]}` |" for r in records],
        "",
    ]
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines), encoding="utf-8", newline="\n")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print(__doc__)
        sys.exit(2)
    sys.exit(main(sys.argv[1]))
