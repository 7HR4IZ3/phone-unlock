#!/usr/bin/env node
import { spawnSync } from 'node:child_process';
import { config, load, newSetupToken, pairedPhones, phoneNearby, remove, save } from './lib.js';

const [command, arg] = process.argv.slice(2);
function showLink(path, purpose) {
  const url = `${config().origin}${path}#setup=${newSetupToken(purpose)}`;
  spawnSync('qrencode', ['-t', 'UTF8', '-m', '2', url], { stdio: 'inherit' });
  console.log(url);
}
const commands = {
  // One-time setup links, also as a QR code. They work once, for 15 minutes.
  enroll() { showLink('/', 'passkey'); },
  // The page behind this one gives the iPhone a new shortcut key; an older key stops working.
  shortcut() {
    if (arg === 'off') { remove('shortcut.json'); return console.log('The shortcut can no longer unlock the laptop.'); }
    showLink('/shortcut', 'shortcut');
  },
  // The same for the faster shortcut that works over the shared Wi-Fi or hotspot.
  local() {
    if (arg === 'off') { remove('local.json'); return console.log('The local shortcut can no longer unlock the laptop.'); }
    showLink('/local', 'local');
  },
  // Choose which paired phone has to be nearby.
  async bluetooth() {
    const phones = await pairedPhones();
    const phone = arg ? phones.find((p) => p.address === arg.toUpperCase()) : phones.length === 1 && phones[0];
    if (phone) {
      save('config.json', { ...config(), bluetoothAddress: phone.address });
      return console.log(`Using ${phone.name} (${phone.address})`);
    }
    console.log(phones.length ? 'Pick one: phone-unlock bluetooth <address>' : 'No paired phone found. Pair your iPhone with this laptop first.');
    for (const p of phones) console.log(`  ${p.address}  ${p.name}`);
    process.exitCode = 1;
  },
  // Run the nearby check once and show the signal strength.
  async near() { console.log(await phoneNearby()); },
  // Set the weakest signal that counts as nearby, from -100 to 0. "off" accepts anything in range.
  range() {
    if (arg === 'off') {
      const { minRssi, ...rest } = config();
      save('config.json', rest);
      return console.log('Anywhere in Bluetooth range counts as nearby');
    }
    const minRssi = arg ? Number(arg) : NaN;
    if (!Number.isInteger(minRssi) || minRssi > 0 || minRssi < -100) throw new Error('Give a whole number from -100 (far) to 0 (close), or off');
    save('config.json', { ...config(), minRssi });
    console.log(`Nearby now means a signal of ${minRssi} or stronger`);
  },
  status() {
    const { bluetoothAddress, minRssi, origin } = config();
    console.log({ origin, passkeys: load('passkeys.json', []).map((p) => p.created), bluetoothAddress, minRssi, shortcutKey: load('shortcut.json', {}).created, localKey: load('local.json', {}).created });
  },
  // Forget every passkey and both shortcuts' keys, for example after losing the phone.
  revoke() { remove('passkeys.json'); remove('enroll.json'); remove('shortcut.json'); remove('local.json'); console.log('All passkeys and shortcut keys removed. Only the password unlocks the laptop now.'); },
};
if (!Object.hasOwn(commands, command ?? '')) {
  console.log('Usage: phone-unlock enroll | shortcut [off] | local [off] | bluetooth [address] | near | range <signal|off> | status | revoke');
  process.exit(command ? 1 : 0);
}
await commands[command]();
