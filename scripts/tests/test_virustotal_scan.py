"""Tests for the VirusTotal scan of a release, against a stand-in for its API."""

# cspell:ignore apikey

from __future__ import annotations

import email.message
import io
import json
import urllib.error
import urllib.request
from pathlib import Path
from typing import TYPE_CHECKING, Any
from unittest.mock import patch

import pytest
import virustotal_scan
import yaml
from run_overnight_desktop import windows_job
from virustotal_scan import (
    FLAGGED,
    LEAST_VERDICTS,
    NO_RESULT,
    PASSED,
    Flag,
    ScanError,
    VirusTotal,
    judge,
    main,
    report,
)

if TYPE_CHECKING:
    from collections.abc import Iterator

KEY = "not-a-real-key"
UPLOAD_URL = "https://www.virustotal.com/_ah/upload/one-use"
SHA256_OF_APP = "a172cedcae47474b615c54d510a5d84a8dea3032e958587430b413538be3f333"
BUILD_WORKFLOW = Path(__file__).resolve().parents[2] / ".github" / "workflows" / "build.yml"

ENGINES = 70

Results = dict[str, dict[str, Any]]


def _results(quiet: int = ENGINES, **flags: str) -> Results:
    """Return `quiet` engines finding nothing, Microsoft among them, and those in `flags`."""
    clean = {"category": "undetected", "result": None}
    found: Results = {f"Engine{n}": dict(clean) for n in range(quiet - 1)}
    found["Microsoft"] = dict(clean)
    found.update(
        {engine: {"category": "malicious", "result": name} for engine, name in flags.items()}
    )
    return found


class FakeApi:
    """Answers requests in turn and keeps them; an exception in the list is raised."""

    def __init__(self, *answers: object) -> None:
        self.answers = list(answers)
        self.requests: list[urllib.request.Request] = []

    def __call__(self, request: urllib.request.Request, timeout: float) -> io.BytesIO:
        assert timeout > 0
        self.requests.append(request)
        answer = self.answers.pop(0)
        if isinstance(answer, Exception):
            raise answer
        if isinstance(answer, bytes):
            return io.BytesIO(answer)
        return io.BytesIO(json.dumps({"data": answer}).encode())


def _analysis(status: str, results: Results | None = None) -> dict[str, Any]:
    return {"attributes": {"status": status, "results": results or {}}}


def _http_error(code: int) -> urllib.error.HTTPError:
    return urllib.error.HTTPError(UPLOAD_URL, code, "why", email.message.Message(), None)


class Clock:
    """A clock that only sleeping moves."""

    def __init__(self) -> None:
        self.now = 0.0

    def sleep(self, seconds: float) -> None:
        self.now += seconds


@pytest.fixture(autouse=True)
def clock() -> Iterator[Clock]:
    """Stop every test from really waiting."""
    stopped = Clock()
    with (
        patch.object(virustotal_scan.time, "sleep", stopped.sleep),
        patch.object(virustotal_scan.time, "monotonic", lambda: stopped.now),
    ):
        yield stopped


