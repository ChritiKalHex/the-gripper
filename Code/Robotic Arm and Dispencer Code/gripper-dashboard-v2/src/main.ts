import { connect, hostedLogin, mockRobot, Refused, type Login, type Robot, type Target } from './robot';

const MAX_POUR_S = 10;
const PRESET_KEY = 'gripper-presets';
const AXES = ['SH', 'EL', 'BASE', 'PITCH', 'ROLL']; // same order as stat.pos, stat.aspd and stat.acc
const $ = <T extends HTMLElement = HTMLElement>(id: string) => document.getElementById(id) as T;
const log = (msg: string) => { $('log').textContent = `${new Date().toLocaleTimeString()}  ${msg}\n` + $('log').textContent; };
const sleep = (ms: number) => new Promise(r => setTimeout(r, ms));

let robot: Robot;
let linkUp = false;
const fresh: Record<string, boolean> = { 'arm-esp': false, 'dispenser-esp': false };
let pour: { drink: string; timer: number; stuck: boolean } | null = null;
let stops = 0;            // bumped by STOP, so a preset in progress knows to give up
let clawDragging = false; // don't yank the slider out from under a finger
let tuneSupported = false; // does the arm firmware report per-motor speed / accel? (old firmware does not)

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
    $('jogs').append(row, buildTune(axis));
  }
}

// ---- per-motor tuning ----------------------------------------------------------
// Speed: this motor's own trim, on top of the master Speed slider (real speed = master x trim).
// Accel: how hard this motor ramps up and brakes, as a fraction of its config.h value. The firmware refuses
// an accel change while that motor is moving (braking distance, and so the soft-limit stop, depend on it).
// The firmware is the source of truth: sliders follow its telemetry unless you are dragging one.
type Tune = { input: HTMLInputElement; val: HTMLElement };
const tune: Record<'speed' | 'accel', Record<string, Tune>> = { speed: {}, accel: {} };

function buildTune(axis: string) {
  const box = document.createElement('div');
  box.className = 'row tune';
  for (const [kind, label, min] of [['speed', 'Speed', 0], ['accel', 'Accel', 5]] as const) {
    const input = document.createElement('input');
    input.type = 'range';
    input.className = 'tune-in';
    input.min = String(min);
    input.max = '100';
    input.value = '100';
    input.disabled = true;
    const val = document.createElement('span');
    val.textContent = '100%';
    let release = 0, pending = false;
    // Hands the slider back to telemetry shortly after the finger lifts (and after any command has finished).
    const settle = () => { clearTimeout(release); release = window.setTimeout(() => { if (!pending) delete input.dataset.busy; }, 600); };
    input.oninput = () => { clearTimeout(release); input.dataset.busy = '1'; val.textContent = input.value + '%'; };
    input.onpointerup = input.onblur = settle; // a drag that ends where it began fires no change event
    input.onchange = async () => { // on release only, like the master Speed slider
      pending = true;
      await run('arm-esp', { command: kind, axis, value: Number(input.value) / 100 });
      pending = false;
      settle(); // accepted or refused, the next telemetry line decides what the slider shows
    };
    const wrap = document.createElement('label');
    wrap.append(`${label} `, input);
    box.append(wrap, val);
    tune[kind][axis] = { input, val };
  }
  return box;
}

function syncTune(kind: 'speed' | 'accel', values: number[]) {
  AXES.forEach((axis, i) => {
    const t = tune[kind][axis];
    if (!t || t.input.dataset.busy || typeof values[i] !== 'number') return;
    const pct = Math.round(values[i] * 100);
    t.input.value = String(pct);
    t.val.textContent = pct + '%';
  });
}

async function resetTune() {
  let refused = 0;
  for (const axis of AXES) {
    if (!(await run('arm-esp', { command: 'speed', axis, value: 1 }))) refused++;
    if (!(await run('arm-esp', { command: 'accel', axis, value: 1 }))) refused++;
  }
  log(refused ? `reset to 100%: ${refused} refused (a motor still moving?)` : 'every motor reset to 100% speed and accel');
}

/** Send a command and report failures instead of swallowing them. */
async function run(target: Target, command: Record<string, any>) {
  try { await robot.send(target, command); return true; }
  catch (e) { log(`FAILED ${target} ${command.command}${command.axis ? ' ' + command.axis : ''}: ${(e as Error).message}`); return false; }
}

/** Two clicks within 3 s. Not window.confirm(): that freezes the page, including the timer that closes a valve. */
function armed(button: HTMLButtonElement, action: () => unknown) {
  const label = button.textContent!;
  let timer = 0;
  const reset = () => { clearTimeout(timer); timer = 0; button.textContent = label; button.classList.remove('armed'); };
  button.onclick = () => {
    if (timer) { reset(); action(); return; }
    button.textContent = `Click again: ${label.toLowerCase()}`;
    button.classList.add('armed');
    timer = window.setTimeout(reset, 3000);
  };
}

