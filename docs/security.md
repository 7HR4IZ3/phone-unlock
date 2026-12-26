# Security

## What protects the laptop

- **The iPhone must be near.** Every way in needs a live Bluetooth connection made with the pairing key, or the USB cable.
- **Each way in needs its own proof:** a passkey, a random 256-bit key, or the certificate of the iPhone on the cable. A passkey works only with this laptop's address.
- **What the passkey and the fast shortcut send works only once.** The Tailscale shortcut sends its key each time, but inside Tailscale's encrypted connection.
- **The page and Tailscale shortcut are only reachable from your own Tailscale network.**
- **Setup links** work once, for 15 minutes, and only for the way in they were made for.

## What to know

- **Face ID in the shortcuts is checked only on the iPhone.** The laptop can't see it. Someone with the key and the nearby iPhone could skip it. Only the web page proves Face ID to the laptop.
- **The cable is less strict, so it starts off.** The laptop only sees that the iPhone was unlocked. The iPhone's passcode works as well as Face ID, and unlocking it for any reason opens the laptop. Someone who knows the passcode and has the iPhone can open it.
- **A copycat on the cable is refused.** The iPhone must prove it holds the key of the certificate seen during setup. Copying its serial number isn't enough.
- **The shortcuts contain their keys.** Don't share them.
- **The fast shortcut's key is stored readable on the laptop,** because the laptop has to work out the same hash. The file can only be read by your user, but anything running as your user can already open the lock screen anyway.
- **Port 8379 is open on Wi-Fi.** Others on the same network can make the fast shortcut fail for a while, but can't unlock without the key.
- **The distance is rough.** Bluetooth strength changes with walls, pockets and bodies. It means "around here", not an exact distance.

## If the iPhone is lost

Run `phone-unlock revoke`, remove the iPhone from the laptop's Bluetooth devices, and remove it from Tailscale.

## Reporting a problem

Please don't open a public issue for a security problem. [Report it privately](https://github.com/7HR4IZ3/phone-unlock/security/advisories/new) instead.
