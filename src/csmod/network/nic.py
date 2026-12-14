"""Explicit, per-device Windows network changes. Never run during a game."""

import base64
import ctypes
import json
import os
import subprocess
from pathlib import Path

from csmod import windows as win
from csmod.network.probes import NODES, adapter, targets
from csmod.video import atomic

OPTIONS = {
    "*InterruptModeration": "Kesme yönetimi (Interrupt Moderation)",
    "*EEE": "Enerji tasarruflu Ethernet (EEE)",
    "AdvancedEEE": "Gelişmiş EEE",
    "RSS": "Alma yükünü işlemcilere dağıt (RSS)",
}
SCRIPT = r"""
$ErrorActionPreference='Stop'
$WarningPreference='SilentlyContinue'
[Console]::OutputEncoding=[Text.UTF8Encoding]::new($false)
$q=$env:CSMOD_NIC | ConvertFrom-Json
if ($q.action -eq 'mtu') {
    $ip=[ipaddress]::Parse($q.ip)
    $local=Get-NetIPAddress -AddressFamily IPv4 | Where-Object IPAddress -eq $q.local | Select-Object -First 1
    if (!$local) {throw 'No route'}
    $max=[int](Get-NetIPInterface -AddressFamily IPv4 -InterfaceIndex $local.InterfaceIndex).NlMtu
    $lo=0
    $hi=[math]::Min(9000,$max)
    $n=$hi
    $p=[Net.NetworkInformation.Ping]::new()
    $opt=[Net.NetworkInformation.PingOptions]::new(64,$true)
    try {
        while ($hi -gt $lo) {
            if (Get-Process cs2 -ErrorAction SilentlyContinue) {throw 'CS2'}
            for ($i=0;$i -lt 2;$i++) {
                $r=$p.Send($ip,750,[byte[]]::new($n-28),$opt)
                if ($r.Status -ne 'TimedOut') {break}
            }
            if ($r.Status -eq 'Success') {$lo=$n}
            elseif ($r.Status -eq 'PacketTooBig') {$hi=$n-1}
            else {break}
            if ($hi -lt 576) {break}
            $n=[math]::Max(576,[int][math]::Ceiling(($hi+$lo)/2))
        }
        if ($lo -eq $hi -and $lo -ge 576) {
            $confirmed=$p.Send($ip,750,[byte[]]::new($lo-28),$opt).Status -eq 'Success'
            if ($lo -lt [math]::Min(9000,$max)) {
                $confirmed=$confirmed -and ($p.Send($ip,750,[byte[]]::new($lo-27),$opt).Status -eq 'PacketTooBig')
            }
            if (!$confirmed) {$lo=0}
        }
    } finally {$p.Dispose()}
    @{limit=$max;verified=$lo;complete=($lo -eq $hi -and $lo -gt 0)} | ConvertTo-Json -Compress
    return
}
$list=@(Get-NetAdapter -Physical)
$result=@()
foreach ($a in $list) {
    $id=[string]$a.InterfaceGuid
    if ($q.action -eq 'write' -and $q.id -ne $id) {continue}
    $name=[WildcardPattern]::Escape($a.Name)
    $props=@(Get-NetAdapterAdvancedProperty -Name $name -AllProperties -ErrorAction SilentlyContinue | Where-Object Name -eq $a.Name)
    $flags=@{}
    foreach ($key in @('*InterruptModeration','*EEE','AdvancedEEE')) {
        $prop=@($props | Where-Object RegistryKeyword -eq $key)
        if ($prop.Count -eq 1 -and ($prop[0].ValidRegistryValues -contains '0') -and ($prop[0].ValidRegistryValues -contains '1') -and $prop[0].RegistryValue.Count -eq 1 -and $prop[0].RegistryValue[0] -in @('0','1')) {
            $flags[$key]=[int]$prop[0].RegistryValue[0]
        }
    }
    $rss=Get-NetAdapterRss -Name $name -ErrorAction SilentlyContinue | Where-Object Name -eq $a.Name
    if ($rss -and $rss.Enabled -is [bool]) {$flags['RSS']=[int]$rss.Enabled}
    if ($q.action -eq 'write') {
        if (!$flags.ContainsKey($q.key) -or $flags[$q.key] -ne $q.old) {throw 'Changed'}
        if (Get-Process cs2 -ErrorAction SilentlyContinue) {throw 'CS2'}
        if ($q.key -eq 'RSS') {
            Set-NetAdapterRss -InputObject $rss -Enabled ([bool]$q.value) -Confirm:$false
        } else {
            $obj=$props | Where-Object RegistryKeyword -eq $q.key
            Set-NetAdapterAdvancedProperty -InputObject $obj -RegistryValue ([string]$q.value) -Confirm:$false
        }
        'true'
        return
    }
    $ipv4=Get-NetIPInterface -AddressFamily IPv4 -InterfaceIndex $a.ifIndex -ErrorAction SilentlyContinue
    $result+=@{id=$id;name=$a.Name;status=[string]$a.Status;mtu=[int]$ipv4.NlMtu;flags=$flags}
}
if ($q.action -eq 'write') {throw 'Missing device'}
ConvertTo-Json -InputObject $result -Depth 4 -Compress
"""