// ---- presets -----------------------------------------------------------------
type Preset = { name: string; pos: number[]; claw: number };

function loadPresets(): Preset[] {
  try { return JSON.parse(localStorage.getItem(PRESET_KEY) ?? '[]'); } catch { return []; }
}
function storePresets(list: Preset[]) {
  try { localStorage.setItem(PRESET_KEY, JSON.stringify(list)); }
  catch { log('could not store presets in this browser'); }
  renderPresets(list);
}

async function armStat() {
  const { status: s } = await robot.send('arm-esp', { command: 'status' });
  if (!s.connected || !s.stat || !(s.stat_age_s <= 1)) throw new Error('no fresh telemetry from the arm');
  return s.stat;
}

async function savePreset() {
  const name = $<HTMLInputElement>('presetname').value.trim();
  if (!name) return log('type a preset name first');
  // Store home-relative numbers, so moving the wrist zero later doesn't change what a preset means.
  if (!(await run('arm-esp', { command: 'zero_reset' }))) return;
  await sleep(200); // let telemetry catch up with the new zero
  try {
    const stat = await armStat();
    storePresets([...loadPresets().filter(p => p.name !== name), { name, pos: stat.pos, claw: stat.claw }]);
    log(`saved preset "${name}"`);
  } catch (e) { log(`preset not saved: ${(e as Error).message}`); }
}

async function goPreset(p: Preset) {
  releaseJog();
  const mine = stops;
  try {
    if (!(await armStat()).en) return log('enable the motors before going to a preset');
  } catch (e) { return log(`preset not sent: ${(e as Error).message}`); }
  const commands: Record<string, any>[] = [{ command: 'zero_reset' }, ...AXES.map((axis, i) => ({ command: 'move', axis, value: p.pos[i] }))];
  if ($<HTMLInputElement>('presetclaw').checked) commands.push({ command: 'claw', deg: p.claw });
  for (const c of commands) {
    if (stops !== mine) return;
    const ok = await run('arm-esp', c);
    // STOP pressed while this one was in flight: stop again so it is the last word.
    if (stops !== mine) { run('arm-esp', { command: 'stop' }); return; }
    if (!ok) { run('arm-esp', { command: 'stop' }); return log(`preset "${p.name}" aborted`); }
  }
  log(`going to "${p.name}"`);
}

function renderPresets(list = loadPresets()) {
  $('presets').replaceChildren(...list.map(p => {
    const row = document.createElement('div');
    row.className = 'row';
    const label = document.createElement('span');
    label.style.width = '7em';
    label.textContent = p.name; // textContent: a name is never treated as HTML
    const go = document.createElement('button');
    go.className = 'armctl';
    go.textContent = 'Go';
    go.disabled = !(linkUp && fresh['arm-esp']);
    go.onclick = () => goPreset(p);
    const del = document.createElement('button');
    del.textContent = 'Delete';
    armed(del, () => storePresets(loadPresets().filter(q => q.name !== p.name)));
    row.append(label, go, del);
    return row;
  }));
}

// ---- pot calibration ---------------------------------------------------------
async function pot(command: Record<string, any>) {
  $('potout').textContent = `${command.command}…`;
  try {
    // capture averages ~1 s of readings on the Pi, so give it longer than a normal command
    const { ok, ...rest } = await robot.send('arm-esp', command, 5000);
    $('potout').textContent = rest.config_h ?? (Object.keys(rest).length ? JSON.stringify(rest, null, 2) : `${command.command}: ok`);
  } catch (e) {
    $('potout').textContent = e instanceof Refused ? JSON.stringify(e.reply, null, 2) : `no reply: ${(e as Error).message}`;
    log(`FAILED arm-esp ${command.command}`);
  }
}
const joint = () => $<HTMLSelectElement>('joint').value;

function capture() {
  const deg = $<HTMLInputElement>('potdeg').value, mm = $<HTMLInputElement>('potmm').value;
  if (deg === '') return log('enter the measured angle first');
  pot({ command: 'pot_capture', joint: joint(), deg: Number(deg), ...(mm !== '' && { mm: Number(mm) }) });
}
const sync = (dry: boolean) => pot({ command: 'pot_sync', joint: joint(), dry_run: dry, force: $<HTMLInputElement>('potforce').checked });

// ---- AprilTag camera ---------------------------------------------------------
let visionReady = false; // camera up, everything measured, a tag in view
let planning = false;
let plan: { id: number; timer: number } | null = null;
let planTicket = 0;      // bumped whenever a plan is dropped, so a late reply can't bring one back

