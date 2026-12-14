import json
import re
import urllib.request
from urllib.error import HTTPError

VERSION = "1.9.0"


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
            tag = json.load(r)["tag_name"]
    except HTTPError as exc:
        if exc.code == 404:
            raise ValueError(
                "Depo gizli olabilir veya yayımlanmış sürüm yok. GitHub’da oturum açarak sürümler sayfasını kontrol edin."
            ) from exc
        raise
    return tag, version(tag) > version(VERSION)
