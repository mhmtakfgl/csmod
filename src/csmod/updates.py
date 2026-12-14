import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import urlsplit
from uuid import uuid4

VERSION = "1.10.0"
OFFICIAL = "mhmtakfgl/csmod"
MAX_SIZE = 150 * 1024 * 1024


@dataclass(frozen=True)
class Release:
    tag: str
    newer: bool
    digest: str = ""
    size: int = 0


def parse_release(data, repo):
    tag = data["tag_name"]
    newer = version(tag) > version(VERSION)
    if (
        newer
        and repo == OFFICIAL
        and not data.get("draft")
        and not data.get("prerelease")
    ):
        for asset in data.get("assets", []):
            if asset.get("name") != "CSMod.exe" or asset.get("state") != "uploaded":
                continue
            digest = asset.get("digest") or ""
            size = asset.get("size", 0)
            if re.fullmatch(r"sha256:[a-f0-9]{64}", digest) and 0 < size <= MAX_SIZE:
                return Release(tag, True, digest[7:], size)
    return Release(tag, newer)


def download(release):
    if (
        not release.digest
        or not 0 < release.size <= MAX_SIZE
        or version(release.tag) <= version(VERSION)
    ):
        raise ValueError("Geçersiz sürüm bilgisi.")
    url = f"https://github.com/{OFFICIAL}/releases/download/{release.tag}/CSMod.exe"
    with urllib.request.urlopen(url, timeout=30) as response:
        target = urlsplit(response.geturl())
        if target.scheme != "https" or target.hostname not in {
            "github.com",
            "release-assets.githubusercontent.com",
            "objects.githubusercontent.com",
        }:
            raise ValueError("Beklenmeyen indirme adresi.")
        payload = response.read(release.size + 1)
    if (
        len(payload) != release.size
        or not payload.startswith(b"MZ")
        or hashlib.sha256(payload).hexdigest() != release.digest
    ):
        raise ValueError("Dosya boyutu veya SHA-256 doğrulaması başarısız.")
    return payload


def replace_executable(current, payload, digest):
    # Windows rename fails if the destination already exists.
    backup = current.with_name(f"{current.stem}-{VERSION}-{uuid4().hex[:8]}.bak")
    with tempfile.NamedTemporaryFile(dir=current.parent, delete=False) as stream:
        staged = Path(stream.name)
    try:
        staged.write_bytes(payload)
        if hashlib.sha256(staged.read_bytes()).hexdigest() != digest:
            raise ValueError("Yazılan dosya doğrulanamadı.")
        current.rename(backup)
        try:
            staged.rename(current)
        except OSError:
            backup.rename(current)
            raise
        try:
            subprocess.Popen(
                [str(current), "--updated"],
                env={**os.environ, "PYINSTALLER_RESET_ENVIRONMENT": "1"},
            )
        except OSError:
            os.replace(backup, current)
            raise
    finally:
        staged.unlink(missing_ok=True)


def install(release, payload):
    if (
        not getattr(sys, "frozen", False)
        or not release.digest
        or version(release.tag) <= version(VERSION)
    ):
        raise ValueError("Kurulum için paketlenmiş CSMod.exe gerekir.")
    replace_executable(Path(sys.executable), payload, release.digest)


def repository(text):
    name = (
        text.strip()
        .removeprefix("https://github.com/")
        .rstrip("/")
        .removesuffix(".git")
    )
    if not re.fullmatch(r"[A-Za-z0-9-]+/[A-Za-z0-9_.-]+", name) or name.split("/")[
        1
    ] in (".", ".."):
        raise ValueError("GitHub adresini kullanıcı/depo biçiminde girin.")
    return name


def version(text):
    match = re.fullmatch(r"v?(\d+)\.(\d+)(?:\.(\d+))?", text.strip())
    if not match:
        raise ValueError("Sürüm etiketi okunamadı.")
    return tuple(int(n or 0) for n in match.groups())


def latest(repo):
    repo = repository(repo)
    url = "https://api.github.com/repos/" + repo + "/releases/latest"
    try:
        with urllib.request.urlopen(url, timeout=8) as r:
            data = json.load(r)
    except HTTPError as exc:
        if exc.code == 404:
            raise ValueError(
                "Depo gizli olabilir veya yayımlanmış sürüm yok. GitHub’da oturum açarak sürümler sayfasını kontrol edin."
            ) from exc
        raise
    return parse_release(data, repo)
