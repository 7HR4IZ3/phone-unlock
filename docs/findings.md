# Findings

From building and testing this on 25–26 December 2026, on a CachyOS laptop with an iPhone. Times come from the laptop's log.

## Speed

Measured from the first request reaching the laptop until the screen opened. The moment between the tap and that request isn't included.

| Run | 1 | 2 | 3 | 4 | Middle |
|---|---|---|---|---|---|
| Fast local shortcut | 3.0 s | 2.9 s | 2.8 s | 2.9 s | **2.9 s** |
| Tailscale shortcut | 3.5 s | 3.5 s | 3.6 s | – | **3.5 s** |
| Web page with a passkey | 4.1 s | 2.5 s | 2.0 s | – | 2.5 s |

- The two shortcuts were measured back to back. The page was measured earlier, and its clock starts at a different point, so don't compare it directly with them.
- About 2.7 s of the fast shortcut is the iPhone running it and Face ID. The laptop needs about 0.16 s after that.
- The Bluetooth check usually takes 0.2–1.2 s and finishes during Face ID.
- In everyday use, earlier runs of the Tailscale shortcut took anywhere from 1.7 to 10 s until Face ID was done.

One request and answer over the iPhone's hotspot:

| Path | Time |
|---|---|
| Local | about 20–60 ms |
| Tailscale, direct | about 130 ms |
| Tailscale, relayed through a distant server | about 500 ms |

Tailscale doesn't always connect directly on the hotspot, which is why going local helped.

## What worked

- **Starting the Bluetooth check before Face ID**, so the two happen together.
- **A connection authenticated with the pairing key** as the nearby check.
- **An iPhone shortcut** with Face ID from the Actions app. It avoids the Continue tap that iOS shows for passkeys.
- **Local HTTP with a one-time number**, which needs no certificate and never sends the key.
- **Cancelling Face ID** in the fast shortcut leaves the laptop locked: the unlock request is never sent. This wasn't checked separately for the Tailscale shortcut.

## The USB cable

Tested with iOS 27 on 26 December 2026:

- The iPhone reports `PasswordProtected` as true while locked and false once unlocked.
- Waking the screen without unlocking doesn't count: for 30 seconds, all 117 answers said locked.
- One answer takes about 2 ms over a connection that stays open.
- After plugging in, the first answer came about 1 second later.
- With a Bluetooth check as well, the laptop opened about 2.5 s after the iPhone, because the check took 2.3 s. It was dropped for the cable: the certificate already proves which iPhone it is. Without the check, the laptop's part took 0.14–0.15 s in four runs. Noticing the unlock adds up to 0.2 s.
- Left unlocked for 12 seconds while the laptop was locked, the iPhone didn't open it.
- Not tested: an iPhone that has been locked for over an hour before it is plugged in. iOS can hold back USB data then, so the laptop may not see it locked first, and would stay locked.

## What didn't work

### Unlocking with Bluetooth only

The idea: the shortcut shows a notification on the iPhone, and the laptop reads it the way a smartwatch does, through Apple's notification service (ANCS). No network needed.

- The laptop could connect (channel 31 over classic Bluetooth), get permission and receive notifications.
- The iPhone then stopped answering requests for their text, after first sending its backlog of about 27 notifications. Without that stream, 14 of 14 requests were answered.
- Waiting 15 seconds, leaving pauses, and asking for other connection modes or larger packets didn't help.
- The iPhone always paired over classic Bluetooth, never Bluetooth Low Energy, which this service is designed for.

The code is in `experiments/ancs.py`.

### BlueZ's own signal strength

It can be an old value left from an earlier scan, and Bluetooth Low Energy scans never saw the iPhone. Don't use it to decide whether the iPhone is near.

### Listening for lock messages over USB

An iPhone may also announce lock changes over USB. The listener stopped when the cable was unplugged during the test, so this wasn't really tried. Asking repeatedly was simple and fast enough.

### A strict distance limit

A limit of -20 nearly refused an iPhone that was close; accepted runs reached -22. The limit is now -30.

## Mistakes worth remembering

- **Keeping a check that no longer added anything.** Bluetooth was kept for the cable until the certificate check was in place, and then only made it slower.
- **Reusing a Bluetooth answer between runs** spoiled the timings and made one run about 0.3 s slower, because the answer ran out during Face ID. A new run now starts a new check if the last one is over 2 seconds old.
- **Closing "idle" connections in Node** also closes new ones that haven't sent a request yet. Sending `Connection: close` with each answer solved the crowding instead.

## Ideas left

- Start the shortcut from the Action Button or Back Tap. Only the iPhone's side has time left to save.
- Remove the final notification from the shortcut. It finishes sooner, but no longer says why a run failed.
- Check that everything comes back after a restart and after sleep.
