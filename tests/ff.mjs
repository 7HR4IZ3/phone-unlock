// Minimal Marionette client for headless Firefox in a temporary profile.
import { spawn } from 'node:child_process'; import { connect } from 'node:net'; import { mkdtempSync, writeFileSync, rmSync } from 'node:fs';
export async function launch(dir, port = 12828) {
  const profile = mkdtempSync(dir + '/ff-');
  writeFileSync(profile + '/user.js', Object.entries({ 'marionette.port': port, 'security.webauth.webauthn_enable_softtoken': true, 'security.webauth.webauthn_enable_usbtoken': false, 'browser.shell.checkDefaultBrowser': false, 'app.normandy.enabled': false, 'datareporting.policy.dataSubmissionEnabled': false, 'network.captive-portal-service.enabled': false, 'network.connectivity-service.enabled': false, 'browser.aboutwelcome.enabled': false }).map(([k, v]) => `user_pref(${JSON.stringify(k)}, ${JSON.stringify(v)});`).join('\n'));
  const p = spawn('firefox', ['--headless', '--marionette', '--no-remote', '--profile', profile, 'about:blank'], { stdio: 'ignore' });
  let s; for (let i = 0; ; i++) { try { s = await new Promise((res, rej) => { const c = connect(port, '127.0.0.1', () => res(c)); c.on('error', rej); }); break; } catch (e) { if (i > 60) { p.kill(); throw e; } await new Promise(r => setTimeout(r, 250)); } }
  let buf = Buffer.alloc(0), id = 0; const wait = new Map();
  s.on('data', d => { buf = Buffer.concat([buf, d]); for (;;) { const i = buf.indexOf(58); if (i < 0) return; const n = +buf.subarray(0, i); if (buf.length < i + 1 + n) return; const m = JSON.parse(buf.subarray(i + 1, i + 1 + n)); buf = buf.subarray(i + 1 + n); if (Array.isArray(m)) { const w = wait.get(m[1]); wait.delete(m[1]); m[2] ? w[1](new Error(m[2].error + ': ' + m[2].message)) : w[0](m[3]); } } });
  const cmd = (name, a = {}) => new Promise((res, rej) => { const t = setTimeout(() => rej(new Error('timeout ' + name)), 20000); wait.set(++id, [v => { clearTimeout(t); res(v); }, e => { clearTimeout(t); rej(e); }]); const j = JSON.stringify([0, id, name, a]); s.write(Buffer.byteLength(j) + ':' + j); });
  await cmd('WebDriver:NewSession', { capabilities: { alwaysMatch: {} } });
  const js = async (script, args = []) => (await cmd('WebDriver:ExecuteScript', { script, args, sandbox: null })).value;
  return { cmd, js, goto: url => cmd('WebDriver:Navigate', { url }), async close() { try { await cmd('Marionette:Quit', { flags: ['eForceQuit'] }); } catch {} p.kill(); await new Promise(r => setTimeout(r, 500)); rmSync(profile, { recursive: true, force: true }); } };
}
