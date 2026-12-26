import { spawn, spawnSync } from 'node:child_process';
import { mkdtempSync, writeFileSync, readFileSync, rmSync } from 'node:fs'; import { tmpdir } from 'node:os';
const app = process.env.PHONE_UNLOCK_APP || import.meta.dirname + '/../src', here = import.meta.dirname;
const FAKE = mkdtempSync(tmpdir() + '/pu-'), STATE = mkdtempSync(tmpdir() + '/pu-state-'); // short, because socket paths are limited
const env = { ...process.env, FAKE, PHONE_UNLOCK_STATE: STATE, PHONE_UNLOCK_PORT: '18381', PHONE_UNLOCK_LAN_PORT: '28381', PHONE_UNLOCK_USBMUXD: FAKE + '/usbmuxd', XDG_RUNTIME_DIR: FAKE, HYPRLAND_INSTANCE_SIGNATURE: 'test', PATH: here + '/bin:' + process.env.PATH };
const set = (k, v) => writeFileSync(`${FAKE}/${k}`, String(v)), locked = () => readFileSync(FAKE + '/locked', 'utf8').trim() === 'true';
const sleep = ms => new Promise(r => setTimeout(r, ms));
let bad = 0; const ok = (n, c, x = '') => { if (!c) bad++; console.log(c ? 'PASS' : 'FAIL', n, c ? '' : x); };
const cli = (...a) => { const r = spawnSync('node', [app + '/cli.js', ...a], { env }); return [r.status, r.stdout.toString() + r.stderr]; };
const config = () => JSON.parse(readFileSync(STATE + '/config.json', 'utf8'));
const opens = async (ms = 1700) => { const t = Date.now(); while (Date.now() - t < ms) { if (!locked()) return Date.now() - t; await sleep(20); } return 0; };
let plug = 1; const replug = async (gap = 200) => { set('plugged', ''); await sleep(gap); set('plugged', ++plug); };
// a fresh screen lock with the iPhone locked, seen by the helper
const ready = async () => { set('locked', false); set('phone', true); await sleep(1300); set('locked', true); await sleep(1600); };

writeFileSync(STATE + '/config.json', JSON.stringify({ origin: 'http://localhost:18381', bluetoothAddress: 'AA:BB:CC:DD:EE:FF', minRssi: -30 }));
set('locked', false); set('Paired', true); set('near', '{"near":true,"rssi":-5}'); set('phone', true); set('plugged', ''); set('identity', 'real'); set('bluetooth', 'AA:BB:CC:DD:EE:00');
const fake = spawn('/usr/bin/python3', ['-I', here + '/fake-usb.py', FAKE], { stdio: ['ignore', 'pipe', 'inherit'] }); await new Promise(r => fake.stdout.once('data', r));
const srv = spawn('node', [app + '/server.js'], { env, stdio: ['ignore', 'inherit', 'inherit'] }); await sleep(700);
const helpers = () => spawnSync('pgrep', ['-P', String(srv.pid), '-f', 'usb.py']).stdout.toString().trim();
try {
  let r = cli('usb'); ok('off by default', r[1].includes('off') && !helpers(), r);
  r = cli('usb', 'on'); ok('needs a plugged-in iPhone', r[0] === 1 && r[1].includes('Plug in') && !config().usb, r);
  set('plugged', plug); r = cli('usb', 'on'); ok('needs an iPhone that trusts the laptop', r[0] === 1 && r[1].includes('Trust') && !config().usb, r);
  set('trusted', ''); r = cli('usb', 'on'); ok('refuses another iPhone than the Bluetooth one', r[0] === 1 && r[1].includes('not the iPhone') && !config().usb, r);
  set('locked', true); await sleep(300); set('phone', false); ok('does nothing while off', !await opens());
  set('bluetooth', 'AA:BB:CC:DD:EE:FF'); r = cli('usb', 'on'); await sleep(600); ok('turning it on works without a restart', r[0] === 0 && config().usb.certificate.length === 64 && config().minRssi === -30 && helpers(), r);
  ok('an iPhone that is already unlocked does not open the laptop', !await opens());
  set('phone', true); await sleep(500); set('phone', false); let t = await opens(); ok(`locking and unlocking the iPhone opens it (${t} ms)`, t);
  await ready(); set('phone', false); t = await opens(); ok(`iPhone locked first, laptop later: opens (${t} ms)`, t);
  set('phone', true); await sleep(1300); set('phone', false); await sleep(1300); set('locked', true); ok('an unlock from before the laptop was locked does not count', !await opens(2200));
  await ready(); set('plugged', ''); await sleep(500); set('phone', false); await sleep(300); set('plugged', ++plug); ok('unlocked while unplugged, then plugged in: stays locked', !await opens(2000));
  await ready(); await replug(); await sleep(1500); set('phone', false); t = await opens(); ok('plugged in while locked, then unlocked: opens', t);
  await ready(); set('drop', ''); await sleep(700); set('phone', false); t = await opens(); ok('a dropped connection is picked up again', t);
  await ready(); for (const v of ['null', '"false"', '0', '""']) { set('phone', v); await sleep(450); } ok('odd answers never open it', locked());
  await ready(); set('near', '{"near":false}'); set('phone', false); t = await opens(); ok(`does not wait for Bluetooth (${t} ms)`, t && t < 400); set('near', '{"near":true,"rssi":-5}');
  await ready(); set('identity', 'copycat'); await replug(); await sleep(1300); set('phone', false); ok('a copycat with the same serial number is refused', !await opens());
  set('phone', true); await sleep(400); set('phone', false); ok('and stays refused', !await opens()); set('identity', 'real'); await replug();
  await ready(); r = cli('usb', 'off'); await sleep(400); set('phone', false); ok('off works without a restart', !await opens() && !helpers() && !config().usb && config().minRssi === -30, r);
  cli('usb', 'on'); await sleep(500); const on = helpers(); r = cli('revoke'); await sleep(400); ok('revoke turns it off', on && !helpers() && !config().usb, r);
  cli('usb', 'on'); await sleep(500); const pid = helpers(); process.kill(Number(pid), 'SIGKILL'); await sleep(5700); ok('a crashed helper is started again', helpers() && helpers() !== pid);
  const last = helpers(); srv.kill('SIGKILL'); await sleep(500); ok('the helper stops with the service', last && spawnSync('kill', ['-0', last]).status !== 0);
} catch (e) { bad++; console.log('FAIL crashed', e.message); }
srv.kill(); fake.kill(); rmSync(FAKE, { recursive: true }); rmSync(STATE, { recursive: true });
console.log(bad ? `${bad} FAILED` : 'ALL PASSED'); process.exit(bad ? 1 : 0);
