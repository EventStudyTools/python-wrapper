"""HTTP client for the eventstudytools.com research API.

Uses only the Python standard library.  The API protocol:

1. ``POST /task/create``   (header ``X-Customer-Key``)      -> ``{"token": ...}``
2. ``POST /task/conf``     (header ``X-Task-Key``, JSON)    -> ``true``
3. ``POST /task/content/<file_key>/0``  (raw file bytes)    -> ``true``
4. ``POST /task/commit``   (server-side input validation)   -> ``true``
5. ``POST /task/process``  -> ``{"results": [{url, name, basename, ...}]}``
6. ``GET  <result url>``   (poll until HTTP 200, then save)
"""

from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Dict, List, Optional

from .inputs import ApplicationInput

DEFAULT_BASE_URL = "http://api.eventstudytools.com"


class EventStudyError(RuntimeError):
    """Raised when the API reports an error or a step fails."""


@dataclass
class ResultFile:
    """One result file announced by ``/task/process``."""

    url: str
    name: str
    basename: str
    ext: str
    content_type: str = ""

    #: local path after :meth:`EventStudyAPI.download_results`
    local_path: Optional[str] = None


class EventStudyAPI:
    """Client for one event-study task on the eventstudytools API.

    :param api_key: your API key; falls back to the ``EST_API_KEY``
        environment variable.
    :param base_url: API server (default ``http://api.eventstudytools.com``).
    """

    def __init__(self, api_key: Optional[str] = None,
                 base_url: str = DEFAULT_BASE_URL) -> None:
        self.api_key = api_key or os.environ.get("EST_API_KEY")
        if not self.api_key:
            raise EventStudyError(
                "No API key. Pass api_key= or set the EST_API_KEY "
                "environment variable. Keys: "
                "https://www.eventstudytools.com/api-key")
        self.base_url = base_url.rstrip("/")
        self.token: Optional[str] = None
        self.result_files: List[ResultFile] = []

    # ------------------------------------------------------------------ http
    def _request(self, url: str, method: str = "GET",
                 headers: Optional[Dict[str, str]] = None,
                 data: Optional[bytes] = None, timeout: int = 300):
        from . import __version__
        req = urllib.request.Request(url, data=data, method=method)
        req.add_header("User-Agent", f"eventstudytools-python/{__version__}")
        for key, value in (headers or {}).items():
            req.add_header(key, value)
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return resp.status, resp.read()
        except urllib.error.HTTPError as exc:
            return exc.code, exc.read()

    def _api_post(self, path: str, headers: Dict[str, str],
                  data: Optional[bytes] = None, step: str = "") -> object:
        status, body = self._request(self.base_url + path, "POST",
                                     headers, data)
        text = body.decode("utf-8", "replace")
        if text.lstrip().startswith("<"):
            raise EventStudyError(f"{step}: unexpected HTML response "
                                  f"(HTTP {status})")
        try:
            payload = json.loads(text)
        except ValueError:
            raise EventStudyError(f"{step}: invalid response "
                                  f"(HTTP {status}): {text[:200]}")
        if isinstance(payload, dict) and payload.get("error"):
            raise EventStudyError(f"{step}: {payload['error']}")
        if status != 200:
            raise EventStudyError(f"{step}: HTTP {status}: {text[:200]}")
        return payload

    # ------------------------------------------------------------------ steps
    def get_api_version(self) -> str:
        """Return the API server version string."""
        status, body = self._request(self.base_url + "/version")
        if status != 200:
            raise EventStudyError(f"/version: HTTP {status}")
        return json.loads(body).get("version", "")

    def authenticate(self) -> str:
        """Create a new task and store its token."""
        payload = self._api_post(
            "/task/create",
            {"Content-Type": "application/json",
             "X-Customer-Key": self.api_key},
            step="authenticate")
        token = payload.get("token") if isinstance(payload, dict) else None
        if not token:
            raise EventStudyError("authenticate: no token in response; "
                                  "check your API key")
        self.token = token
        return token

    def _task_headers(self, content_type: str = "application/json"):
        if not self.token:
            raise EventStudyError("Not authenticated; call authenticate()")
        return {"Content-Type": content_type, "X-Task-Key": self.token}

    def configure(self, app_input: ApplicationInput) -> None:
        """Send the task configuration (``/task/conf``)."""
        body = json.dumps(app_input.to_dict()).encode("utf-8")
        self._api_post("/task/conf", self._task_headers(), body,
                       step="configure")

    def upload(self, file_key: str, path: str) -> None:
        """Upload one input file as a raw request body."""
        with open(path, "rb") as fh:
            data = fh.read()
        self._api_post(f"/task/content/{file_key}/0",
                       self._task_headers("application/octet-stream"),
                       data, step=f"upload {file_key}")

    def commit(self) -> None:
        """Server-side validation of configuration and data."""
        self._api_post("/task/commit", self._task_headers(),
                       step="commit")

    def process(self) -> List[ResultFile]:
        """Launch the calculation; returns the announced result files."""
        payload = self._api_post("/task/process", self._task_headers(),
                                 step="process")
        results = payload.get("results", []) if isinstance(payload, dict) else []
        self.result_files = [
            ResultFile(url=f["url"], name=f.get("name", ""),
                       basename=f.get("basename",
                                      f["url"].rsplit("/", 1)[-1]),
                       ext=f.get("ext", ""),
                       content_type=f.get("contentType", ""))
            for f in results
        ]
        return self.result_files

    def download_results(self, dest_dir: str = "results",
                         deadline: int = 600,
                         poll_interval: float = 2.0) -> List[ResultFile]:
        """Poll until the calculation is done, then download all files."""
        if not self.result_files:
            raise EventStudyError("No result files; call process() first")
        os.makedirs(dest_dir, exist_ok=True)

        first = self.result_files[0].url
        waited = 0.0
        status = None
        while waited <= deadline:
            status, _ = self._request(first, timeout=60)
            if status == 200:
                break
            time.sleep(poll_interval)
            waited += poll_interval
        if status != 200:
            raise EventStudyError(
                f"results not ready after {deadline}s "
                f"(last HTTP status {status})")

        for rf in self.result_files:
            status, body = self._request(rf.url, timeout=120)
            if status != 200:
                raise EventStudyError(
                    f"download {rf.basename}: HTTP {status}")
            rf.local_path = os.path.join(dest_dir, rf.basename)
            with open(rf.local_path, "wb") as fh:
                fh.write(body)
        return self.result_files

    # ------------------------------------------------------------ high level
    def run(self, app_input: ApplicationInput, files: Dict[str, str],
            dest_dir: str = "results", deadline: int = 600) -> List[ResultFile]:
        """Perform a complete event study in one call.

        :param app_input: an :class:`~eventstudytools.inputs.ApplicationInput`
            (e.g. :class:`~eventstudytools.inputs.ARCInput`).
        :param files: mapping of file key to local path, e.g.
            ``{"request_file": "01_RequestFile.csv", ...}``.
        :param dest_dir: directory for downloaded result files.
        """
        missing = [k for k in app_input.file_keys if k not in files]
        if missing:
            raise EventStudyError(f"missing input files: {missing}")
        for key, path in files.items():
            if not os.path.isfile(path):
                raise EventStudyError(f"input file not found: {path}")

        self.authenticate()
        self.configure(app_input)
        for key in app_input.file_keys:
            self.upload(key, files[key])
        self.commit()
        self.process()
        return self.download_results(dest_dir, deadline=deadline)
