"""Rota seçim kuralları. Her satır medyan ms, jitter ms ve 12 denemede yanıt sayısı içerir."""

import statistics as st


def stable(r, jitter=8, replies=10):
    m, j, n = r
    return m is not None and n >= replies and j is not None and j <= jitter


def rank(rows, cap, jitter=8, replies=10):
    good = [(m, j, n) for m, j, n in rows if stable((m, j, n), jitter, replies)]
    if len(good) < 2:
        return None
    costs = sorted(m + j + 4 * (12 - n) for m, j, n in good)
    return sum(m <= cap for m, j, n in good), st.mean(costs[:2])


def better(a, b, margin=3):
    return b is not None and (
        a is None or b[0] > a[0] or (b[0] == a[0] and b[1] + margin <= a[1])
    )


def good(a, cap):
    return a and a[0] >= 2 and a[1] <= cap


def choose(original, cap, sample, change, score=rank, attempts=2, margin=3):
    # Keep the current tunnel when it is already performing well.
    if original:
        r = sample(True, "Mevcut WARP")
        initial = score(r, cap)
        if good(initial, cap):
            return True, r
        change(False)
    base = sample(False, "Normal")
    a = score(base, cap)
    if original and initial is not None:
        if better(initial, a, margin):
            check = sample(False, "Normal doğrulama")
            if better(initial, score(check, cap), margin):
                return False, check
        # A reconnect may land on another exit. Never reuse the old sample.
        change(True)
        current = sample(True, "WARP yeniden ölçüm")
        live = score(current, cap)
        if live is not None and not better(live, a, margin):
            return True, current
        change(False)
        base = sample(False, "Normal yeniden ölçüm")
        a = score(base, cap)
        if live is not None and not better(live, a, margin):
            change(True)
            current = sample(True, "WARP son kontrol")
            if score(current, cap) is None:
                raise RuntimeError("WARP bağlantısı doğrulanamadı.")
            return True, current
    if good(a, cap):
        return False, base
    for i in range(attempts):
        change(True)
        r = sample(True, "WARP " + str(i + 1))
        if better(a, score(r, cap), margin):
            check = sample(True, "Doğrulama")
            if better(a, score(check, cap), margin):
                return True, check
        change(False)
    if not a:
        raise RuntimeError("Kararlı bağlantı bulunamadı. Tekrar dene.")
    return False, base


def rates(old, new, seconds):
    keys = old.keys() & new.keys()
    if not keys or seconds <= 0:
        return None
    return tuple(
        round(sum(max(0, new[k][j] - old[k][j]) for k in keys) * 8 / seconds / 1e6, 2)
        for j in (0, 1)
    )


def heavy(speed):
    return bool(speed and (speed[0] >= 100 or speed[1] >= 15))


def memory(history, key, cap, now, jitter=8, replies=10):
    if key in ("Belirsiz", "WARP ?"):
        return []
    scores = []
    for h in history:
        if (
            h.get("route") != key
            or h.get("busy")
            or not 0 <= now - h.get("ts", 0) < 7 * 86400
        ):
            continue
        score = rank(h["rows"], cap, jitter, replies)
        if score:
            scores.append(score[1])
    return scores[:12]


def adjusted(live, previous):
    # Never invent a valid route or change the number of eligible regions.
    if live is None or len(previous) < 3:
        return live
    count, cost = live
    return count, cost + max(-1.25, min(1.25, (st.median(previous) - cost) * 0.15))


def recent(records, now):
    """One observation per route per run, newest first."""
    seen = set()
    for row in sorted(records, key=lambda r: r["ts"], reverse=True):
        key = row["route"]
        if (
            row["busy"]
            or key in ("Belirsiz", "WARP ?")
            or not 0 <= now - row["ts"] < 7 * 86400
        ):
            continue
        pair = (key, row.get("run") or int(row["ts"] // 120))
        if pair in seen:
            continue
        seen.add(pair)
        yield row


def regional(records, index, now, jitter=8, replies=10):
    groups = {}
    for r in recent(records, now):
        groups.setdefault(r["route"], []).append(r)
    result = []
    for route, group in groups.items():
        group = group[:20]
        rows = [r["rows"][index] for r in group]
        valid = [(m, j, n) for m, j, n in rows if m is not None and j is not None]
        ok = sum(stable(row, jitter, replies) for row in rows)
        loss = 100 * (1 - sum(row[2] for row in rows) / (12 * len(rows)))
        spikes = [
            r["spikes"][index]
            for r in group
            if isinstance(r.get("spikes"), list)
            and len(r["spikes"]) == 8
            and isinstance(r["spikes"][index], int)
        ]
        eligible = len(rows) >= 3 and ok / len(rows) >= 0.75
        med = st.median(m for m, j, n in valid) if valid else None
        jit = st.median(j for m, j, n in valid) if valid else None
        cost = (
            med + jit + loss * 0.48 + (sum(spikes) / len(spikes) * 3 if spikes else 0)
            if eligible
            else float("inf")
        )
        result.append(
            {
                "route": route,
                "ms": med,
                "jitter": jit,
                "loss": loss,
                "total": len(rows),
                "stable": ok,
                "eligible": eligible,
                "cost": cost,
                "spikes": sum(spikes) if spikes else None,
            }
        )
    return sorted(result, key=lambda d: (d["cost"], -d["stable"], d["route"]))


def attempt_limit(records, p, now):
    """Only shorten retries after repeated paired live observations."""
    limit = p["attempts"]
    if not p["memory"] or limit < 2:
        return limit
    runs = {}
    for r in recent(records, now):
        if not r.get("run"):
            continue
        score = rank(r["rows"], p["ping"], p["jitter"], p["replies"])
        if score:
            runs.setdefault(r["run"], {})[r["route"]] = score
    comparisons = []
    for run in runs.values():
        if "Normal" in run and any(k.startswith("WARP ") for k in run):
            comparisons.append(
                any(
                    better(run["Normal"], s, p["margin"])
                    for k, s in run.items()
                    if k.startswith("WARP ")
                )
            )
    return 1 if len(comparisons) >= 5 and not any(comparisons[:5]) else limit
