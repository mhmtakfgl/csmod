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
