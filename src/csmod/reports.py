import json
import statistics as st
import time
import uuid
from itertools import pairwise

from csmod.network.probes import NODES
from csmod.network.selection import stable
from csmod.usage import describe
from csmod.video import atomic


def load(folder):
    path = folder / "reports.json"
    if not path.exists():
        return []
    data = json.loads(path.read_text(encoding="utf8"))
    if not isinstance(data, list) or not all(
        isinstance(r, dict)
        and {"id", "name", "ts", "events", "result", "action"} <= r.keys()
        for r in data
    ):
        raise ValueError("Rapor dosyası okunamadı.")
    return data


def save(folder, record):
    data = [record] + [r for r in load(folder) if r["id"] != record["id"]]
    data.sort(key=lambda r: r["ts"], reverse=True)
    atomic(
        folder / "reports.json",
        json.dumps(data[:100], ensure_ascii=False, allow_nan=False).encode(),
    )


def new(name, action):
    return {
        "id": uuid.uuid4().hex,
        "name": name,
        "action": action,
        "ts": time.time(),
        "events": [],
        "result": "Başladı",
    }


def network_stats(samples):
    good = [n for n in samples if n is not None]
    result = {"attempts": len(samples), "received": len(good)}
    if good:
        mid = st.median(good)
        deltas = [
            abs(a - b) for a, b in pairwise(samples) if a is not None and b is not None
        ]
        result.update(
            median=mid,
            peak=max(good),
            spikes=sum(n >= mid + 15 for n in good),
            jitter=round(st.mean(deltas), 1) if deltas else None,
        )
    return result


def title(r):
    return (
        time.strftime("%d.%m.%Y  %H:%M:%S", time.localtime(r["ts"]))
        + "  /  "
        + r["name"]
        + "  /  "
        + r["result"]
        + ("  /  " + r["scenario"] if r.get("scenario") else "")
    )


def render(r):
    lines = [title(r), r["action"]]
    if r.get("trial"):
        lines.append(f"A/B deneyi · {r['side']} · {r['scenario']}")
    if r.get("launch") is not None:
        lines.append(f"CS2 açılışı   {r['launch']} sn")
    if "elapsed" in r:
        lines.append(f"Oyun süresi   {r['elapsed'] // 60} dk {r['elapsed'] % 60} sn")
    if r.get("route_delta"):
        lines.extend([r["route_delta"], "Maç pingi ölçülmedi."])
    if "restore" in r:
        lines.append("Geri yükleme   " + r["restore"])
    lines.extend(r.get("system_before", []))
    if r.get("steps"):
        lines.append("Oturum adımları")
        for name, (state, detail) in r["steps"].items():
            lines.append(f"  {name}  ·  {state}  {detail}")
    if r.get("audit"):
        lines.append("Kontrol  /  Önce → Hedef → Son")

        def show(v):
            if v is None:
                return "—"
            if isinstance(v, bool):
                return "Açık" if v else "Kapalı"
            return str(v)

        for name, before, applied, final, result in r["audit"]:
            lines.append(
                f"  {name}   {show(before)} → {show(applied)} → {show(final)}   ·   {result}"
            )
    if r.get("changed"):
        lines.append("Oturumda değiştirilenler   " + ", ".join(r["changed"]))
    if "display" in r:
        lines.append("Windows   " + r["display"])
    if "video" in r:
        v = r["video"]
        lines.append(
            f"CS2   {v.get('defaultres', '?')}×{v.get('defaultresheight', '?')}   MSAA {v.get('msaa_samples', '?')}×"
        )
    if "affinity" in r:
        lines.append(
            "CS2 mantıksal işlemcileri   " + ", ".join(map(str, r["affinity"]))
        )
    if "usage" in r:
        lines.extend(describe(r["usage"]))
    if "route" in r:
        lines.append("Bağlantı   " + r["route"])
    if "frames" in r:
        f = r["frames"]
        lines.extend(
            [
                "",
                f["source"] + "   /   " + (r.get("scenario") or "Etiketsiz ölçüm"),
                f"Ortalama  {f['fps']} FPS     "
                + ("P1" if f["source"] == "VProf" else "%1 düşük")
                + f"  {f['low']} FPS",
            ]
        )
        if "p99" in f:
            lines.append(
                f"P99  {f['p99']} ms     {f['frames']} kare  /  {f['seconds']} sn"
            )
        if "stalls" in f:
            lines.append(
                f"Medyan sürenin iki katını aşan kareler   {f['stalls']} / {f['frames']}"
            )
        if r.get("interrupted"):
            lines.append(
                "Ölçüm sırasında odak değişti veya kayıt eksik. Karşılaştırma dışı."
            )
    if "net" in r:
        n = r["net"]
        lines.extend(
            [
                "",
                f"{r['region']}   /   ICMP referans ölçümü, maç sunucusu pingi değildir.",
                f"Yanıt   {n['received']} / {n['attempts']}",
            ]
        )
        if n["received"]:
            lines.append(
                f"Medyan  {n['median']} ms    Tepe  {n['peak']} ms    Jitter  {n['jitter'] if n['jitter'] is not None else '—'} ms"
            )
            lines.append(
                f"Medyanın en az 15 ms üzerindeki ölçüm sayısı   {n['spikes']}"
            )
            if n["received"] >= 10 and n["spikes"] >= n["received"] * 0.1:
                lines.append(
                    "Sıçramalar sık. Aynı bölgeyi normal bağlantı ve WARP ile ayrı ayrı ölç."
                )
        if n["attempts"] and not n["received"]:
            lines.append("ICMP yanıtı yok. Başka bir bölge seçmeyi dene.")
    if r["events"]:
        lines.extend(["", "İşlem günlüğü", *r["events"]])
    return "\n".join(lines)


