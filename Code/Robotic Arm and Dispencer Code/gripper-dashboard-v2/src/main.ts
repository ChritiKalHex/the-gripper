import { connect, hostedLogin, mockRobot, type Login, type Robot, type Target } from './robot';

const MAX_POUR_S = 10;
const $ = <T extends HTMLElement = HTMLElement>(id: string) => document.getElementById(id) as T;
const log = (msg: string) => { $('log').textContent = `${new Date().toLocaleTimeString()}  ${msg}\n` + $('log').textContent; };

let robot: Robot;
let linkUp = false;
const fresh: Record<string, boolean> = { 'arm-esp': false, 'dispenser-esp': false };
let pour: { drink: string; timer: number; stuck: boolean } | null = null;

// The one jog being held right now (one axis at a time).
let held: { axis: string; timer: number } | null = null;

function startJog(axis: string, dir: number) {
  releaseJog();
  const mine = { axis, timer: 0 };
  held = mine;
  const value = (dir * Number($<HTMLInputElement>('power').value)) / 100;
  const tick = async () => {
    const ok = await run('arm-esp', { command: 'jog', axis, value });
    // Released while this was in flight: send the zero again so it is the last word.
    if (held !== mine) { if (held?.axis !== axis) run('arm-esp', { command: 'jog', axis, value: 0 }); return; }
    if (!ok) return releaseJog();
    mine.timer = window.setTimeout(tick, 250); // refresh well inside the module's 1 s expiry
  };
  tick();
}

function releaseJog() {
  if (!held) return;
  const { axis, timer } = held;
  held = null;
  clearTimeout(timer);
  run('arm-esp', { command: 'jog', axis, value: 0 });
}

function buildJogs() {
  for (const [axis, label] of [['SH', 'Shoulder'], ['EL', 'Elbow'], ['BASE', 'Base'], ['PITCH', 'Wrist pitch'], ['ROLL', 'Wrist roll']]) {
    const row = document.createElement('div');
    row.className = 'row';
    row.innerHTML = `<span style="width:7em">${label}</span><button class="jog" disabled>−</button><button class="jog" disabled>+</button>`;
    row.querySelectorAll('button').forEach((b, i) => {
      b.onpointerdown = e => { if (e.button === 0 && !b.disabled) { b.setPointerCapture(e.pointerId); startJog(axis, i ? 1 : -1); } };
      // Every way a press can end.
      b.onpointerup = b.onpointercancel = b.onlostpointercapture = releaseJog;
      b.oncontextmenu = e => e.preventDefault(); // long-press on a phone
    });
    $('jogs').append(row);
  }
}

/** Send a command and report failures instead of swallowing them. */
async function run(target: Target, command: Record<string, any>) {
  try { await robot.send(target, command); return true; }
  catch (e) { log(`FAILED ${target} ${command.command}: ${(e as Error).message}`); return false; }
}

// Controls are only live when their ESP's data is fresh. STOP is never disabled.
function refreshButtons() {
  const arm = linkUp && fresh['arm-esp'], disp = linkUp && fresh['dispenser-esp'];
  if (!arm) releaseJog();
  document.querySelectorAll<HTMLButtonElement>('.jog').forEach(b => (b.disabled = !arm));
  for (const id of ['enable', 'disable', 'speed', 'resume', 'claw']) $<HTMLInputElement>(id).disabled = !arm;
  document.querySelectorAll<HTMLButtonElement>('.drink').forEach(b => (b.disabled = !disp || !!pour));
  $('link').textContent = linkUp ? 'connected' : 'DISCONNECTED';
  $('link').className = linkUp ? 'good' : 'bad';
}

async function poll(target: 'arm-esp' | 'dispenser-esp') {
  let text: string;
  try {
    const { status: s } = await robot.send(target, { command: 'status' });
    fresh[target] = s.connected && s.stat != null && s.stat_age_s <= 1;
    text = `serial: ${s.connected ? 'up' : 'DOWN'} (${s.port})\nstat age: ${s.stat_age_s?.toFixed(2) ?? '?'} s${fresh[target] ? '' : '  STALE'}\nlast error: ${s.last_error || 'none'}`;
    if (target === 'arm-esp' && s.stat) {
      const flag = (i: number) => (s.stat.ok?.[i] ? 'ok' : 'BAD POT');
      const deg = (i: number) => s.stat.ang?.[i]?.toFixed(1) ?? '?';
      text += `\ndrivers: ${s.stat.en ? 'ENABLED' : 'disabled'}   speed: ${s.stat.spd}\nshoulder: ${deg(0)}° [${flag(0)}]\nelbow:    ${deg(1)}° [${flag(1)}]\nforearm:  ${deg(2)}°`;
    }
    if (target === 'dispenser-esp' && s.stat) text += `\nvalves: ${s.stat.valves?.join(' ')}`;
  } catch (e) {
    fresh[target] = false;
    text = `no reply: ${(e as Error).message}`;
  }
  $(target).textContent = text;
  // A pour on a dispenser we can't see is not a pour we want.
  if (target === 'dispenser-esp' && !fresh[target] && pour && !pour.stuck) endPour('telemetry lost');
  refreshButtons();
  // Schedule the next poll only after this one finishes, so slow links don't pile up requests.
  setTimeout(() => poll(target), 300);
}

