"""ABANDONED: the iPhone stops answering part-way. See ../docs/findings.md.

Pass on notifications that the iPhone's Shortcuts app shows.  Usage: ancs.py <address>

Uses Apple's notification service (ANCS), as smartwatches do, over the normal Bluetooth
pairing. The laptop opens the connection itself, authenticated with the pairing key, and
keeps trying while the phone is away. It was meant to run only while the screen is locked.

For each notification it asks which app it came from, and nothing else unless that is
Shortcuts. Prints JSON lines: {"state": ...} and {"text": ..., "rssi": ..., "waited": bool}
"""
import json, os, socket, struct, sys, time, uuid

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'src'))
from near import BT_SECURITY, MEDIUM, SOL_BLUETOOTH, typical_rssi  # noqa: E402

ATT = 31
APP = "com.apple.shortcuts"
raw = lambda text: uuid.UUID(text).bytes[::-1]
SERVICE = raw("7905f431-b5ce-4e99-a40f-4b1e122d00d0")
PARTS = {
    raw("9fbf120d-6301-42d9-8c58-25e699a21dbd"): "events",
    raw("69d1d8f3-45e1-49a8-9821-9bbdfdaad9d9"): "control",
    raw("22eac6e9-24d6-4bb5-be44-b36ace7c7bfb"): "answers",
}
APP_ID, MESSAGE, MAX_TEXT = 0, 3, 200
LATEST = 10


def emit(**line):
    print(json.dumps(line), flush=True)


class Phone:
    def __init__(self, address):
        self.address = address
        self.handles = {}
        self.new, self.waiting = [], []  # notification ids still to look at
        self.buffer = b""
        self.last_packet, self.settled = 0.0, False
        self.sock = socket.socket(socket.AF_BLUETOOTH, socket.SOCK_SEQPACKET, socket.BTPROTO_L2CAP)
        self.sock.setsockopt(SOL_BLUETOOTH, BT_SECURITY, struct.pack("BB", MEDIUM, 0))
        self.sock.settimeout(10)
        self.sock.connect((address, ATT))
        if self.sock.getsockopt(SOL_BLUETOOTH, BT_SECURITY, 2)[0] < MEDIUM:
            raise OSError("connection was not authenticated")

    def receive(self, timeout):
        """Wait for one packet. Sorts notifications away and returns replies to requests."""
        self.sock.settimeout(max(timeout, 0.01))
        try:
            packet = self.sock.recv(1024)
        except TimeoutError:
            return None
        if not packet:
            raise OSError("the phone closed the connection")
        self.last_packet = time.monotonic()
        op = packet[0]
        if op in (0x1B, 0x1D):  # notification, indication
            if op == 0x1D:
                self.sock.send(b"\x1e")
            handle, value = struct.unpack_from("<H", packet, 1)[0], packet[3:]
            if handle == self.handles.get("answers"):
                self.buffer += value
            elif handle == self.handles.get("events") and len(value) == 8 and value[0] == 0:
                (self.waiting if value[1] & 4 else self.new).append(value[4:8])
            return None
        if op == 0x02:  # the phone asks for our packet size
            self.sock.send(b"\x03" + struct.pack("<H", 517))
            return None
        if op % 2 == 0 and op < 0x1E:  # the phone looks for services here: there are none
            self.sock.send(struct.pack("<BBHB", 1, op, struct.unpack_from("<H", packet, 1)[0] if len(packet) > 2 else 0, 0x0A))
            return None
        return packet

    def request(self, packet, timeout=8):
        """Send a request. Returns the reply, or the error number the phone gave."""
        self.sock.settimeout(5)
        self.sock.send(packet)
        end = time.monotonic() + timeout
        while time.monotonic() < end:
            reply = self.receive(end - time.monotonic())
            if reply and reply[0] == packet[0] + 1:
                return reply
            if reply and reply[0] == 1 and len(reply) >= 5 and reply[1] == packet[0]:
                return reply[4]
        raise OSError("the phone did not reply")

    def subscribe(self):
        reply = self.request(b"\x06" + struct.pack("<HHH", 1, 0xFFFF, 0x2800) + SERVICE)
        if isinstance(reply, int):
            raise OSError("the phone offers no notifications")
        handle, last = struct.unpack_from("<HH", reply, 1)
        while handle <= last:
            reply = self.request(b"\x08" + struct.pack("<HHH", handle, last, 0x2803))
            if isinstance(reply, int):
                break
            for i in range(2, len(reply), reply[1]):
                found, _, value = struct.unpack_from("<HBH", reply, i)
                part = PARTS.get(reply[i + 5:i + reply[1]])
                if part:
                    self.handles[part] = value
                handle = found + 1
        if len(self.handles) < 3:
            raise OSError("the phone offers no notifications")
        for part in ("answers", "events"):
            if isinstance(self.request(b"\x12" + struct.pack("<HH", self.handles[part] + 1, 1)), int):
                raise OSError("the phone does not share its notifications")

    def ask(self, notification, attribute, limit=b""):
        """One attribute of one notification, or None if it is gone or not allowed."""
        self.buffer = b""
        head = b"\x00" + notification + bytes([attribute])
        reply = self.request(b"\x12" + struct.pack("<H", self.handles["control"]) + head + limit)
        if isinstance(reply, int):
            return None
        end = time.monotonic() + 3
        while time.monotonic() < end:  # long answers come in pieces
            if len(self.buffer) >= 8 and self.buffer[:6] == head:
                size = struct.unpack_from("<H", self.buffer, 6)[0]
                if len(self.buffer) >= 8 + size:
                    return self.buffer[8:8 + size].decode("utf-8", "replace")
            self.receive(end - time.monotonic())
        return None

    def run(self):
        while True:
            # New ones first, then those that were already there, latest first
            if self.new:
                notification, waited = self.new.pop(0), False
            elif self.waiting and not self.settled:
                # On connecting, everything already on the phone arrives in one burst, and
                # the phone loses requests made during it.
                self.receive(0.12)
                if time.monotonic() - self.last_packet >= 0.12:
                    self.settled = True
                    self.waiting = self.waiting[-LATEST:]  # codes are only valid for a minute
                continue
            elif self.waiting:
                notification, waited = self.waiting.pop(), True
            else:
                self.receive(30)
                continue
            if self.ask(notification, APP_ID) != APP:
                continue
            text = self.ask(notification, MESSAGE, struct.pack("<H", MAX_TEXT))
            if text:
                try:
                    rssi = typical_rssi(self.address)
                except OSError:
                    rssi = None
                emit(text=text, rssi=rssi, waited=waited)


def slept():
    """Seconds the laptop has spent asleep since it started."""
    return time.clock_gettime(time.CLOCK_BOOTTIME) - time.clock_gettime(time.CLOCK_MONOTONIC)


def main():
    address, last_error, since, asleep = sys.argv[1], None, time.monotonic(), slept()
    while True:
        start, phone = time.monotonic(), None
        try:
            phone = Phone(address)
            phone.subscribe()
            emit(state="connected", ms=round((time.monotonic() - start) * 1000))
            last_error, since = None, time.monotonic()
            phone.run()
        except OSError as e:
            if str(e) != last_error:
                last_error = str(e)
                emit(state="not connected", error=last_error)
        finally:
            if phone:
                phone.sock.close()
        # Try often at first and right after waking up, less often when the phone stays away
        end = time.monotonic() + (2 if time.monotonic() - since < 180 else 8)
        while time.monotonic() < end:
            time.sleep(0.25)
            if slept() - asleep > 1:
                asleep, since = slept(), time.monotonic()
                break


if __name__ == "__main__":
    main()
