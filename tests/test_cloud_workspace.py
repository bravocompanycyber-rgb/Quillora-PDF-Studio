import io
import pytest

from core import cloud_workspace as cloud


class FakeResponse:
    def __init__(self, status=200, content=b"", headers=None):
        self.status_code = status
        self.content = content
        self.headers = headers or {}
        self.text = content.decode("utf-8", "ignore")
    def iter_content(self, chunk_size=1):
        yield self.content
    def json(self):
        import json
        return json.loads(self.content)


class FakeSession:
    def __init__(self, response):
        self.response = response
        self.calls = []
    def request(self, method, url, **kwargs):
        self.calls.append((method, url, kwargs))
        return self.response


def test_workspace_requires_https_and_safe_names():
    with pytest.raises(ValueError, match="HTTPS"):
        cloud._normalise_url("http://dav.example.com")
    with pytest.raises(ValueError, match="filename"):
        cloud._safe_remote_name("../private.pdf")
    assert cloud._normalise_url("https://dav.example.com/remote.php/dav") == "https://dav.example.com/remote.php/dav"


def test_webdav_upload_uses_etag_precondition(tmp_path, monkeypatch):
    source = tmp_path / "report.pdf"
    source.write_bytes(b"%PDF-sample")
    monkeypatch.setattr(cloud, "workspace_status", lambda: {
        "configured": True, "url": "https://dav.example.com", "username": "reviewer",
        "remote_folder": "/Quillora"
    })
    class Keyring:
        @staticmethod
        def get_password(*args):
            return "secret"
    import sys
    monkeypatch.setitem(sys.modules, "keyring", Keyring)
    session = FakeSession(FakeResponse(204, headers={"ETag": '"v2"'}))
    workspace = cloud.WebDAVWorkspace(session=session)
    result = workspace.upload(source, "report.pdf", '"v1"')
    assert result["etag"] == '"v2"'
    assert session.calls[0][2]["headers"]["If-Match"] == '"v1"'
    assert session.calls[0][2]["allow_redirects"] is False


def test_webdav_upload_detects_concurrent_change(tmp_path, monkeypatch):
    source = tmp_path / "report.pdf"
    source.write_bytes(b"data")
    monkeypatch.setattr(cloud, "workspace_status", lambda: {
        "configured": True, "url": "https://dav.example.com", "username": "reviewer",
        "remote_folder": "/Quillora"
    })
    class Keyring:
        @staticmethod
        def get_password(*args):
            return "secret"
    import sys
    monkeypatch.setitem(sys.modules, "keyring", Keyring)
    workspace = cloud.WebDAVWorkspace(session=FakeSession(FakeResponse(412)))
    with pytest.raises(RuntimeError, match="changed"):
        workspace.upload(source, "report.pdf", '"stale"')


def test_webdav_rejects_redirects(tmp_path, monkeypatch):
    monkeypatch.setattr(cloud, "workspace_status", lambda: {
        "configured": True, "url": "https://dav.example.com", "username": "reviewer",
        "remote_folder": "/Quillora"
    })
    class Keyring:
        @staticmethod
        def get_password(*args):
            return "secret"
    import sys
    monkeypatch.setitem(sys.modules, "keyring", Keyring)
    workspace = cloud.WebDAVWorkspace(session=FakeSession(FakeResponse(302)))
    with pytest.raises(RuntimeError, match="redirected"):
        workspace.connect()
