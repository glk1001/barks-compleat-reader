#!/usr/bin/env python3
"""Scan a file on VirusTotal and judge what its engines say.

The app is unsigned and unpacks itself, which a few engines' machine-learning models
score as suspicious whatever it holds: v1.0.0-alpha.17 had one such flag of about
seventy engines. One or two are listed and pass. The scan fails when ``FLAG_LIMIT``
engines flag the file, or when one of ``DECISIVE_ENGINES`` does, as Defender would then
probably block the download for users. A pass is not a reason to skip reading the names:
a single engine naming specific malware is worth a look.

Run by the scan job of ``.github/workflows/build.yml`` on a release tag, after the draft
release is made, and by hand on any file:

    uv run --env-file .env.runtime scripts/virustotal_scan.py FILE

``VT_API_KEY`` must hold a VirusTotal key (a free one will do: four requests a minute).
The file is uploaded, and VirusTotal shares what it is given and publishes the result, so
scan only what is, or is about to be, public. Only the standard library is used, so the
job needs no ``uv sync``.

Usage: virustotal_scan.py FILE [--summary FILE]. Exits 0 when it passes, 1 when it is
flagged, and 2 when there is no result to judge.
"""

# cspell:ignore apikey

from __future__ import annotations

import argparse
import hashlib
import http.client
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

API_KEY_VARIABLE = "VT_API_KEY"
API_URL = "https://www.virustotal.com/api/v3"
REPORT_URL = "https://www.virustotal.com/gui/file/{sha256}"

FLAG_LIMIT = 3
DECISIVE_ENGINES = frozenset({"Microsoft"})
# A scan most engines sat out would pass for want of anyone to flag the file.
LEAST_VERDICTS = 30

PASSED = 0
FLAGGED = 1
NO_RESULT = 2

_FLAGS = frozenset({"malicious", "suspicious"})
_VERDICTS = _FLAGS | {"harmless", "undetected"}

# A free key may make four requests a minute.
_POLL_SECONDS = 30
_WAIT_SECONDS = 30 * 60
_REQUEST_TIMEOUT_SECONDS = 60
_UPLOAD_TIMEOUT_SECONDS = 10 * 60
# Worth asking again: over the rate, or a fault at their end.
_TOO_MANY_REQUESTS = 429
_SERVER_ERROR = 500


class ScanError(Exception):
    """There is no result to judge."""


class _PassingError(ScanError):
    """A request failed in a way that asking again may mend."""


@dataclass(frozen=True, slots=True)
class Flag:
    """One engine's word against the file."""

    engine: str
    category: str
    name: str


@dataclass(frozen=True, slots=True)
class Verdict:
    """What the engines said, and whether the file passes."""

    flags: tuple[Flag, ...]
    engines: int
    silent: tuple[str, ...]

    @property
    def decisive(self) -> tuple[str, ...]:
        """The engines that flag the file and fail it alone."""
        return tuple(flag.engine for flag in self.flags if flag.engine in DECISIVE_ENGINES)

    @property
    def passed(self) -> bool:
        """Whether the flags are few, and none is decisive."""
        return len(self.flags) < FLAG_LIMIT and not self.decisive


def judge(results: Mapping[str, Mapping[str, Any]]) -> Verdict:
    """Judge a finished analysis.

    Args:
        results: The analysis's ``results``: each engine's entry, by its name.

    Returns:
        The flags in order of engine, how many engines gave a verdict, and which of
        ``DECISIVE_ENGINES`` gave none (it timed out, or was not asked).

    Raises:
        ScanError: Too few engines gave a verdict for a pass to mean anything.

    """
    verdicts = {
        engine: entry for engine, entry in results.items() if entry.get("category") in _VERDICTS
    }
    if len(verdicts) < LEAST_VERDICTS:
        msg = f"only {len(verdicts)} engines gave a verdict, fewer than {LEAST_VERDICTS}"
        raise ScanError(msg)
    flags = tuple(
        Flag(_plain(engine), str(entry["category"]), _plain(entry.get("result") or "no name"))
        for engine, entry in sorted(verdicts.items(), key=lambda item: item[0].lower())
        if entry["category"] in _FLAGS
    )
    return Verdict(flags, len(verdicts), tuple(sorted(DECISIVE_ENGINES - verdicts.keys())))


def _plain(text: object) -> str:
    """Return another's text fit for one line of a log or a Markdown table."""
    return re.sub(r"[^\w .,:;/+()!@#-]", "?", str(text), flags=re.ASCII)[:120]


def report(name: str, sha256: str, verdict: Verdict) -> str:
    """Return the result as Markdown that reads as well in a log."""
    count = len(verdict.flags)
    link = REPORT_URL.format(sha256=sha256)
    lines = [
        f"## VirusTotal: {name} {'passed' if verdict.passed else 'FLAGGED'}",
        "",
        f"{count} of {verdict.engines} engines flag it. [Full report]({link})",
    ]
    if verdict.flags:
        lines += ["", "| Engine | Says | Name |", "|---|---|---|"]
        lines += [f"| {flag.engine} | {flag.category} | {flag.name} |" for flag in verdict.flags]
    if verdict.silent:
        lines += ["", f"No verdict from: {', '.join(verdict.silent)}."]
    if not verdict.passed:
        why = (
            f"{', '.join(verdict.decisive)} flags it"
            if verdict.decisive
            else f"{FLAG_LIMIT} or more engines flag it"
        )
        lines += ["", f"Do not publish until you know why: {why}."]
    elif verdict.flags:
        lines += ["", "Few enough to be the usual false positives, but read the names."]
    return "\n".join(lines) + "\n"