def comparison(a, b):
    if not a or not b or a["id"] == b["id"]:
        return "Karşılaştırmak için iki farklı ölçüm seçin."
    if (
        a.get("net")
        and b.get("net")
        and a.get("region") == b.get("region")
        and (not a.get("frames") or not b.get("frames"))
    ):
        left, right = a["net"], b["net"]
        if left["received"] and right["received"]:
            return f"{a['region']} · İlk seçim → ikinci seçim\nMedyan {left['median']} → {right['median']} ms\nTepe {left['peak']} → {right['peak']} ms\nSıçrama {left['spikes']} → {right['spikes']}  /  Yanıt {left['received']} → {right['received']}"
    if "frames" not in a or "frames" not in b:
        return "İki kayıtta da FPS verisi gerekli."
    f, g = a["frames"], b["frames"]
    if f["source"] != g["source"]:
        return "VProf ve PresentMon farklı yöntemler kullanır. Aynı kaynaktan iki ölçüm seçin."
    if f.get("method") != g.get("method"):
        return "Kare süresi sütunu veya hesaplama yöntemi farklı. Aynı yöntemle ölçün."
    low = "P1" if f["source"] == "VProf" else "%1 düşük"
    lines = ["İlk seçim → ikinci seçim"]
    for k, name in [("fps", "Ortalama FPS"), ("low", low), ("p99", "P99 ms")]:
        if k in f and k in g and f[k] > 0:
            lines.append(
                f"{name}   {f[k]} → {g[k]}   ({(g[k] / f[k] - 1) * 100:+.1f}%)"
            )
    lines.append("P99 için daha düşük, FPS için daha yüksek değer tercih edilir.")
    if not a.get("scenario") or a.get("scenario") != b.get("scenario"):
        lines.append("Test etiketleri eksik veya farklı. Aynı sahnede tekrar ölçün.")
    if a.get("interrupted") or b.get("interrupted"):
        lines.append("Kesintili ölçüm var. Sonuçları kıyaslama için kullanmayın.")
    return "\n".join(lines)


