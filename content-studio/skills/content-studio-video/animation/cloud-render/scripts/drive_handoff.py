"""Private Drive handoff. Only a single-file upload URL leaves Windows."""
import hashlib
from pathlib import Path
import re
from urllib.parse import urlsplit

API = "https://www.googleapis.com/drive/v3/files/"


def client():
    import google.auth
    from google.auth.transport.requests import AuthorizedSession
    try:
        creds,_ = google.auth.default(scopes=["https://www.googleapis.com/auth/drive.file"])
        session = AuthorizedSession(creds)
        response = session.get("https://www.googleapis.com/drive/v3/about",
                               params={"fields":"storageQuota"}, timeout=15)
        response.raise_for_status()
        quota = response.json()["storageQuota"]
        if "limit" in quota and int(quota["limit"])-int(quota["usage"]) < 600*1024*1024:
            raise ValueError("Quota")
        return session
    except Exception:
        raise ValueError("Drive access or storage unavailable. Verify local Drive ADC.") from None


def begin(session, name):
    # Do not put a refresh token, OAuth bearer, or Drive mount on the VM.
    response = session.post("https://www.googleapis.com/upload/drive/v3/files",
        params={"uploadType":"resumable","fields":"id,size,sha256Checksum"},
        headers={"X-Upload-Content-Type":"application/zip"},
        json={"name":name+".zip","mimeType":"application/zip",
              "appProperties":{"studioLease":name}}, timeout=15, allow_redirects=False)
    if response.status_code!=200:
        raise ValueError("Drive upload initialization failed")
    url = response.headers["Location"]
    parsed = urlsplit(url)
    if (parsed.scheme!="https" or parsed.netloc!="www.googleapis.com" or
            parsed.path!="/upload/drive/v3/files" or "upload_id=" not in parsed.query):
        raise ValueError("Unexpected upload destination")
    return url


def fetch(session, state, dest):
    file_id = state["drive_id"]
    if not re.fullmatch("[A-Za-z0-9_-]+",file_id):
        raise ValueError("Invalid Drive file ID")
    url = API+file_id
    expected = state["measurements"]["bundle"]
    meta = session.get(url,params={"fields":"id,size,sha256Checksum,appProperties,trashed"},timeout=15)
    meta.raise_for_status()
    data = meta.json()
    if (data["id"]!=file_id or data["appProperties"]["studioLease"]!=state["name"] or
            data["sha256Checksum"]!=expected or data.get("trashed") or
            not 0<int(data["size"])<=600*1024*1024):
        raise ValueError("Wrong Drive file, size or hash")
    target = dest/"result.zip"
    partial = dest/"result.zip.part"
    digest = hashlib.sha256()
    with session.get(url,params={"alt":"media"},stream=True,timeout=60) as resp:
        resp.raise_for_status()
        with partial.open("wb") as out:
            for block in resp.iter_content(chunk_size=1048576):
                out.write(block)
                digest.update(block)
                if out.tell()>int(data["size"]):
                    raise ValueError("Oversize download")
    if digest.hexdigest()!=expected or partial.stat().st_size!=int(data["size"]):
        raise ValueError("Drive download mismatch")
    partial.replace(target)