def invoke(action, **params):
    exe = (
        Path(os.environ["SystemRoot"])
        / "System32/WindowsPowerShell/v1.0/powershell.exe"
    )
    proc = subprocess.run(
        [
            str(exe),
            "-NoProfile",
            "-NonInteractive",
            "-EncodedCommand",
            base64.b64encode(SCRIPT.encode("utf-16le")).decode(),
        ],
        env={**os.environ, "CSMOD_NIC": json.dumps(dict(action=action, **params))},
        creationflags=subprocess.CREATE_NO_WINDOW,
        timeout=35,
        capture_output=True,
        check=False,
    )
    if proc.returncode:
        raise RuntimeError(
            "Windows işlemi tamamlamadı. CS2’yi kapatıp kartı ve izinleri kontrol edin. Değerleri yeniden okuyun."
        )
    return json.loads(proc.stdout)


def scan():
    return invoke("scan")


def backup_path(folder, device, key):
    import uuid

    if key not in OPTIONS:
        raise ValueError("Bilinmeyen özellik.")
    return folder / f"nic-{uuid.UUID(device)}-{key.lstrip('*')}.json"


def saved(folder, device, key):
    path = backup_path(folder, device, key)
    if not path.exists():
        return None
    data = json.loads(path.read_bytes())
    if (
        not isinstance(data, dict)
        or data.get("id") != device
        or data.get("key") != key
        or type(data.get("before")) is not int
        or data["before"] not in (0, 1)
    ):
        raise ValueError("Ağ yedeği geçersiz.")
    return data["before"]


def current(devices, device, key):
    val = next((d["flags"].get(key) for d in devices if d["id"] == device), None)
    if val not in (0, 1):
        raise RuntimeError("Kart veya özellik okunamadı. Yeniden tara.")
    return val


def change(folder, device, key, old, undo):
    win.guard()
    if not ctypes.windll.shell32.IsUserAnAdmin():
        raise RuntimeError("Ağ kartını değiştirmek için CSMod’u yönetici olarak açın.")
    path = backup_path(folder, device, key)
    before = saved(folder, device, key)
    if current(scan(), device, key) != old:
        raise RuntimeError("Ayar değişti. Kartları yeniden tarayın.")
    if undo:
        if before is None:
            raise RuntimeError("Yedek bulunamadı.")
        target = before
    else:
        if before is not None:
            raise RuntimeError("Önce bu özelliğin yedeğini geri yükleyin.")
        target = 1 - old
        atomic(path, json.dumps({"id": device, "key": key, "before": old}).encode())
    if old != target:
        win.guard()
        invoke("write", id=device, key=key, old=old, value=target)
    devices = scan()
    if current(devices, device, key) != target:
        raise RuntimeError("Ayar doğrulanamadı. Yedek korundu. Yeniden tarayın.")
    if undo:
        path.unlink()
    return devices


def mtu(region):
    win.guard()
    ip = targets()[NODES.index(region)]
    name = adapter(ip)
    if not name:
        raise RuntimeError("Etkin bağlantı bulunamadı.")
    import socket

    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        sock.connect((ip, 27015))
        local = sock.getsockname()[0]
    r = invoke("mtu", ip=ip, local=local)
    if name != adapter(ip):
        raise RuntimeError("Bağlantı değişti.")
    result = f"{region} · {name} · IPv4 MTU {r['limit']} bayt\n"
    if not r["complete"]:
        return result + "Yol MTU’su doğrulanamadı. ICMP yanıtı yetersiz."
    return result + f"Parçalanmadan geçen en büyük test paketi {r['verified']} bayt."
