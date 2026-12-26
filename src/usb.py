"""Notice when the iPhone on the USB cable is unlocked.

Usage: usb.py setup             describe the connected iPhone, once
       usb.py watch <id> <cert> report each time it is locked or unlocked

Uses the trust ("Trust This Computer?") that the iPhone and this laptop already share.
The iPhone has to prove that it holds the key of the certificate seen during setup, so
another device that copies its serial number does not pass.

An unlock only counts if the iPhone was seen locked first, on the same plug-in and
during the same screen lock. Prints JSON lines, and stops when its input closes.
"""
import hashlib, json, os, plistlib, select, socket, ssl, struct, sys, time

MUX = os.environ.get("PHONE_UNLOCK_USBMUXD", "/var/run/usbmuxd")
LOCKDOWN_PORT = 62078
POLL, IDLE = 0.2, 1.0  # seconds, while the screen is locked and unlocked


class NotTrusted(Exception):
    pass


class WrongPhone(Exception):
    pass


def emit(**line):
    print(json.dumps(line), flush=True)


def read_exactly(sock, size):
    data = b""
    while len(data) < size:
        part = sock.recv(size - len(data))
        if not part:
            raise OSError("connection closed")
        data += part
    return data


class Mux:
    """A connection to usbmuxd, the system service that talks to iPhones over USB."""

    def __init__(self):
        self.sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        self.sock.settimeout(5)
        self.sock.connect(MUX)

    def send(self, kind, **values):
        body = plistlib.dumps({"MessageType": kind, "ProgName": "phone-unlock", "ClientVersionString": "1", **values})
        self.sock.sendall(struct.pack("<IIII", 16 + len(body), 1, 8, 1) + body)

    def receive(self):
        size = struct.unpack("<IIII", read_exactly(self.sock, 16))[0]
        if not 16 <= size <= 1 << 20:
            raise OSError("bad message from usbmuxd")
        return plistlib.loads(read_exactly(self.sock, size - 16))

    def ask(self, kind, **values):
        self.send(kind, **values)
        return self.receive()

    def close(self):
        self.sock.close()


def usb_phones():
    mux = Mux()
    try:
        found = mux.ask("ListDevices").get("DeviceList", [])
    finally:
        mux.close()
    return [(d["DeviceID"], d["Properties"]["SerialNumber"]) for d in found if d["Properties"].get("ConnectionType") == "USB"]


def pair_record(serial):
    mux = Mux()
    try:
        data = mux.ask("ReadPairRecord", PairRecordID=serial).get("PairRecordData")
    finally:
        mux.close()
    if not data:
        raise NotTrusted("the iPhone does not trust this laptop yet")
    return plistlib.loads(data)


def tls_context(record):
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    context.check_hostname = False
    context.verify_mode = ssl.CERT_NONE  # self-signed: Phone compares the certificate itself
    context.set_ciphers("DEFAULT:@SECLEVEL=0")
    # The ssl module only reads files, and these must not touch the disk
    files = []
    try:
        for pem in (record["HostCertificate"], record["HostPrivateKey"]):
            fd = os.memfd_create("phone-unlock")
            files.append(fd)
            os.write(fd, pem)
        context.load_cert_chain(*(f"/proc/self/fd/{fd}" for fd in files))
    finally:
        for fd in files:
            os.close(fd)
    return context


class Phone:
    """A session with the iPhone's own settings service."""

    def __init__(self, device, serial, certificate=None):
        record = pair_record(serial)
        mux = Mux()
        self.sock = mux.sock
        try:
            if mux.ask("Connect", DeviceID=device, PortNumber=socket.htons(LOCKDOWN_PORT)).get("Number") != 0:
                raise OSError("could not connect to the iPhone")
            reply = self.ask("StartSession", HostID=record["HostID"], SystemBUID=record["SystemBUID"])
            if reply.get("Error") in ("InvalidHostID", "InvalidPairRecord"):
                raise NotTrusted("the iPhone does not trust this laptop any more")
            if reply.get("Error") or not reply.get("EnableSessionSSL"):
                raise OSError(reply.get("Error", "the iPhone did not offer an encrypted session"))
            self.sock = tls_context(record).wrap_socket(self.sock)
            self.certificate = hashlib.sha256(self.sock.getpeercert(True) or b"").hexdigest()
            if certificate and self.certificate != certificate:
                raise WrongPhone("this is not the iPhone from setup")
        except BaseException:
            self.close()
            raise

    def ask(self, request, **values):
        body = plistlib.dumps({"Label": "phone-unlock", "Request": request, **values})
        self.sock.sendall(struct.pack(">I", len(body)) + body)
        size = struct.unpack(">I", read_exactly(self.sock, 4))[0]
        if size > 1 << 20:
            raise OSError("bad message from the iPhone")
        return plistlib.loads(read_exactly(self.sock, size))

    def value(self, key):
        reply = self.ask("GetValue", Key=key)
        if "Value" not in reply:
            raise OSError(f"no {key}: {reply.get('Error', 'unknown')}")
        return reply["Value"]

    def locked(self):
        """True or False. Anything else is an error, never an unlock."""
        value = self.value("PasswordProtected")
        if not isinstance(value, bool):
            raise OSError("unexpected lock state")
        return value

    def close(self):
        self.sock.close()


