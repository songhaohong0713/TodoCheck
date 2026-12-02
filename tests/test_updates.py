import json

import pytest

from app.updates import (
    RELEASES_PAGE,
    Release,
    UpdateChecker,
    is_trusted_release_url,
    newer_release,
    parse_version,
)


REPO = "https://github.com/songhaohong0713/TodoCheck"


def _payload(tag, **extra):
    return json.dumps({"tag_name": tag, "html_url": f"{REPO}/releases/tag/{tag}", **extra}).encode()


def test_parse_version():
    assert parse_version("v1.2.3") == (1, 2, 3)
    assert parse_version("0.10.0") == (0, 10, 0)
    assert parse_version("v1.2") is None
    assert parse_version("nightly") is None


def test_only_strictly_newer_releases_count():
    assert newer_release(_payload("v0.3.0"), "0.2.0") == Release(
        "0.3.0", f"{REPO}/releases/tag/v0.3.0"
    )
    assert newer_release(_payload("v0.10.0"), "0.9.9").version == "0.10.0"  # numeric, not text
    assert newer_release(_payload("v0.2.0"), "0.2.0") is None
    assert newer_release(_payload("v0.1.9"), "0.2.0") is None


def test_drafts_prereleases_and_garbage_are_ignored():
    assert newer_release(_payload("v9.0.0", prerelease=True), "0.2.0") is None
    assert newer_release(_payload("v9.0.0", draft=True), "0.2.0") is None
    assert newer_release(b"<html>rate limited</html>", "0.2.0") is None
    assert newer_release(b'{"message": "Not Found"}', "0.2.0") is None


def test_untrusted_url_falls_back_to_release_page():
    payload = json.dumps({"tag_name": "v1.0.0", "html_url": "javascript:alert(1)"}).encode()
    assert newer_release(payload, "0.2.0").url == RELEASES_PAGE


def test_checker_emits_for_newer_release(qapp):
    checker = UpdateChecker("0.2.0")
    seen = []
    checker.update_available.connect(seen.append)
    checker.handle_payload(_payload("v0.2.0"))
    assert seen == []
    checker.handle_payload(_payload("v0.3.1"))
    assert [release.version for release in seen] == ["0.3.1"]
    assert checker.latest.version == "0.3.1"


@pytest.mark.parametrize(
    "url",
    [
        "https://evil.example.com/TodoCheck.dmg",
        "https://github.com/someone-else/TodoCheck/releases/tag/v1.0.0",
        "https://github.com.evil.example/songhaohong0713/TodoCheck/releases",
        "https://github.com@evil.example/songhaohong0713/TodoCheck/",
        "https://user:pw@github.com/songhaohong0713/TodoCheck/releases",
        "https://github.com:8443/songhaohong0713/TodoCheck/releases",
        "http://github.com/songhaohong0713/TodoCheck/releases",
        "https://github.com/songhaohong0713/TodoCheckEvil/releases",
        "https://github.com/songhaohong0713/TodoCheck/../evil/releases",
        "https://github.com/songhaohong0713/TodoCheck/releases/../../../evil/TodoCheck",
        "https://github.com/songhaohong0713/TodoCheck/%2e%2e/evil/releases",
        "https://github.com/songhaohong0713/TodoCheck/..%2fevil/releases",
        "https://github.com/songhaohong0713/TodoCheck/./releases",
        "javascript:alert(1)",
        None,
    ],
)
def test_release_links_outside_this_repository_fall_back(url):
    assert not is_trusted_release_url(url)
    payload = json.dumps({"tag_name": "v1.0.0", "html_url": url}).encode()
    assert newer_release(payload, "0.2.0").url == RELEASES_PAGE


def test_release_links_inside_this_repository_are_kept():
    url = f"{REPO}/releases/tag/v1.0.0"
    assert is_trusted_release_url(url)
    payload = json.dumps({"tag_name": "v1.0.0", "html_url": url}).encode()
    assert newer_release(payload, "0.2.0").url == url