function dropPlan(why = '') {
  planTicket++;
  if (plan) clearTimeout(plan.timer);
  plan = null;
  $('go').hidden = true;
  $('plantext').textContent = why;
}

function refreshVision() {
  const arm = linkUp && fresh['arm-esp'];
  if (!arm && plan) dropPlan('Plan dropped: lost contact with the arm.');
  $<HTMLButtonElement>('plan').disabled = !arm || !visionReady || planning;
}

async function pollVision() {
  let wait = 300;
  try {
    const { status: s } = await robot.send('vision', { command: 'status' });
    const missing = Object.entries(s.missing as Record<string, string>);
    const mm = ([right, down, forward]: number[]) => `right ${right.toFixed(0)}, down ${down.toFixed(0)}, forward ${forward.toFixed(0)} mm`;
    let text = s.camera_ok ? 'camera: up' : `camera: DOWN (${s.camera_error})`;
    for (const t of s.tags) text += `\ntag ${t.id} from ${t.claw ? 'claw' : 'camera'}: ${mm(t.claw ?? t.camera)}`;
    if (s.camera_ok && !s.tags.length) text += '\nno tag in view';
    if (missing.length) text += `\n\nmoving is locked until these are in the Viam config:\n${missing.map(([k, v]) => `  ${k}: ${v}`).join('\n')}`;
    $('vision').textContent = text;
    // Rebuild the list only when it changes, so it doesn't close while someone is choosing.
    const select = $<HTMLSelectElement>('tag');
    const ids: string[] = s.tags.map((t: any) => String(t.id));
    if (ids.join() !== [...select.options].map(o => o.value).join()) {
      const chosen = select.value;
      select.replaceChildren(...ids.map(i => new Option(i, i)));
      if (ids.includes(chosen)) select.value = chosen;
    }
    visionReady = s.camera_ok && !missing.length && ids.length > 0;
  } catch (e) {
    visionReady = false;
    wait = 3000; // probably not in the machine config: don't hammer it
    $('vision').textContent = `no vision: ${(e as Error).message}`;
  }
  refreshVision();
  setTimeout(pollVision, wait);
}

async function pollFrame() {
  const img = $<HTMLImageElement>('frame');
  if (!$<HTMLInputElement>('video').checked || document.hidden) img.hidden = true;
  else {
    try {
      const { jpeg } = await robot.send('vision', { command: 'frame' });
      img.src = `data:image/jpeg;base64,${jpeg}`;
      img.hidden = false;
    } catch { img.hidden = true; } // pollVision shows the reason
  }
  setTimeout(pollFrame, 250);
}

async function makePlan() {
  releaseJog();
  dropPlan('Planning, keep the arm still…');
  const ticket = planTicket;
  planning = true;
  refreshVision();
  try {
    // It watches the tag for about a second, so give it longer than a normal command.
    const r = await robot.send('vision', { command: 'plan', tag: Number($<HTMLSelectElement>('tag').value) }, 5000);
    if (ticket !== planTicket) return; // STOP landed while planning
    const names: Record<string, string> = { SH: 'shoulder', EL: 'elbow', BASE: 'base', PITCH: 'wrist pitch' };
    const steps = Object.keys(names).map(a => `${names[a]}: ${r.now[a].toFixed(1)} → ${r.move[a].toFixed(1)} ${a === 'SH' || a === 'EL' ? 'mm' : '°'}`);
    $('plantext').textContent = `Move to tag ${r.tag}:\n${steps.join('\n')}\nAll joints move at once and don't avoid obstacles. Check the path is clear.`;
    plan = { id: r.plan_id, timer: window.setTimeout(() => dropPlan('Plan expired, make a new one.'), r.ttl_s * 1000) };
    $('go').hidden = false;
  } catch (e) {
    if (ticket === planTicket) dropPlan(`Can't plan: ${(e as Error).message}`);
  } finally {
    planning = false;
    refreshVision();
  }
}

async function goPlan() {
  if (!plan) return;
  const { id } = plan;
  releaseJog();
  dropPlan('Starting move…');
  const ticket = planTicket;
  let result = 'Moving. Press STOP to halt.';
  try {
    await robot.send('vision', { command: 'go', plan_id: id });
    log('moving to tag');
  } catch (e) {
    result = `Move failed: ${(e as Error).message}`;
    log(result);
  }
  if (ticket === planTicket) $('plantext').textContent = result;
}

