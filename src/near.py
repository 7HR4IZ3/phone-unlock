"""Is the paired phone in Bluetooth range right now?  Usage: near.py <address> [seconds]

Opens a short connection to the phone's service directory, which every phone has.
The link must be authenticated with the key from pairing, so another device that
copies the phone's address does not pass. It opens no audio or other profile.
Prints JSON: {"near": bool, "rssi": number or null, "ms": number, "error": text}
"""
import array, fcntl, json, socket, struct, sys, time

SDP = 1
SOL_BLUETOOTH, BT_SECURITY, MEDIUM = 274, 4, 2  # medium: authenticated and encrypted
HCIGETCONNINFO, ACL_LINK = 0x800448D5, 1
SOL_HCI, HCI_FILTER = 0, 2


def read_rssi(address):
    """Signal strength of the open connection, or None if the adapter won't say.

    0 is a good signal and lower is weaker. This is not the usual dBm scale."""
    raw = bytes.fromhex(address.replace(":", ""))[::-1]
    with socket.socket(socket.AF_BLUETOOTH, socket.SOCK_RAW, socket.BTPROTO_HCI) as hci:
        hci.bind((0,))
        hci.settimeout(1)
        info = array.array("B", raw + bytes([ACL_LINK]) + bytes(17))
        fcntl.ioctl(hci.fileno(), HCIGETCONNINFO, info, True)
        handle = struct.unpack_from("<H", info, 8)[0]
        # Only pass on "command complete" events
        hci.setsockopt(SOL_HCI, HCI_FILTER, struct.pack("<IIIH2x", 1 << 4, 1 << 0x0E, 0, 0))
        opcode = (5 << 10) | 5
        hci.send(struct.pack("<BHBH", 1, opcode, 2, handle))
        end = time.monotonic() + 1
        while time.monotonic() < end:
            reply = hci.recv(260)
            if len(reply) >= 10 and struct.unpack_from("<H", reply, 4)[0] == opcode:
                return struct.unpack_from("<b", reply, 9)[0] if reply[6] == 0 else None
    return None


def typical_rssi(address):
    """Middle of five readings, because single ones jump around."""
    seen = []
    for _ in range(5):
        value = read_rssi(address)
        if value is not None:
            seen.append(value)
        time.sleep(0.02)
    return sorted(seen)[len(seen) // 2] if seen else None


def main():
    address, seconds = sys.argv[1], float(sys.argv[2]) if len(sys.argv) > 2 else 8
    start = time.monotonic()
    out = {"near": False, "rssi": None}
    try:
        with socket.socket(socket.AF_BLUETOOTH, socket.SOCK_SEQPACKET, socket.BTPROTO_L2CAP) as s:
            s.setsockopt(SOL_BLUETOOTH, BT_SECURITY, struct.pack("BB", MEDIUM, 0))
            s.settimeout(seconds)
            s.connect((address, SDP))
            # Ask for one public service record: a reply proves the phone is there now
            query = bytes.fromhex("3503191002" "0001" "00")
            s.send(struct.pack(">BHH", 2, 1, len(query)) + query)
            if not s.recv(1024):
                raise OSError("no reply")
            level = s.getsockopt(SOL_BLUETOOTH, BT_SECURITY, 2)[0]
            if level < MEDIUM:
                raise OSError("connection was not authenticated")
            out["near"] = True
            try:
                out["rssi"] = typical_rssi(address)
            except OSError as e:
                out["rssi_error"] = str(e)
    except (OSError, ValueError) as e:
        out["error"] = str(e) or type(e).__name__
    out["ms"] = round((time.monotonic() - start) * 1000)
    print(json.dumps(out))


if __name__ == "__main__":
    main()