async function stopAll() {
  log('STOP');
  releaseJog();
  // In parallel: one slow or broken device must not delay the others.
  // teleop pause also makes it ignore the gamepads, so a held trigger can't restart motion.
  await Promise.all([run('teleop', { command: 'pause', value: true }), run('arm-esp', { command: 'stop' }), endPour('STOP')]);
}

async function startPour(drink: string) {
  if (pour) return;
  const secs = Math.min(Math.max(Number($<HTMLInputElement>('secs').value) || 0, 0), MAX_POUR_S);
  if (!secs) return;
  // Arm the close timer BEFORE opening: if the open reply is lost, the valve may still have opened.
  const mine = { drink, stuck: false, timer: window.setTimeout(() => endPour('done'), secs * 1000) };
  pour = mine;
  $('pouring').textContent = `pouring ${drink} (${secs} s)`;
  refreshButtons();
  const ok = await run('dispenser-esp', { command: 'valve', drink, open: true });
  // If STOP landed while the open was in flight, or the open failed, close again.
  if (!ok || pour !== mine) await endPour('open failed or cancelled');
}

/** Always sends close_all, even with no pour active. Retries until the dispenser confirms. */
async function endPour(reason: string) {
  if (pour) clearTimeout(pour.timer);
  const closed = await run('dispenser-esp', { command: 'close_all' });
  if (closed) { if (pour) log(`valves closed (${reason})`); pour = null; $('pouring').textContent = ''; }
  else {
    pour ??= { drink: '?', timer: 0, stuck: true };
    pour.stuck = true;
    clearTimeout(pour.timer);
    pour.timer = window.setTimeout(() => endPour('retry'), 500);
    $('pouring').textContent = 'VALVE MAY BE OPEN. Cut dispenser power!';
  }
  refreshButtons();
}

function wire() {
  buildJogs();
  const power = $<HTMLInputElement>('power'), claw = $<HTMLInputElement>('claw');
  power.oninput = () => ($('powerval').textContent = power.value + '%');
  claw.oninput = () => ($('clawval').textContent = claw.value + '°');
  claw.onchange = () => run('arm-esp', { command: 'claw', deg: Number(claw.value) });
  window.addEventListener('blur', releaseJog);
  $('stop').onclick = stopAll;
  document.addEventListener('keydown', e => { if (e.code === 'Escape') stopAll(); });
  $('resume').onclick = () => run('teleop', { command: 'pause', value: false });
  $('enable').onclick = () => run('arm-esp', { command: 'enable', value: true });
  $('disable').onclick = () => run('arm-esp', { command: 'enable', value: false });
  const speed = $<HTMLInputElement>('speed');
  speed.oninput = () => ($('speedval').textContent = speed.value + '%');
  speed.onchange = () => run('arm-esp', { command: 'speed', value: Number(speed.value) / 100 }); // on release only
  document.querySelectorAll<HTMLButtonElement>('.drink').forEach(b => (b.onclick = () => startPour(b.dataset.drink!)));
  // Best effort only: a browser may kill the page before these messages leave.
  const bail = () => { releaseJog(); if (pour) endPour('page hidden'); };
  document.addEventListener('visibilitychange', () => { if (document.hidden) bail(); });
  window.addEventListener('pagehide', bail);
}

async function start(login: Login | null) {
  try {
    robot = login ? await connect(login) : mockRobot();
  } catch (e) { log(`connect failed: ${(e as Error).message}`); return; }
  $('login').hidden = true;
  wire();
  robot.onLink(up => {
    linkUp = up;
    // On (re)connect, shut any valve left open by an earlier drop or a closed tab.
    if (up) endPour('connected');
    refreshButtons();
  });
  poll('arm-esp');
  poll('dispenser-esp');
}

if (new URLSearchParams(location.search).has('mock')) start(null);
else {
  const hosted = hostedLogin();
  if (hosted) start(hosted);
  else {
    // Local dev: you type the key into your own browser. It is kept in memory only.
    $('login').hidden = false;
    $<HTMLFormElement>('login').onsubmit = e => {
      e.preventDefault();
      const v = (id: string) => $<HTMLInputElement>(id).value.trim();
      start({ host: v('host'), keyId: v('keyid'), key: v('key') });
    };
  }
}