@pytest.fixture
def app(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Return a file to scan, with the key set."""
    monkeypatch.setenv("VT_API_KEY", f" {KEY}\n")
    path = tmp_path / "app.exe"
    path.write_bytes(b"app")
    return path


def _serve(api: FakeApi) -> Any:  # noqa: ANN401 (a patcher)
    return patch.object(virustotal_scan.urllib.request, "urlopen", api)


class TestJudge:
    def test_no_flags_passes(self) -> None:
        verdict = judge(_results())
        assert verdict.passed
        assert verdict.flags == ()
        assert verdict.engines == ENGINES
        assert verdict.silent == ()

    def test_two_flags_pass_and_are_listed_in_order(self) -> None:
        verdict = judge(_results(zed="ml.score", Trap="Generic"))
        assert verdict.passed
        assert verdict.flags == (
            Flag("Trap", "malicious", "Generic"),
            Flag("zed", "malicious", "ml.score"),
        )

    def test_three_flags_fail(self) -> None:
        assert not judge(_results(a="x", b="x", c="x")).passed

    def test_microsoft_alone_fails(self) -> None:
        verdict = judge(_results(Microsoft="Program:Win32/Wacapew.C!ml"))
        assert not verdict.passed
        assert verdict.decisive == ("Microsoft",)

    def test_suspicious_is_a_flag_and_its_missing_name_is_said(self) -> None:
        results = _results() | {"Odd": {"category": "suspicious", "result": None}}
        assert judge(results).flags == (Flag("Odd", "suspicious", "no name"),)

    @pytest.mark.parametrize("category", ["timeout", "failure", "type-unsupported"])
    def test_an_engine_without_a_verdict_is_not_counted(self, category: str) -> None:
        results = _results() | {"Microsoft": {"category": category, "result": None}}
        verdict = judge(results)
        assert verdict.passed
        assert verdict.engines == ENGINES - 1
        assert verdict.silent == ("Microsoft",)

    def test_the_fewest_verdicts_that_count(self) -> None:
        assert judge(_results(quiet=LEAST_VERDICTS)).passed
        with pytest.raises(ScanError, match=f"only {LEAST_VERDICTS - 1} engines"):
            judge(_results(quiet=LEAST_VERDICTS - 1))

    def test_a_name_cannot_break_out_of_its_line(self) -> None:
        verdict = judge(_results(a="x|y\n::error::[z](http://a)`"))
        assert verdict.flags[0].name == "x?y?::error::?z?(http://a)?"


class TestReport:
    def test_a_clean_file(self) -> None:
        text = report("app.exe", "abc", judge(_results()))
        assert text == (
            "## VirusTotal: app.exe passed\n\n0 of 70 engines flag it. "
            "[Full report](https://www.virustotal.com/gui/file/abc)\n"
        )

    def test_a_few_flags_are_listed_with_a_word_to_read_them(self) -> None:
        text = report("app.exe", "abc", judge(_results(Trap="ml.score")))
        assert "app.exe passed" in text
        assert "| Trap | malicious | ml.score |" in text
        assert "read the names" in text
        assert "Do not publish" not in text

    def test_many_flags_say_not_to_publish(self) -> None:
        text = report("app.exe", "abc", judge(_results(a="x", b="x", c="x")))
        assert "app.exe FLAGGED" in text
        assert "Do not publish until you know why: 3 or more engines flag it." in text

    def test_microsoft_is_named_as_the_reason(self) -> None:
        text = report("app.exe", "abc", judge(_results(Microsoft="x")))
        assert "know why: Microsoft flags it." in text

    def test_silence_from_microsoft_is_said(self) -> None:
        results = _results()
        del results["Microsoft"]
        assert "No verdict from: Microsoft." in report("app.exe", "abc", judge(results))


class TestScan:
    def test_a_passing_scan(
        self, app: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        summary = tmp_path / "summary.md"
        summary.write_text("before\n", encoding="utf-8")
        api = FakeApi(
            UPLOAD_URL,
            {"id": "an/id=="},
            _analysis("queued"),
            _analysis("completed", _results(Trap="ml.score")),
        )
        with _serve(api):
            assert main([str(app), "--summary", str(summary)]) == PASSED

        assert [(r.get_method(), r.full_url) for r in api.requests] == [
            ("GET", "https://www.virustotal.com/api/v3/files/upload_url"),
            ("POST", UPLOAD_URL),
            *[("GET", "https://www.virustotal.com/api/v3/analyses/an/id%3D%3D")] * 2,
        ]
        assert {r.get_header("X-apikey") for r in api.requests} == {KEY}
        written = summary.read_text(encoding="utf-8")
        assert written.startswith("before\n## VirusTotal: app.exe passed")
        assert SHA256_OF_APP in written
        out = capsys.readouterr().out
        assert "1 of 71 engines flag it" in out
        assert "Waiting for the scan: queued" in out
        assert KEY not in out + written

    def test_the_upload_is_one_file_field_of_a_form(self, app: Path) -> None:
        api = FakeApi(UPLOAD_URL, {"id": "1"})
        with _serve(api):
            assert VirusTotal(KEY).upload(app) == "1"
        sent = api.requests[1]
        header = sent.get_header("Content-type")
        assert header is not None
        message = email.message_from_bytes(
            b"Content-Type: " + header.encode() + b"\r\n\r\n" + bytes(sent.data)  # ty: ignore[invalid-argument-type]
        )
        _whole, part = message.walk()
        assert part.get_param("name", header="Content-Disposition") == "file"
        assert part.get_filename() == "app.exe"
        assert part.get_payload(decode=True) == b"app"

    def test_a_flagged_scan(self, app: Path) -> None:
        api = FakeApi(UPLOAD_URL, {"id": "1"}, _analysis("completed", _results(Microsoft="x")))
        with _serve(api):
            assert main([str(app)]) == FLAGGED

    @pytest.mark.parametrize(
        "fault", [_http_error(429), _http_error(503), urllib.error.URLError("down"), TimeoutError()]
    )
    def test_a_passing_fault_while_waiting_is_asked_again(
        self, app: Path, fault: Exception
    ) -> None:
        api = FakeApi(UPLOAD_URL, {"id": "1"}, fault, _analysis("completed", _results()))
        with _serve(api):
            assert main([str(app)]) == PASSED

    def test_a_refusal_while_waiting_ends_it(
        self, app: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        api = FakeApi(UPLOAD_URL, {"id": "1"}, _http_error(401))
        with _serve(api):
            assert main([str(app)]) == NO_RESULT
        assert "No result: VirusTotal answered 401 (why)." in capsys.readouterr().out

    def test_a_scan_that_never_finishes_is_given_up(
        self, app: Path, clock: Clock, capsys: pytest.CaptureFixture[str]
    ) -> None:
        api = FakeApi(UPLOAD_URL, {"id": "1"}, *[_analysis("queued")] * 100)
        with _serve(api):
            assert main([str(app)]) == NO_RESULT
        assert clock.now == 30 * 60
        assert "did not finish in 30 minutes (last: queued)" in capsys.readouterr().out

    def test_the_waiting_keeps_to_four_requests_a_minute(self, app: Path, clock: Clock) -> None:
        polls = [*[_analysis("queued")] * 3, _analysis("completed", _results())]
        with _serve(FakeApi(UPLOAD_URL, {"id": "1"}, *polls)):
            main([str(app)])
        assert clock.now / len(polls) >= 60 / 4

    def test_an_answer_that_is_not_json(self, app: Path) -> None:
        with _serve(FakeApi(b"<html>")):
            assert main([str(app)]) == NO_RESULT

    @pytest.mark.parametrize(
        "url",
        [
            "http://www.virustotal.com/_ah/upload/x",
            "https://example.com/x",
            "https://notvirustotal.com/x",
        ],
    )
    def test_the_key_is_sent_nowhere_else(self, app: Path, url: str) -> None:
        api = FakeApi(url)
        with _serve(api):
            assert main([str(app)]) == NO_RESULT
        assert len(api.requests) == 1

    def test_no_key(
        self,
        app: Path,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        monkeypatch.setenv("VT_API_KEY", "")
        summary = tmp_path / "summary.md"
        api = FakeApi()
        with _serve(api):
            assert main([str(app), "--summary", str(summary)]) == NO_RESULT
        assert api.requests == []
        written = summary.read_text(encoding="utf-8")
        assert "app.exe NOT SCANNED" in written
        assert "VT_API_KEY is not set" in written

    def test_no_file(self, app: Path) -> None:
        with _serve(FakeApi()):
            assert main([str(app.with_name("missing"))]) == NO_RESULT


class TestWorkflow:
    def test_the_overnight_run_does_not_take_the_scan_for_the_build(self) -> None:
        workflow = yaml.safe_load(BUILD_WORKFLOW.read_text(encoding="utf-8"))
        scan = workflow["jobs"]["virustotal"]
        assert windows_job([{"name": scan["name"]}]) is None
