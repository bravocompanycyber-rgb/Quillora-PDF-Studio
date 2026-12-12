"""Optional standards-based WebDAV workspace for remote document sharing.

Credentials are stored through the operating-system keyring (Windows Credential
Manager when available), never in the JSON settings file. HTTPS is mandatory.
Uploads use ETags for optimistic concurrency and shared review comments.
"""
from __future__ import annotations

import json
from pathlib import Path
from urllib.parse import quote, unquote, urlsplit, urlunsplit
import uuid
import xml.etree.ElementTree as ET

import requests

from core.config import DATA_DIR
from core.safe_io import atomic_output_path, validate_input_file


SERVICE_NAME = "BravoCompany.Quillora.WebDAV"
SETTINGS_PATH = DATA_DIR / "webdav_workspace.json"
TIMEOUT = (10, 60)


def _safe_remote_name(name: str) -> str:
    value = str(name).strip()
    if not value or value in {".", ".."} or "/" in value or "\\" in value or len(value) > 180:
        raise ValueError("Remote filename must be a simple name without path separators.")
    return value


def _normalise_url(url: str) -> str:
    parts = urlsplit(str(url).strip())
    if parts.scheme.lower() != "https" or not parts.hostname or parts.username or parts.password:
        raise ValueError("Use an HTTPS WebDAV URL without embedded username or password.")
    if parts.query or parts.fragment:
        raise ValueError("WebDAV base URL cannot contain a query string or fragment.")
    return urlunsplit(("https", parts.netloc, parts.path.rstrip("/"), "", ""))


def configure_workspace(url: str, username: str, password: str, remote_folder: str = "/Quillora") -> dict:
    """Store non-secret settings in app data and password in the OS keyring."""
    base = _normalise_url(url)
    user = str(username).strip()
    secret = str(password)
    if not user or not secret:
        raise ValueError("A WebDAV username and password are required.")
    folder = "/" + "/".join(part for part in str(remote_folder).split("/") if part and part not in {".", ".."})
    try:
        import keyring
        keyring.set_password(SERVICE_NAME, f"{base}|{user}", secret)
    except Exception as exc:
        raise RuntimeError("The operating-system credential store is unavailable; no password was saved.") from exc
    SETTINGS_PATH.parent.mkdir(parents=True, exist_ok=True)
    with atomic_output_path(SETTINGS_PATH) as temporary:
        temporary.write_text(json.dumps({
            "url": base, "username": user, "remote_folder": folder
        }, indent=2), encoding="utf-8")
    return {"configured": True, "url": base, "username": user, "remote_folder": folder}


def workspace_status() -> dict:
    if not SETTINGS_PATH.exists():
        return {"configured": False}
    try:
        data = json.loads(SETTINGS_PATH.read_text(encoding="utf-8"))
        base = _normalise_url(data["url"])
        username = str(data["username"]).strip()
        folder = str(data.get("remote_folder", "/Quillora"))
        if not username or not folder.startswith("/") or chr(92) in folder or ".." in folder.split("/"):
            raise ValueError("Invalid workspace settings.")
        return {"configured": True, "url": base, "username": username,
                "remote_folder": folder}
    except Exception:
        return {"configured": False, "error": "Workspace settings are invalid."}


