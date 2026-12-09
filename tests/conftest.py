"""Shared fixtures.

The critical one is ``_isolate_diagnostic_logs``: without it every test run
would append to the developer's real ``~/REACHER/LOG/runs`` and leave a live
writer thread behind between tests.
"""

import os

import pytest

from reacher import diagnostics

_LABRYNTH_MISSING = "labrynth checkout not found"

#: Skip reasons that must fail on CI, each with the explanation the failure carries.
_CI_FORBIDDEN_SKIPS = {
    _LABRYNTH_MISSING: (
        "labrynth sibling checkout is missing in CI — this parity test would have been "
        "skipped and reported as passing. Check out Otis-Lab-MUSC/labrynth as a sibling "
        "of the reacher checkout."
    ),
    # The native firmware suites (shock safety, golden traces, end-session outputs) skip
    # without either; CI must build them, not report them green unrun.
    "ArduinoJson source not found": (
        "native firmware tests cannot run in CI without the ArduinoJson source — they would "
        "have been skipped and reported as passing. Set ARDUINOJSON_SRC."
    ),
    "no host c++ compiler": (
        "native firmware tests cannot run in CI without a host C++ compiler — they would "
        "have been skipped and reported as passing. Install one or set REACHER_HOST_CXX."
    ),
}


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item, call):
    """Fail, rather than skip, a test on CI whose skip would hide an unverified contract.

    That is a cross-repo parity test with no labrynth checkout, and a native firmware
    test with no ArduinoJson source or host compiler. A skip there would leave the
    contract unverified while the run still reports green.
    """
    outcome = yield
    report = outcome.get_result()
    if not report.skipped or os.environ.get("CI", "").lower() not in ("1", "true", "yes"):
        return
    longrepr = report.longrepr
    reason = longrepr[2] if isinstance(longrepr, tuple) else str(longrepr)
    explanation = next((text for marker, text in _CI_FORBIDDEN_SKIPS.items() if marker in reason), None)
    if explanation is None:
        return
    report.outcome = "failed"
    report.longrepr = f"{explanation}\n\nOriginal skip: {reason}"


@pytest.fixture(autouse=True)
def _no_browser(monkeypatch):
    """Never let a TestClient's lifespan pop a real browser window.

    ``_resolve_static_dir()`` falls back to ``<cwd>/web/dist`` when
    ``REACHER_STATIC_DIR`` is unset.  Running this suite with the labrynth
    repo root as cwd (e.g. via its venv, `cd labrynth && pytest ../reacher`)
    resolves that fallback to labrynth's built frontend, so every
    ``TestClient(app)`` instantiated across the suite would otherwise open a
    real browser window on this host (Fix: F-browser).
    """
    monkeypatch.setenv("REACHER_NO_BROWSER", "1")


@pytest.fixture(autouse=True)
def _isolate_diagnostic_logs(tmp_path, monkeypatch):
    """Point diagnostic logging at a per-test temp dir and tear it down after.

    Autouse because logging is configured as a side effect of the FastAPI
    lifespan, so any test spinning up a TestClient would otherwise touch the
    real home directory without ever mentioning logging.
    """
    monkeypatch.setenv("REACHER_LOG_DIR", str(tmp_path / "runs"))
    # The kernel's per-session dir (event_log.jsonl etc.) is rooted separately.
    monkeypatch.setenv("REACHER_SESSION_LOG_DIR", str(tmp_path / "sessions"))
    diagnostics.reset_for_tests()
    yield
    diagnostics.reset_for_tests()


@pytest.fixture
def diag_sink(tmp_path):
    """A started sink writing under ``tmp_path``, stopped on teardown."""
    sink = diagnostics.configure_logging(root=str(tmp_path / "runs"), prune=False)
    yield sink
    diagnostics.reset_for_tests()


@pytest.fixture
def read_records(diag_sink):
    """Return a callable that drains the sink and parses its records."""
    import json

    def _read():
        diag_sink.stop()
        try:
            with open(diag_sink.path, encoding="utf-8") as fh:
                return [json.loads(line) for line in fh if line.strip()]
        except FileNotFoundError:
            return []

    return _read
