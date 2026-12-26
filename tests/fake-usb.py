"""A stand-in for usbmuxd with an iPhone, and for Hyprland's socket. Files in the given
folder control it: plugged (a number, or empty), phone (true, false or other JSON),
identity (real or copycat), bluetooth, locked (the laptop's screen), drop (cuts sessions)."""
import json, os, plistlib, socket, ssl, struct, subprocess, sys, threading, time

DIR, SERIAL = sys.argv[1], "00008000-000FAKE000000001"
read = lambda name: open(f"{DIR}/{name}").read().strip()
for who in ("real", "copycat", "laptop"):
    subprocess.run(["openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-subj", f"/CN={who}", "-days", "2",
                    "-keyout", f"{DIR}/{who}.key", "-out", f"{DIR}/{who}.pem"], check=True, capture_output=True)


def exactly(c, n):
    data = b""
    while len(data) < n:
        part = c.recv(n - len(data))
        if not part:
            raise OSError
        data += part
    return data


def phone(c):
    cut = os.path.exists(f"{DIR}/drop")
    def get():
        return plistlib.loads(exactly(c, struct.unpack(">I", exactly(c, 4))[0]))
    def put(value):
        body = plistlib.dumps(value)
        c.sendall(struct.pack(">I", len(body)) + body)
    get()
    put({"Request": "StartSession", "EnableSessionSSL": True, "SessionID": "x"})
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    who = read("identity")
    context.load_cert_chain(f"{DIR}/{who}.pem", f"{DIR}/{who}.key")
    c = context.wrap_socket(c, server_side=True)
    while True:
        key = get()["Key"]
        if not read("plugged"):
            raise OSError
        if os.path.exists(f"{DIR}/drop"):
            os.remove(f"{DIR}/drop")
            raise OSError
        value = {"PasswordProtected": lambda: json.loads(read("phone")), "BluetoothAddress": lambda: read("bluetooth").lower(), "DeviceName": lambda: "Fake iPhone"}[key]()
        put({"Request": "GetValue", "Key": key, **({} if value is None else {"Value": value})})


def mux(c):
    def put(value):
        body = plistlib.dumps(value)
        c.sendall(struct.pack("<IIII", 16 + len(body), 1, 8, 1) + body)
    device = lambda n: {"DeviceID": int(n), "Properties": {"SerialNumber": SERIAL, "ConnectionType": "USB"}}
    try:
        while True:
            message = plistlib.loads(exactly(c, struct.unpack("<IIII", exactly(c, 16))[0] - 16))
            kind = message["MessageType"]
            if kind == "ListDevices":
                put({"DeviceList": [device(read("plugged"))] if read("plugged") else []})
            elif kind == "ReadPairRecord":
                put({"PairRecordData": plistlib.dumps({"HostID": "h", "SystemBUID": "b", "HostCertificate": open(f"{DIR}/laptop.pem", "rb").read(), "HostPrivateKey": open(f"{DIR}/laptop.key", "rb").read()})} if os.path.exists(f"{DIR}/trusted") else {"MessageType": "Result", "Number": 2})
            elif kind == "Connect":
                put({"MessageType": "Result", "Number": 0})
                return phone(c)
            elif kind == "Listen":
                put({"MessageType": "Result", "Number": 0})
                last = ""
                while True:
                    now = read("plugged")
                    if now != last:
                        if last:
                            put({"MessageType": "Detached", "DeviceID": int(last)})
                        if now:
                            put({"MessageType": "Attached", **device(now)})
                        last = now
                    time.sleep(0.02)
    except (OSError, ValueError, KeyError):
        pass
    finally:
        c.close()


def hyprland(c):
    c.recv(100)
    c.sendall(json.dumps({"locked": read("locked") == "true"}).encode())
    c.close()


def serve(path, handle):
    s = socket.socket(socket.AF_UNIX)
    s.bind(path)
    s.listen(20)
    while True:
        threading.Thread(target=handle, args=(s.accept()[0],), daemon=True).start()


os.makedirs(f"{DIR}/hypr/test")
threading.Thread(target=serve, args=(f"{DIR}/hypr/test/.socket.sock", hyprland), daemon=True).start()
print("ready", flush=True)
serve(f"{DIR}/usbmuxd", mux)