class WebDAVWorkspace:
    def __init__(self, session=None):
        self.settings = workspace_status()
        if not self.settings.get("configured"):
            raise RuntimeError("Configure a WebDAV workspace first.")
        self.session = session or requests.Session()
        try:
            import keyring
            self.password = keyring.get_password(
                SERVICE_NAME, f"{self.settings['url']}|{self.settings['username']}"
            )
        except Exception as exc:
            raise RuntimeError("The operating-system credential store could not be read.") from exc
        if not self.password:
            raise RuntimeError("The saved WebDAV password is missing; configure the workspace again.")
        self.base = self.settings["url"]
        self.root = self.settings.get("remote_folder", "/Quillora")

    def _url(self, relative=""):
        parts = [quote(p, safe="") for p in (self.root + "/" + str(relative)).split("/") if p]
        return self.base + "/" + "/".join(parts)

    def _request(self, method, relative="", **kwargs):
        headers = dict(kwargs.pop("headers", {}) or {})
        headers["User-Agent"] = "Quillora-PDF-Studio"
        response = self.session.request(
            method, self._url(relative), auth=(self.settings["username"], self.password),
            headers=headers, timeout=TIMEOUT, allow_redirects=False, **kwargs
        )
        if 300 <= response.status_code < 400:
            raise RuntimeError("The WebDAV server redirected the request; redirects are blocked for credential safety.")
        return response

    def connect(self):
        response = self._request("OPTIONS")
        if response.status_code >= 400:
            raise RuntimeError(f"WebDAV connection failed (HTTP {response.status_code}).")
        return {"connected": True, "server": self.base, "status": response.status_code}

    def list_documents(self):
        body = b'<?xml version="1.0"?><d:propfind xmlns:d="DAV:"><d:prop><d:getetag/><d:getcontentlength/><d:getlastmodified/><d:resourcetype/></d:prop></d:propfind>'
        response = self._request("PROPFIND", headers={"Depth": "1", "Content-Type": "application/xml"}, data=body)
        if response.status_code not in (200, 207):
            raise RuntimeError(f"WebDAV listing failed (HTTP {response.status_code}).")
        root = ET.fromstring(response.content)
        rows = []
        for item in root.findall(".//{DAV:}response"):
            href = item.findtext("{DAV:}href", "")
            prop = item.find(".//{DAV:}prop")
            if prop is None:
                continue
            resource = prop.find("{DAV:}resourcetype")
            if resource is not None and resource.find("{DAV:}collection") is not None:
                continue
            name = _safe_remote_name(unquote(href.rstrip("/").split("/")[-1]))
            if name:
                rows.append({
                    "name": name,
                    "etag": prop.findtext("{DAV:}getetag"),
                    "size": int(prop.findtext("{DAV:}getcontentlength", "0") or 0),
                    "modified": prop.findtext("{DAV:}getlastmodified"),
                })
        return rows

    def upload(self, local_file, remote_name=None, expected_etag=None):
        source = validate_input_file(local_file)
        name = _safe_remote_name(remote_name or source.name)
        headers = {"Content-Type": "application/octet-stream"}
        if expected_etag:
            headers["If-Match"] = str(expected_etag)
        else:
            headers["If-None-Match"] = "*"
        with source.open("rb") as stream:
            response = self._request("PUT", name, headers=headers, data=stream)
        if response.status_code in (409, 412):
            raise RuntimeError("Remote document changed or already exists. Download the latest version before retrying.")
        if response.status_code not in (200, 201, 204):
            raise RuntimeError(f"WebDAV upload failed (HTTP {response.status_code}).")
        return {"name": name, "etag": response.headers.get("ETag"), "bytes": source.stat().st_size}

    def download(self, remote_name, destination):
        name = _safe_remote_name(remote_name)
        target = Path(destination).expanduser().resolve()
        if target.exists() and target.is_dir():
            raise IsADirectoryError(target)
        response = self._request("GET", name, stream=True)
        if response.status_code == 404:
            raise FileNotFoundError(f"Remote document not found: {name}")
        if response.status_code != 200:
            raise RuntimeError(f"WebDAV download failed (HTTP {response.status_code}).")
        with atomic_output_path(target) as temporary:
            with temporary.open("wb") as stream:
                for chunk in response.iter_content(chunk_size=1024 * 256):
                    if chunk:
                        stream.write(chunk)
        return {"path": str(target), "etag": response.headers.get("ETag"), "bytes": target.stat().st_size}

    def add_review_comment(self, remote_name, comment, author):
        """Append a lightweight sidecar review comment using ETag conflict checks."""
        name = _safe_remote_name(remote_name) + ".review.json"
        text = str(comment).strip()
        who = str(author).strip()[:100]
        if not text or len(text) > 5000 or not who:
            raise ValueError("Review comment and author are required; comments are limited to 5,000 characters.")
        current = []
        etag = None
        response = self._request("GET", name)
        if response.status_code == 200:
            try:
                current = response.json()
                etag = response.headers.get("ETag")
            except Exception as exc:
                raise RuntimeError("The existing review file is not valid JSON.") from exc
        elif response.status_code != 404:
            raise RuntimeError(f"Could not read review comments (HTTP {response.status_code}).")
        if not isinstance(current, list):
            raise RuntimeError("The remote review file has an unexpected format.")
        current.append({"id": uuid.uuid4().hex, "author": who, "comment": text})
        headers = {"Content-Type": "application/json"}
        headers["If-Match" if etag else "If-None-Match"] = etag or "*"
        saved = self._request("PUT", name, headers=headers, data=json.dumps(current, ensure_ascii=False).encode("utf-8"))
        if saved.status_code in (409, 412):
            raise RuntimeError("Another reviewer updated the comments. Reload and try again.")
        if saved.status_code not in (200, 201, 204):
            raise RuntimeError(f"Could not save review comment (HTTP {saved.status_code}).")
        return {"name": name, "comments": len(current), "etag": saved.headers.get("ETag")}
