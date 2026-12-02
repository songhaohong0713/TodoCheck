import json

from app.updates import RELEASES_PAGE, Release, UpdateChecker, newer_release, parse_version


def _payload(tag, **extra):
    return json.dumps({"tag_name": tag, "html_url": "https://github.com/x/y/releases/tag/" + tag, **extra}).encode()


def test_parse_version():
    assert parse_version("v1.2.3") == (1, 2, 3)
    assert parse_version("0.10.0") == (0, 10, 0)
    assert parse_version("v1.2") is None
    assert parse_version("nightly") is None


def test_only_strictly_newer_releases_count():
    assert newer_release(_payload("v0.3.0"), "0.2.0") == Release(
        "0.3.0", "https://github.com/x/y/releases/tag/v0.3.0"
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