def advice(records, selected):
    if not selected or not selected.get("scenario"):
        return "Öneri için aynı harita ve test rotasına aynı etiketi verin."
    if selected.get("trial"):
        from csmod import trials

        return trials.summary(
            *trials.series(records, selected["trial"], selected["field"])
        )
    if selected.get("action") == "İçe aktarma":
        return "İçe aktarılan ölçümlerde işlemci ayarı doğrulanamadığı için otomatik öneri yapılmaz."
    if not selected.get("frames"):
        return "CPU önerisi için tamamlanmış FPS ölçümü gerekli."
    groups = {True: [], False: []}
    for r in records:
        if (
            r.get("trial")
            or not r.get("frames")
            or r["frames"].get("source") != "PresentMon"
            or r["frames"].get("method") != selected["frames"].get("method")
            or not all(
                isinstance(r["frames"].get(k), (int, float)) and r["frames"][k] > 0
                for k in ("fps", "low", "p99")
            )
            or r.get("interrupted")
            or r.get("result") != "Tamamlandı"
            or r.get("skipped")
            or not r.get("affinity")
            or not r.get("video")
        ):
            continue
        if any(
            r.get(k) != selected.get(k)
            for k in ("scenario", "video", "display", "conditions", "route")
        ):
            continue
        if sorted(set(r["affinity"]) - {0}) != sorted(
            set(selected.get("affinity", [])) - {0}
        ):
            continue
        groups[0 in r["affinity"]].append(r["frames"])
    if min(map(len, groups.values())) < 3:
        return f"CPU 0 karşılaştırması için her durumda 3 tam ölçüm gerekli. Açık {len(groups[True])}/3, kapalı {len(groups[False])}/3."

    def med(enabled, k):
        return st.median(f[k] for f in groups[enabled][:3])

    ranges = {}
    for enabled in (True, False):
        for metric in ("low", "fps", "p99"):
            values = [f[metric] for f in groups[enabled][:3]]
            ranges[enabled, metric] = max(values) - min(values)
    summary = (
        "Üçer koşunun ortancaları · CPU 0 açık → kapalı\n"
        + "  ·  ".join(
            f"{label} {med(True, k):g} → {med(False, k):g}"
            for k, label in [("fps", "FPS"), ("low", "%1 düşük"), ("p99", "P99 ms")]
        )
        + "\n"
    )
    if any(ranges[key] > 0.10 * med(*key) for key in ranges) or abs(
        med(True, "low") - med(False, "low")
    ) <= max(ranges[True, "low"], ranges[False, "low"]):
        return (
            summary
            + "Koşular arası dalgalanma yüksek veya fark ölçüm aralığı içinde. Ayarı koruyun ve aynı sahnede tekrar ölçün."
        )
    for enabled in (True, False):
        if (
            med(enabled, "low") >= 1.03 * med(not enabled, "low")
            and med(enabled, "fps") >= 0.98 * med(not enabled, "fps")
            and med(enabled, "p99") <= med(not enabled, "p99")
        ):
            setting = "açık" if enabled else "kapalı"
            return (
                summary
                + f"Son üçer koşuda CPU 0 {setting} daha dengeli görünüyor. %1 düşük FPS ortancası {med(enabled, 'low')} ve diğer ayarda {med(not enabled, 'low')}. Aynı sahnede doğrulayın."
            )
    return (
        summary
        + "Üçer koşuda belirgin ve tutarlı bir üstünlük yok. CPU 0 ayarını değiştirmek için yeterli kanıt bulunamadı."
    )


def route_delta(run, history):
    key = run.get("network_run")
    samples = [
        r
        for r in history
        if r.get("run") == key and (key or run["ts"] <= r["ts"] <= run["ts"] + 180)
    ]
    if len(samples) < 2:
        return ""
    first, last = samples[-1], samples[0]
    if (
        first["busy"]
        or last["busy"]
        or first["route"] == last["route"]
        or last["route"] != run.get("route")
        or "Belirsiz" in (first["route"], last["route"])
        or first["label"] not in ("Normal", "Mevcut WARP")
        or not key
        and last["label"] not in ("Doğrulama", "Normal doğrulama")
    ):
        return ""
    pairs = [
        (b[0], a[0], name)
        for a, b, name in zip(first["rows"], last["rows"], NODES)
        if stable(a) and stable(b)
    ]
    if len(pairs) < 2:
        return ""
    end, start, name = min(pairs)
    diff = st.median(b - a for b, a, _ in pairs)
    return f"Oyun öncesi ICMP testi · {first['route']} → {last['route']} · En hızlı {name} {start:g} → {end:g} ms ({end - start:+g} ms) · {len(pairs)} bölge ortancası {diff:+g} ms"
