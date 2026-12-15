"""Post45 NYT hardcover list 1931-2020: a closed source, fetched once and checked against its checksum."""
import hashlib
import time

from src import fetch
from src.common import now_iso, path_of, write_bytes, write_json


def run(cfg, today=None, sleep=time.sleep) -> dict:
    p = cfg["post45"]
    dest = path_of(p["dest"])
    if dest.exists():
        if hashlib.sha256(dest.read_bytes()).hexdigest() != p["sha256"]:
            raise fetch.FetchError(f"{dest}: checksum differs from the pinned one (a frozen file was changed)")
        return {"post45": "present"}
    body = fetch.get(p["url"], cfg, sleep=sleep).body
    digest = hashlib.sha256(body).hexdigest()
    if digest != p["sha256"]:
        raise fetch.FetchError(f"{p['url']}: checksum {digest} differs from the pinned {p['sha256']}")
    write_bytes(dest, body)
    write_json(dest.with_name(dest.name + ".meta.json"),
               {"url": p["url"], "sha256": digest, "size": len(body), "fetched_at": now_iso()})
    return {"post45": "downloaded"}
