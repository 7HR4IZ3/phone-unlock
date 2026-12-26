#!/usr/bin/env bash
# Installs or updates the app for this user. Keys and settings are left alone.
set -euo pipefail
cd "$(dirname "$0")"
app=~/.local/share/phone-unlock state=~/.local/state/phone-unlock
for c in node npm python3 qrencode busctl bluetoothctl hyprctl qs tailscale; do
  command -v "$c" >/dev/null || { echo "Missing: $c"; exit 1; }
done

mkdir -p "$app" ~/.local/bin ~/.config/systemd/user
cp src/*.{js,py,html,png,json} "$app/"
chmod +x "$app/cli.js"
(cd "$app" && npm ci --omit=dev --no-audit --no-fund)
ln -sfn "$app/cli.js" ~/.local/bin/phone-unlock
cp systemd/phone-unlock.service ~/.config/systemd/user/

mkdir -p -m 700 "$state"
if [ ! -e "$state/config.json" ]; then
  name=$(tailscale status --json | node -pe 'JSON.parse(require("fs").readFileSync(0)).Self.DNSName.replace(/\.$/, "")')
  (umask 077; printf '{ "origin": "https://%s", "minRssi": -30 }\n' "$name" > "$state/config.json")
  echo "New settings for https://$name. Follow the first-time steps in README.md."
fi

systemctl --user daemon-reload
systemctl --user enable phone-unlock
systemctl --user restart phone-unlock
echo "Installed."