class VirusTotal:
    """The few calls a scan needs of VirusTotal's API."""

    def __init__(self, api_key: str) -> None:
        """Keep the key, which every request carries."""
        self._api_key = api_key

    def upload(self, path: Path) -> str:
        """Upload a file for scanning and return its analysis's id.

        Raises:
            ScanError: The upload is refused or cannot be made.

        """
        # Files over 32 MB, as the app is, must go to an address asked for first; it
        # takes smaller ones too.
        url = str(self._data("GET", f"{API_URL}/files/upload_url"))
        boundary = uuid.uuid4().hex
        head = (
            f"--{boundary}\r\n"
            f'Content-Disposition: form-data; name="file"; filename="{_plain(path.name)}"\r\n'
            "Content-Type: application/octet-stream\r\n\r\n"
        )
        body = head.encode() + path.read_bytes() + f"\r\n--{boundary}--\r\n".encode()
        data = self._data(
            "POST", url, body=body, content_type=f"multipart/form-data; boundary={boundary}"
        )
        return str(data["id"])

    def results(self, analysis_id: str) -> Mapping[str, Mapping[str, Any]]:
        """Wait for an analysis to finish and return each engine's entry.

        Raises:
            ScanError: It did not finish in time, or cannot be read.

        """
        deadline = time.monotonic() + _WAIT_SECONDS
        status = "unknown"
        while time.monotonic() < deadline:
            time.sleep(_POLL_SECONDS)
            try:
                data = self._data("GET", f"{API_URL}/analyses/{urllib.parse.quote(analysis_id)}")
            except _PassingError as error:
                status = str(error)
            else:
                status = data["attributes"]["status"]
                if status == "completed":
                    return data["attributes"]["results"]
            _say(f"Waiting for the scan: {status}")
        msg = f"the scan did not finish in {_WAIT_SECONDS // 60} minutes (last: {status})"
        raise ScanError(msg)

    def _data(
        self, method: str, url: str, *, body: bytes | None = None, content_type: str | None = None
    ) -> Any:  # noqa: ANN401 (the API's JSON: an address, or an object)
        parts = urllib.parse.urlsplit(url)
        host = parts.hostname or ""
        if parts.scheme != "https" or not f".{host}".endswith(".virustotal.com"):
            msg = f"refusing to send the key to {parts.scheme}://{host}"
            raise ScanError(msg)
        headers = {"x-apikey": self._api_key, "Accept": "application/json"}
        if content_type is not None:
            headers["Content-Type"] = content_type
        request = urllib.request.Request(url, data=body, headers=headers, method=method)  # noqa: S310
        timeout = _REQUEST_TIMEOUT_SECONDS if body is None else _UPLOAD_TIMEOUT_SECONDS
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:  # noqa: S310
                return json.load(response)["data"]
        except urllib.error.HTTPError as error:
            msg = f"VirusTotal answered {error.code} ({error.reason})"
            if error.code == _TOO_MANY_REQUESTS or error.code >= _SERVER_ERROR:
                raise _PassingError(msg) from error
            raise ScanError(msg) from error
        except (OSError, http.client.HTTPException) as error:
            msg = f"VirusTotal cannot be reached: {error}"
            raise _PassingError(msg) from error
        except (ValueError, KeyError, TypeError) as error:
            msg = "VirusTotal's answer is not the JSON expected"
            raise ScanError(msg) from error


def _say(text: str) -> None:
    sys.stdout.write(f"{text}\n")
    sys.stdout.flush()


def main(argv: Sequence[str] | None = None) -> int:
    """Scan the file named on the command line; return the exit code."""
    parser = argparse.ArgumentParser(description="Scan a file on VirusTotal.")
    parser.add_argument("file", type=Path, help="the file to upload")
    parser.add_argument("--summary", type=Path, help="a Markdown file to add the result to")
    args = parser.parse_args(argv)

    try:
        text, code = _scan(args.file)
    except ScanError as error:
        text = f"## VirusTotal: {args.file.name} NOT SCANNED\n\nNo result: {error}.\n"
        code = NO_RESULT
    _say(text)
    if args.summary is not None:
        with args.summary.open("a", encoding="utf-8") as summary:
            summary.write(text)
    return code


def _scan(path: Path) -> tuple[str, int]:
    api_key = os.environ.get(API_KEY_VARIABLE, "").strip()
    if not api_key:
        msg = f"{API_KEY_VARIABLE} is not set"
        raise ScanError(msg)
    if not path.is_file():
        msg = f"there is no file {path}"
        raise ScanError(msg)
    with path.open("rb") as file:
        sha256 = hashlib.file_digest(file, "sha256").hexdigest()
    _say(f"Uploading {path.name} (SHA-256 {sha256})")
    client = VirusTotal(api_key)
    verdict = judge(client.results(client.upload(path)))
    return report(path.name, sha256, verdict), PASSED if verdict.passed else FLAGGED


if __name__ == "__main__":
    sys.exit(main())
