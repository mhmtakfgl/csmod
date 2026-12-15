"""Windows x64 real-time Kernel-Network counters. No packets or endpoints retained."""

import ctypes as ct
import os
import threading
import time
from uuid import UUID, uuid4

U32 = ct.c_uint32
U64 = ct.c_uint64
PTR = ct.c_void_p
GUID = ct.c_ubyte * 16
PROVIDER = UUID("7dd42a49-5329-4832-8dfd-43d979153a88").bytes_le
RECV = {11, 27, 43, 59}
SEND = {10, 26, 42, 58}


class Properties(ct.Structure):
    _fields_ = [
        ("length", U32),
        ("provider", U32),
        ("history", U64),
        ("stamp", U64),
        ("guid", GUID),
        ("clock", U32),
        ("flags", U32),
        ("kb", U32),
        ("minimum", U32),
        ("maximum", U32),
        ("file_mb", U32),
        ("mode", U32),
        ("flush", U32),
        ("enable", U32),
        ("age", U32),
        ("counts", U32 * 6),
        ("thread", PTR),
        ("file_offset", U32),
        ("name_offset", U32),
    ]


class Record(ct.Structure):
    _fields_ = [
        ("prefix", ct.c_byte * 24),
        ("provider", GUID),
        ("id", ct.c_uint16),
        ("version", ct.c_uint8),
        ("rest", ct.c_byte * 43),
        ("length", ct.c_uint16),
        ("extended", PTR),
        ("data", PTR),
        ("context", PTR),
    ]


Callback = ct.WINFUNCTYPE(None, ct.POINTER(Record))


class Log(ct.Structure):
    _fields_ = [
        ("path", ct.c_wchar_p),
        ("name", ct.c_wchar_p),
        ("stamp", U64),
        ("buffers", U32),
        ("mode", U32),
        ("event", ct.c_byte * 88),
        ("header", ct.c_byte * 280),
        ("on_buffer", PTR),
        ("size", U32),
        ("filled", U32),
        ("lost", U32),
        ("callback", Callback),
        ("kernel", U32),
        ("context", PTR),
    ]


def api(name, ret, *args):
    func = getattr(ct.windll.advapi32, name)
    func.restype = ret
    func.argtypes = args
    return func


start_trace = api("StartTraceW", U32, ct.POINTER(U64), ct.c_wchar_p, PTR)
control = api("ControlTraceW", U32, U64, ct.c_wchar_p, PTR, U32)
enable = api("EnableTraceEx2", U32, U64, PTR, U32, ct.c_ubyte, U64, U64, U32, PTR)
open_trace = api("OpenTraceW", U64, ct.POINTER(Log))
process_trace = api("ProcessTrace", U32, ct.POINTER(U64), U32, PTR, PTR)
close_trace = api("CloseTrace", U32, U64)


class Traffic:
    def __init__(self):
        self.lock = threading.Lock()
        self.thread = None
        self.error = None
        self.handle = U64()
        self.consumer = U64()
        self.counts = {}
        self.since = time.monotonic()
        self.lost = 0

    def event(self, ptr):
        ev = ptr.contents
        if ev.version or ev.length < 8 or not ev.data or bytes(ev.provider) != PROVIDER:
            return
        if ev.id in RECV:
            direction = 0
        elif ev.id in SEND:
            direction = 1
        else:
            return
        pid, size = (U32 * 2).from_address(ev.data)
        with self.lock:
            if pid in self.counts:
                self.counts[pid][direction] += size

    def start(self):
        if self.handle.value:
            return True
        if (
            ct.sizeof(PTR) != 8
            or ct.sizeof(Properties) != 120
            or Log.callback.offset != 424
            or Record.data.offset != 96
        ):
            self.error = 50
            return False
        self.error = None
        self.lost = 0
        self.name = f"CSMod-Traffic-{os.getpid()}-{uuid4().hex[:8]}"
        self.buf = ct.create_string_buffer(1024)
        props = Properties.from_buffer(self.buf)
        props.length = len(self.buf)
        props.guid = GUID.from_buffer_copy(uuid4().bytes_le)
        props.clock = 1
        props.flags = 0x20000
        props.kb = 64
        props.mode = 0x100
        props.flush = 1
        props.name_offset = ct.sizeof(Properties)
        rc = start_trace(ct.byref(self.handle), self.name, self.buf)
        if rc:
            self.handle = U64()
            self.error = rc
            return False
        try:
            self.log = Log(
                name=self.name, mode=0x10000100, callback=Callback(self.event)
            )
            self.consumer = U64(open_trace(ct.byref(self.log)))
            if self.consumer.value == U64(-1).value:
                self.error = ct.windll.kernel32.GetLastError() or 1
                self.consumer = U64()
                return False
            rc = enable(
                self.handle, GUID.from_buffer_copy(PROVIDER), 1, 5, 0, 0, 0, None
            )
            if rc:
                self.error = rc
                return False
            self.thread = threading.Thread(target=self.run, daemon=True)
            self.thread.start()
            self.since = time.monotonic()
            return True
        finally:
            if self.error or not self.thread:
                self.stop()

    def run(self):
        rc = process_trace(ct.byref(self.consumer), 1, None, None)
        if self.handle.value:
            self.error = rc or 1

    def stop(self):
        if self.handle.value:
            h = self.handle
            self.handle = U64()
            control(h, None, self.buf, 1)
        if self.consumer.value:
            close_trace(self.consumer)
        if self.thread:
            self.thread.join()
        self.thread = None
        self.consumer = U64()
        self.counts = {}

    def sample(self, pids):
        now = time.monotonic()
        with self.lock:
            dt = now - self.since
            previous = self.counts
            self.counts = {pid: [0, 0] for pid in pids}
            self.since = now
        if self.handle.value and self.log.lost != self.lost:
            self.lost = self.log.lost
            return {}
        if dt < 1 or self.error or not self.handle.value:
            return {}
        return {
            pid: (down / dt, up / dt)
            for pid, (down, up) in previous.items()
            if pid in self.counts
        }
