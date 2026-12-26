# How it works

One small Node.js service runs in the desktop session. The iPhone proves itself, the laptop checks over Bluetooth that it is near, and then the lock screen opens. Only the [USB cable](#the-usb-cable-usbpy) works a little differently.

```
iPhone                               Laptop
  start  ───────────────────────────▶ starts the Bluetooth check
  Face ID                             (check finishes meanwhile)
  proof  ───────────────────────────▶ proof right? iPhone near? → unlock
```

Starting the Bluetooth check at the first request hides nearly all of its time behind Face ID.

## The fast local shortcut

Plain HTTP on port 8379, found by the laptop's `.local` name.

1. `GET /start` returns a one-time number, valid for 60 seconds.
2. The Actions app asks for Face ID.
3. The shortcut works out SHA-256 of the key followed by the number.
4. `GET /unlock/<hash>` unlocks, if the hash is right and the iPhone is near.

The key itself never crosses the Wi-Fi, and a number can't be used twice. Each connection is closed after its answer, so other devices can't use up all the connections with finished ones.

## The Tailscale shortcut

HTTPS through `tailscale serve` to port 8378 on the laptop itself. It sends its key to `/api/shortcut/ready` first and, after Face ID, to `/api/shortcut/unlock`. The laptop stores only a hash of this key.

## The web page

A passkey page on the same HTTPS address. A service worker keeps the page on the iPhone, and one unused challenge is fetched ahead of time, so the prompt can appear without waiting for the network. iOS always shows a sheet with a Continue button first, and a website can't skip it.

## The USB cable (`usb.py`)

A small helper waits for the chosen iPhone to be plugged in. While the laptop's screen is locked, it asks the iPhone five times a second whether it is locked. This uses the trust that you give with "Trust This Computer?", over one encrypted connection that stays open.

When the answer changes from locked to unlocked, the laptop opens. There is no Bluetooth check here, because the cable already shows that the iPhone is near, and its certificate shows that it is the right one. What was seen before counts only on the same plug-in and during the same screen lock. Any other answer, or none, never opens it.

`phone-unlock usb on` remembers the iPhone's serial number and certificate, and refuses an iPhone other than the one chosen for Bluetooth.

## The Bluetooth check (`near.py`)

It opens a short connection to the iPhone's service directory and requires the connection to be authenticated with the pairing key, so copying the iPhone's address isn't enough. It then takes the middle of five signal readings. On this scale 0 is a good signal and lower is weaker; it isn't dBm. The limit used here is -30.

A "near" answer is reused for at most 10 seconds, or 2 seconds when a new run starts.

## Unlocking

The service finds Ambxst's Quickshell process, runs `qs ipc --pid <pid> call lockscreen unlock`, and confirms with `hyprctl -j locked` that the screen really opened.

## Files

| Where | What |
|---|---|
| `src/server.js` | The page, both shortcuts, and their rules |
| `src/lib.js` | Settings, keys, Bluetooth and lock screen helpers |
| `src/cli.js` | The `phone-unlock` command |
| `src/near.py` | The Bluetooth check |
| `src/usb.py` | Watches the iPhone on the cable |
| `src/page.html`, `src/sw.js` | The passkey page |
| `src/shortcut.html`, `src/local.html` | Step-by-step guides for building the shortcuts |
| `systemd/phone-unlock.service` | The user service |
| `experiments/ancs.py` | An abandoned idea, see [Findings](findings.md) |
| `~/.local/state/phone-unlock/` | Keys and settings, readable only by the user. **Never commit these** |
