<div align="center">

<img src="src/icon.png" width="72" alt="">

# Phone Unlock

**Unlock your Hyprland lock screen with your iPhone and Face ID, instead of typing your password.**

[Install](#install) · [Use](#use) · [Troubleshooting](#troubleshooting) · [How it works](docs/how-it-works.md) · [Security](docs/security.md) · [Findings](docs/findings.md)

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/unlock-dark.png">
  <img src="docs/images/unlock-light.png" width="260" alt="The unlock page: “Keep your iPhone near the laptop” above a button, “Unlock with Face ID”">
</picture>
&nbsp;&nbsp;
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/guide-dark.png">
  <img src="docs/images/guide-light.png" width="260" alt="The guide for building the fast shortcut, with buttons that copy the key and addresses">
</picture>

</div>

Start a shortcut on your iPhone, look at it, and the laptop opens. In tests on one laptop
that took about 2.9 seconds. With the iPhone on the USB cable there is nothing to start: the
laptop opens within about 0.4 seconds of the iPhone.

- **Only when you're there.** The laptop checks over Bluetooth that your paired iPhone is
  nearby before it unlocks. Over the cable, the iPhone proves itself with its certificate.
- **No account and no server of ours.** Your iPhone talks to your laptop directly, or
  through your own Tailscale network.
- **Or just use the cable.** With the iPhone plugged in, unlocking it can unlock the laptop
  too.
- **Your password keeps working.** If anything fails, type it as before.

> [!WARNING]
> This is a young personal project without an independent security review, and it opens
> your lock screen. Read [Security](docs/security.md) before you use it. Except for the web
> page, Face ID is checked only on the iPhone.

## Four ways to unlock

| | Works over | Taps |
| --- | --- | --- |
| **Fast shortcut** | The same Wi-Fi, or your iPhone's hotspot | Start it, then Face ID |
| **Tailscale shortcut** | Any network | Start it, then Face ID |
| **Web page with a passkey** | Any network, through Tailscale | Open it, tap Continue, then Face ID |
| **USB cable** | The cable, no network needed | Unlock the iPhone as usual |

Set up the ones you want. The fast one is best for every day, and the others are good
backups for networks that stop devices from reaching each other. The cable suits you if you
often charge your iPhone from the laptop.

## Requirements

- Linux with [Hyprland](https://hypr.land) and the
  [Ambxst](https://github.com/Axenide/Ambxst) shell. For another lock screen, see
  [below](#other-lock-screens).
- Bluetooth (BlueZ), and Wi-Fi for the fast shortcut
- [Tailscale](https://tailscale.com) on both devices, with HTTPS turned on. The fast
  shortcut needs it only during setup, and the cable doesn't need it.
- Node.js 22 or later, Python 3, qrencode, and Avahi for the laptop's `.local` name
- For the cable: usbmuxd and libimobiledevice
- An iPhone with Face ID. The shortcuts also need the free **Actions** app.

On Arch Linux:

```sh
sudo pacman -S --needed nodejs npm python qrencode bluez bluez-utils avahi tailscale usbmuxd libimobiledevice
```

It has been tested on one CachyOS laptop with one iPhone.

## Install

1. Get the code and install it for your user:

   ```sh
   git clone https://github.com/7HR4IZ3/phone-unlock.git
   cd phone-unlock
   ./install.sh
   ```

2. Publish the page to your own Tailscale devices:

   ```sh
   sudo tailscale serve --bg 8378
   ```

3. Pair your iPhone with the laptop over Bluetooth. Then choose it, and check that the
   laptop sees it:

   ```sh
   phone-unlock bluetooth
   phone-unlock near
   ```

4. For the fast shortcut, let your Wi-Fi reach port 8379 if you use a firewall. With UFW,
   and `wlan0` as the Wi-Fi device:

   ```sh
   sudo ufw allow in on wlan0 to any port 8379 proto tcp
   ```

5. Set up the ways to unlock that you want. Each command shows a QR code that works once,
   for 15 minutes. Scan it with Tailscale on, and follow the steps on the page.

   ```sh
   phone-unlock local      # fast shortcut
   phone-unlock shortcut   # Tailscale shortcut
   phone-unlock enroll     # passkey for the web page
   ```

6. To use the cable, plug the iPhone in, unlock it, and run:

   ```sh
   idevicepair pair        # then tap Trust on the iPhone, and run it once more
   phone-unlock usb on
   ```

   > [!NOTE]
   > From then on, unlocking the iPhone for any reason also opens the laptop while it is
   > plugged in, and the iPhone's passcode works too, not only Face ID.

**Try it safely:** lock the screen and run it once, then once more and cancel Face ID. The
laptop should stay locked.

**Update:** run `git pull && ./install.sh`. Your keys and settings are kept.

## Use

Lock the laptop, then start the shortcut. To reach it quickly, put it on the **Action
Button**, or on **Back Tap** under Settings → Accessibility → Touch.

With the cable, just unlock the iPhone, and the laptop opens right after it. It has to have
been locked while the laptop was locked, so an iPhone that is already unlocked doesn't open
it.

For the other ways, you need:

- Bluetooth on for both, with the iPhone near the laptop
- The laptop awake and connected
- For the fast shortcut, both on the same Wi-Fi or hotspot. For the Tailscale shortcut and
  the web page, Tailscale on.

After a restart, the first login still needs your password: this only opens the lock screen.

### Commands

| Command | What it does |
| --- | --- |
| `phone-unlock status` | Shows what is set up |
| `phone-unlock near` | Runs the Bluetooth check once |
| `phone-unlock range -30` | Sets the weakest signal that counts as near. 0 is strong, and lower is weaker; `off` accepts anything in range |
| `phone-unlock bluetooth [address]` | Chooses which iPhone has to be near |
| `phone-unlock local off`, `phone-unlock shortcut off` | Stops that shortcut from unlocking |
| `phone-unlock usb on`, `phone-unlock usb off` | Turns unlocking over the cable on or off. It starts off |
| `phone-unlock revoke` | Removes every passkey and key, and turns the cable off. **Run this if you lose your iPhone** |

## Troubleshooting

The notification on the iPhone usually says what went wrong. The laptop's log has more:

```sh
journalctl --user -u phone-unlock -n 30
```

| Problem | Try this |
| --- | --- |
| "Your iPhone isn't near the laptop" | Turn Bluetooth on for both and run `phone-unlock near`. If you paired again, also run `phone-unlock bluetooth` |
| "Move your iPhone closer" | Move it closer, or accept a weaker signal with `phone-unlock range` |
| The fast shortcut can't connect | Check that both are on the same network, and check the firewall. Public, hotel and office networks often block this: use your hotspot or another way in |
| "Wrong key" in the fast shortcut | The key and **Contents of URL** must follow each other with nothing in between. Or run `phone-unlock local` and build it again |
| Nothing happens over the cable | Lock the iPhone and unlock it again. If the log says it doesn't trust the laptop, run `idevicepair pair` |

## Limits

- The nearby check is rough. Walls, pockets and bodies change the signal, so it means
  "around here", not an exact distance.
- iOS shows a Continue button before every passkey, and a web page can't skip it. That is
  why the shortcuts exist.
- Whether it comes back by itself after a restart or after sleep hasn't been tested yet.

### Other lock screens

Only `isLocked` and `unlockScreen` in [`src/lib.js`](src/lib.js) know about Hyprland and
Ambxst. Change those two to fit another lock screen that can be unlocked with a command.

## Development

```sh
(cd src && npm ci)
tests/run.sh
```

The tests take about a minute and need Firefox. They use stand-ins for Bluetooth and the lock
screen, so they can't unlock your real one. After a change, `./install.sh` puts it live.

[Findings](docs/findings.md) has the measurements, and the ideas that didn't work, such as
unlocking over Bluetooth alone.

## Uninstall

```sh
systemctl --user disable --now phone-unlock
rm ~/.config/systemd/user/phone-unlock.service ~/.local/bin/phone-unlock
rm -r ~/.local/share/phone-unlock ~/.local/state/phone-unlock
sudo tailscale serve --https=443 off
sudo ufw delete allow in on wlan0 to any port 8379 proto tcp   # if you added it
```

Then delete the shortcuts and the passkey on your iPhone.

## License

[MIT](LICENSE)
