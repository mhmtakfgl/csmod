"""Paired offline trials. Only one temporary profile setting differs."""

import hashlib
import json
import statistics
import time

ORDER = "ABBAAB"
OPTIONS = {
    "cpu": ("CPU 0", False, True),
    "priority": ("Öncelik", "Normal", "Normal üstü"),
}


def trial_id(profile, field, scene):
    common = {k: v for k, v in profile.items() if k not in (field, "fps")}
    return hashlib.sha256(
        json.dumps([common, field, scene], sort_keys=True).encode()
    ).hexdigest()


def valid(row):
    f = row.get("frames", {})
    return (
        row.get("result") == "Tamamlandı"
        and not row.get("skipped")
        and not row.get("interrupted")
        and row.get("video")
        and row.get("display")
        and row.get("affinity")
        and row.get("build")
        and row.get("plan")
        and row.get("actual_priority") is not None
        and f.get("source") == "PresentMon"
        and f.get("method")
        and all(
            isinstance(f.get(k), (float, int)) and f[k] > 0
            for k in ("fps", "low", "p99")
        )
    )


def series(records, token, field):
    accepted = []
    signature = None
    rejected = 0
    for r in sorted(records, key=lambda r: r["ts"]):
        if r.get("trial") != token or len(accepted) == len(ORDER):
            continue
        side = ORDER[len(accepted)]
        if not valid(r) or r.get("side") != side:
            rejected += 1
            continue
        cpus = set(r["affinity"])
        priority = r["actual_priority"]
        if field == "cpu":
            if (0 in cpus) != (side == "A"):
                rejected += 1
                continue
            cpus.discard(0)
        else:
            if priority != (32 if side == "A" else 32768):
                rejected += 1
                continue
            priority = None
        current = [
            r.get(k) for k in ("build", "video", "display", "plan", "route", "scenario")
        ]
        current.extend([cpus, priority, r["frames"]["method"]])
        if signature is not None and current != signature:
            rejected += 1
            continue
        signature = current
        accepted.append(r)
    return accepted, rejected


def summary(rows, rejected):
    lines = [f"Geçerli koşu {len(rows)}/6 · Dışlanan {rejected}"]
    if len(rows) < 6:
        lines.append(
            f"Sıradaki koşu {ORDER[len(rows)]}. Aynı çevrimdışı sahneyi ve ısınma süresini kullanın."
        )
        if rejected:
            lines.append(
                "Sürüm, grafik, güç, rota, odak ve ölçüm kayıtlarını kontrol edin. Koşullar kalıcı değiştiyse yeni etiket seçin."
            )
        return "\n".join(lines)
    pairs = [sorted(rows[i : i + 2], key=lambda x: x["side"]) for i in (0, 2, 4)]
    for metric, title in [("fps", "FPS"), ("low", "%1 düşük"), ("p99", "P99 ms")]:
        a = [left["frames"][metric] for left, _ in pairs]
        b = [right["frames"][metric] for _, right in pairs]
        changes = [100 * (y / x - 1) for x, y in zip(a, b, strict=True)]
        lines.append(
            f"{title} · {statistics.median(a):g} → {statistics.median(b):g} · ortanca fark %{statistics.median(changes):+.1f}"
        )
        lines.append("Çiftler   " + "   ".join(f"%{v:+.1f}" for v in changes))
    _winner, reason = verdict(rows)
    return "\n".join(lines + [reason])


def verdict(rows):
    if len(rows) != 6 or "".join(r.get("side", "") for r in rows) != ORDER:
        return None, "Tamamlanmış bir seri gerekli."
    pairs = [sorted(rows[i : i + 2], key=lambda x: x["side"]) for i in (0, 2, 4)]
    for side in ("A", "B"):
        for key in ("low", "fps", "p99"):
            vals = [r["frames"][key] for r in rows if r["side"] == side]
            if max(vals) - min(vals) > 0.1 * statistics.median(vals):
                return None, "Koşular fazla değişken. Ayarı koruyun."
    for side in ("A", "B"):
        groups = [
            (a["frames"], b["frames"]) if side == "B" else (b["frames"], a["frames"])
            for a, b in pairs
        ]
        if all(
            y["low"] >= x["low"] * 1.03
            and y["fps"] >= x["fps"] * 0.98
            and y["p99"] <= x["p99"]
            for x, y in groups
        ):
            return side, f"Üç çiftte de {side} daha dengeli görünüyor."
    return None, "Tutarlı bir üstünlük yok. Mevcut ayarı koruyun."


def forecast(records, profile):
    seen = set()
    for r in records:
        field = r.get("field")
        if field not in OPTIONS or field in seen:
            continue
        token = trial_id(profile, field, r.get("scenario", ""))
        if token != r.get("trial") or profile[field] not in OPTIONS[field][1:]:
            continue
        seen.add(field)
        rows, _ = series(records, token, field)
        if len(rows) != 6 or rows[0]["ts"] < time.time() - 30 * 86400:
            continue
        side = "A" if profile[field] == OPTIONS[field][1] else "B"
        pairs = [
            sorted(rows[i : i + 2], key=lambda x: x["side"] == side) for i in (0, 2, 4)
        ]
        changes = [
            100 * (y["frames"]["fps"] / x["frames"]["fps"] - 1) for x, y in pairs
        ]
        values = [y["frames"]["fps"] for x, y in pairs]
        if max(changes) - min(changes) > 10 or min(changes) <= 0 <= max(changes):
            continue
        if any(
            max(v) - min(v) > statistics.median(v) * 0.1
            for v in (values, [x["frames"]["fps"] for x, y in pairs])
        ):
            continue
        return f"A/B tahmini · {OPTIONS[field][0]} {side} / {'B' if side == 'A' else 'A'} · ≈ {statistics.median(values):.0f} FPS ({statistics.median(changes):+.1f}%) · {r.get('scenario', '')}"
    return "FPS tahmini için Raporlar’dan aynı sahnede 3 tutarlı A/B çifti gerekli."