def screen_locked():
    path = os.path.join(os.environ["XDG_RUNTIME_DIR"], "hypr", os.environ["HYPRLAND_INSTANCE_SIGNATURE"], ".socket.sock")
    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as s:
        s.settimeout(2)
        s.connect(path)
        s.sendall(b"j/locked")
        reply = b""
        while part := s.recv(1024):
            reply += part
    return json.loads(reply)["locked"] is True


def watch(serial, certificate):
    listener, device, phone, was_locked, problem = None, None, None, None, None

    def drop():
        nonlocal phone
        if phone:
            phone.close()
        phone = None

    def report(text):
        nonlocal problem
        if text != problem and text:
            emit(event="problem", text=text)
        problem = text

    while True:
        if not listener:
            drop()
            device = was_locked = None
            try:
                listener = Mux()
                listener.send("Listen")
            except OSError:  # usbmuxd only runs once a phone has been plugged in
                listener = None
                time.sleep(3)
                continue

        try:
            locked_screen = device is not None and screen_locked()
        except (OSError, ValueError, KeyError) as e:
            report(f"cannot ask Hyprland: {e}")
            locked_screen = False
        wait = None if device is None else POLL if locked_screen else IDLE
        ready = select.select([listener.sock, 0], [], [], wait)[0]
        if 0 in ready and not os.read(0, 1024):
            return  # server.js has stopped
        if listener.sock in ready:
            try:
                message = listener.receive()
            except (OSError, ValueError):
                listener.close()
                listener = None
                continue
            kind, properties = message.get("MessageType"), message.get("Properties", {})
            if kind == "Attached" and properties.get("SerialNumber") == serial and properties.get("ConnectionType") == "USB":
                drop()
                device, was_locked = message["DeviceID"], None
            elif kind == "Detached" and message.get("DeviceID") == device:
                drop()
                device = was_locked = None
            continue

        if not locked_screen:
            drop()
            was_locked = None
            continue
        try:
            if not phone:
                phone = Phone(device, serial, certificate)
            now_locked = phone.locked()
        except (WrongPhone, NotTrusted) as e:
            report(str(e))
            drop()
            device = was_locked = None  # nothing more until it is plugged in again
            continue
        except (OSError, ValueError, KeyError) as e:
            drop()  # try again; still the same plug-in, so what was seen before still counts
            report(f"{e}")
            time.sleep(0.3)
            continue
        report(None)
        if was_locked and not now_locked:
            emit(event="unlocked")
        elif now_locked and was_locked is False:
            emit(event="locked")
        elif was_locked is None:
            emit(event="watching", phone="locked" if now_locked else "unlocked")
        was_locked = now_locked


def setup():
    try:
        phones = usb_phones()
        if len(phones) != 1:
            return emit(error="Plug in one iPhone." if not phones else "Plug in only one iPhone.")
        phone = Phone(*phones[0])
        emit(id=phones[0][1], certificate=phone.certificate, bluetoothAddress=phone.value("BluetoothAddress").upper(), name=phone.value("DeviceName"), locked=phone.locked())
        phone.close()
    except NotTrusted:
        emit(error="Unlock the iPhone, run “idevicepair pair”, and tap Trust on the iPhone.")
    except (OSError, ValueError, KeyError) as e:
        emit(error=f"Could not reach the iPhone over USB: {e}")


if __name__ == "__main__":
    if sys.argv[1:] == ["setup"]:
        setup()
    elif len(sys.argv) == 4 and sys.argv[1] == "watch":
        watch(sys.argv[2], sys.argv[3])
    else:
        sys.exit(__doc__)