// Controls are only live when their ESP's data is fresh. STOP is never disabled.
function refreshButtons() {
  const arm = linkUp && fresh['arm-esp'], disp = linkUp && fresh['dispenser-esp'];
  if (!arm) releaseJog();
  document.querySelectorAll<HTMLButtonElement>('.jog, .armctl').forEach(b => (b.disabled = !arm));
  // Per-motor sliders also need firmware that knows them; this runs after .armctl so the reset button follows the same rule.
  document.querySelectorAll<HTMLInputElement | HTMLButtonElement>('.tune-in').forEach(el => (el.disabled = !(arm && tuneSupported)));
  $('tunenote').textContent = arm && !tuneSupported
    ? 'This arm firmware does not report per-motor speed or accel yet. Reflash the arm ESP to use these sliders.'
    : 'Real speed = master Speed x the motor\'s Speed (x Jog power, for the − and + buttons only). Presets and the Xbox controller follow the same Speed and Accel. Accel cannot change while that motor is moving. Wrist pitch and roll are mixed into the two wrist motors, so tune them as a pair.';
  for (const id of ['enable', 'disable', 'speed', 'resume', 'claw']) $<HTMLInputElement>(id).disabled = !arm;
  document.querySelectorAll<HTMLButtonElement>('.drink').forEach(b => (b.disabled = !disp || !!pour));
  $('link').textContent = linkUp ? 'connected' : 'DISCONNECTED';
  $('link').className = linkUp ? 'good' : 'bad';
  refreshVision();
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
      // Per-motor speed / accel (SH EL BASE PITCH ROLL), as the firmware accepted them.
      tuneSupported = Array.isArray(s.stat.aspd) && Array.isArray(s.stat.acc);
      if (tuneSupported) {
        const pct = (a: number[]) => a.map(v => Math.round(v * 100)).join(' ');
        text += `\nmotor speed %: ${pct(s.stat.aspd)}   accel %: ${pct(s.stat.acc)}   (SH EL BASE PITCH ROLL)`;
        syncTune('speed', s.stat.aspd);
        syncTune('accel', s.stat.acc);
      }
      // Follow claw moves made from the Xbox D-pad.
      if (!clawDragging && s.stat.claw != null) {
        $<HTMLInputElement>('claw').value = String(s.stat.claw);
        $('clawval').textContent = s.stat.claw + '°';
      }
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
  stops++;
  log('STOP');
  releaseJog();
  dropPlan();
  robot.send('vision', { command: 'clear' }).catch(() => {}); // vision may not be configured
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
  renderPresets();
  const power = $<HTMLInputElement>('power'), claw = $<HTMLInputElement>('claw');
  power.oninput = () => ($('powerval').textContent = power.value + '%');
  claw.oninput = () => { clawDragging = true; $('clawval').textContent = claw.value + '°'; };
  claw.onpointerup = claw.onblur = () => window.setTimeout(() => (clawDragging = false), 500);
  claw.onchange = async () => { await run('arm-esp', { command: 'claw', deg: Number(claw.value) }); clawDragging = false; };
  window.addEventListener('blur', releaseJog);
  $('stop').onclick = stopAll;
  document.addEventListener('keydown', e => { if (e.code === 'Escape') stopAll(); });
  $('resume').onclick = () => run('teleop', { command: 'pause', value: false });
  $('enable').onclick = () => run('arm-esp', { command: 'enable', value: true });
  $('disable').onclick = () => run('arm-esp', { command: 'enable', value: false });
  const speed = $<HTMLInputElement>('speed');
  speed.oninput = () => ($('speedval').textContent = speed.value + '%');
  speed.onchange = () => run('arm-esp', { command: 'speed', value: Number(speed.value) / 100 }); // on release only
  armed($<HTMLButtonElement>('tunereset'), resetTune);
  document.querySelectorAll<HTMLButtonElement>('.drink').forEach(b => (b.onclick = () => startPour(b.dataset.drink!)));

  armed($<HTMLButtonElement>('home'), () => run('arm-esp', { command: 'home' }));
  $('zero').onclick = () => run('arm-esp', { command: 'zero' });
  $('zeroreset').onclick = () => run('arm-esp', { command: 'zero_reset' });
  $('presetsave').onclick = savePreset;
  $('plan').onclick = makePlan;
  $('go').onclick = goPlan;
  $('potcapture').onclick = capture;
  $('potstatus').onclick = () => pot({ command: 'pot_status' });
  $('potpreview').onclick = () => sync(true);
  armed($<HTMLButtonElement>('potsync'), () => sync(false));
  $('potsnippet').onclick = () => pot({ command: 'pot_snippet' });
  armed($<HTMLButtonElement>('potclear'), () => pot({ command: 'pot_clear', joint: joint() }));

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
  pollVision();
  pollFrame();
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