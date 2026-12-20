"""Internal helper for private device-side access to the Iridium.

Not part of the public workflow; used by the measurement scripts only.
Keep this interface out of every generated report.
"""
from __future__ import annotations

import re
import time
from pathlib import Path

import mido

PORT = "Iridium Keyboard (MIDI 2.0) MIDI 2.0"
VENDOR, MODEL, DEV = 0x3E, 0x28, 0x00
CMD_PREFIX = bytes((0x51, 0x55, 0x49, 0x52))


class Iridium:
    def __init__(self, port: str = PORT):
        self.out = mido.open_output(port)
        self.inp = mido.open_input(port)
        self._pids: dict[str, int] = {}
        self.drain()

    # ---- low level ------------------------------------------------------
    def _send(self, cmd: int, payload: bytes = b"") -> None:
        self.out.send(mido.Message("sysex", data=[VENDOR, MODEL, DEV, *CMD_PREFIX, cmd, *payload]))

    def _read(self, timeout: float = 0.12) -> bytes:
        """Collect all Waldorf QUIR SysEx responses within timeout.

        Accepts any message starting with the Waldorf header + QUIR prefix,
        regardless of the command byte — responses arrive in varying formats
        and are sometimes buffered until the next ping.
        """
        buf = bytearray()
        end = time.time() + timeout
        header = bytes([VENDOR, MODEL, DEV]) + CMD_PREFIX
        while time.time() < end:
            for m in self.inp.iter_pending():
                if m.type != "sysex":
                    continue
                d = bytes(m.data)
                if len(d) >= len(header) and d[:len(header)] == header:
                    buf += d[len(header):]
            time.sleep(0.005)
        return bytes(buf)

    def drain(self, quiet: float = 0.15, max_s: float = 20.0) -> int:
        total, t0 = 0, time.time()
        while time.time() - t0 < max_s:
            self._send(0x55)
            b = self._read(quiet)
            total += len(b)
            if not b:
                break
        return total

    # ---- shell ----------------------------------------------------------
    def line(self, text: str, wait: float = 0.10) -> None:
        """Queue one shell line (no output collection)."""
        self._send(0x57, b"." + text.encode("ascii") + b"\r")
        time.sleep(wait)

    def cmd(self, text: str, wait: float = 0.30, timeout: float = 2.0) -> str:
        """Send a shell command and collect its response.

        The Iridium buffers shell output and may only flush it on a subsequent
        ping (0x55). We therefore ping multiple times and accumulate everything
        until the timeout expires.
        """
        self.line(text)
        time.sleep(max(0.0, wait - 0.10))
        buf = b""
        # Ping up to 3 times to flush buffered output
        for i in range(3):
            self._send(0x55)
            buf += self._read(timeout / 3)
            if buf and (b"\r\n" in buf or b"\n" in buf):
                # Got a response with line terminator, one more ping to be safe
                if i >= 1:
                    break
        return buf.decode("ascii", "replace").strip()

    # ---- parameters -----------------------------------------------------
    def pid(self, name: str) -> int:
        if name not in self._pids:
            last = ""
            for _attempt in range(4):
                self.drain(quiet=0.15, max_s=2.0)
                last = self.cmd(f"find-pid {name}", wait=0.6, timeout=2.5)
                m = re.search(r"has pid\s+(-?\d+)", last)
                if m and int(m.group(1)) >= 0:
                    self._pids[name] = int(m.group(1))
                    break
                time.sleep(0.3)
            else:
                raise RuntimeError(f"no pid for {name!r}: {last!r}")
        return self._pids[name]

    def get(self, name: str) -> float:
        pid = self.pid(name)
        r = self.cmd(f"get-param {pid}", wait=0.25, timeout=2.0)
        m = re.search(rf"Param {pid} = ([\-0-9.]+)", r)
        if not m:
            raise RuntimeError(f"cannot parse get-param {pid} response: {r!r}")
        return float(m.group(1))

    def set_many(self, names_values, per_cmd: float = 0.04,
                 drain_every: int = 25) -> None:
        for i, (name, value) in enumerate(names_values, 1):
            self.line(f"set-param {name} {value:.6f}", wait=per_cmd)
            if i % drain_every == 0:
                self.drain(quiet=0.07)
        time.sleep(0.30)
        self.drain(quiet=0.10)

    # ---- notes (Part 1 = ch 6 -> 0-based 5) -----------------------------
    def note_on(self, note: int = 60, velocity: int = 100, channel: int = 5) -> None:
        self.out.send(mido.Message("note_on", note=note, velocity=velocity, channel=channel))

    def note_off(self, note: int = 60, channel: int = 5) -> None:
        self.out.send(mido.Message("note_off", note=note, velocity=0, channel=channel))

    def silence_part(self, channel: int = 5) -> None:
        self.out.send(mido.Message("control_change", control=123, value=0, channel=channel))

    def close(self) -> None:
        self.out.close()
        self.inp.close()

    def __enter__(self):
        return self

    def __exit__(self, *a):
        self.close()


def init_overrides(repo: Path | None = None) -> dict:
    """qpat overrides the converter produces for the Blofeld Init sound (A066)."""
    import sys
    repo = repo or Path(__file__).resolve().parent.parent
    sys.path.insert(0, str(repo))
    from bloridium import blofeld_dump as bd, qpat_map
    p = bd.parse_sndd((repo / "dumps/banks/A/A066.bin").read_bytes())
    ov, _ = qpat_map.blofeld_to_qpat_params(p)
    return ov
