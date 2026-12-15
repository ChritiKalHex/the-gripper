import {
  connect,
  hostedLogin,
  mockRobot,
  type Login,
  type Robot,
  type Target,
} from "./robot";

const MAX_POUR_S = 10;
const $ = <T extends HTMLElement = HTMLElement>(id: string) =>
  document.getElementById(id) as T;
const log = (msg: string) => {
  $("log").textContent =
    `${new Date().toLocaleTimeString()}  ${msg}\n` + $("log").textContent;
};

let robot: Robot;
let linkUp = false;
const fresh: Record<string, boolean> = {
  "arm-esp": false,
  "dispenser-esp": false,
};
let pour: {
  drink: string;
  timer: number;
  stuck: boolean 
} | null = null;

// At most one axis jogs at a time.
let held: { 
  axis: string;
  timer: number 
} | null = null;

function startJog(axis: string, dir: number) {
  releaseJog();
  const mine = { axis, timer: 0 };
  held = mine;
  const value = (dir * Number($<HTMLInputElement>("power").value)) / 100;
  const tick = async () => {
    const ok = await run("arm-esp", { command: "jog", axis, value });
    // Released mid-flight: resend zero so the stale jog isn't the last command.
    if (held !== mine) {
      if (held?.axis !== axis)
        run("arm-esp", { command: "jog", axis, value: 0 });
      return;
    }
    if (!ok) return releaseJog();
    mine.timer = window.setTimeout(tick, 250); // must stay well under the module's 1 s jog expiry
  };
  tick();
}

function releaseJog() {
  if (!held) return;
  const { axis, timer } = held;
  held = null;
  clearTimeout(timer);
  run("arm-esp", { command: "jog", axis, value: 0 });
}

function buildJogs() {
  for (const [axis, label] of [
    ["SH", "Shoulder"],
    ["EL", "Elbow"],
    ["BASE", "Base"],
    ["PITCH", "Wrist pitch"],
    ["ROLL", "Wrist roll"],
  ]) {
    const row = document.createElement("div");
    row.className = "row";
    row.innerHTML = `<span style="width:7em">${label}</span><button class="jog" disabled>−</button><button class="jog" disabled>+</button>`;
    row.querySelectorAll("button").forEach((b, i) => {
      b.onpointerdown = (e) => {
        if (e.button === 0 && !b.disabled) {
          b.setPointerCapture(e.pointerId);
          startJog(axis, i ? 1 : -1);
        }
      };
      b.onpointerup = b.onpointercancel = b.onlostpointercapture = releaseJog;
      b.oncontextmenu = (e) => e.preventDefault();
    });
    $("jogs").append(row);
  }
}

// Returns false and logs if the command fails.
async function run(target: Target, command: Record<string, any>) {
  try {
    await robot.send(target, command);
    return true;
  } catch (e) {
    log(`FAILED ${target} ${command.command}: ${(e as Error).message}`);
    return false;
  }
}

// Enables each control only while its ESP's telemetry is fresh. STOP stays enabled.
function refreshButtons() {
  const arm = linkUp && fresh["arm-esp"],
    disp = linkUp && fresh["dispenser-esp"];
  if (!arm) releaseJog();
  document
    .querySelectorAll<HTMLButtonElement>(".jog")
    .forEach((b) => (b.disabled = !arm));
  for (const id of ["enable", "disable", "speed", "resume", "claw"])
    $<HTMLInputElement>(id).disabled = !arm;
  document
    .querySelectorAll<HTMLButtonElement>(".drink")
    .forEach((b) => (b.disabled = !disp || !!pour));
  $("link").textContent = linkUp ? "connected" : "DISCONNECTED";
  $("link").className = linkUp ? "good" : "bad";
}

async function poll(target: "arm-esp" | "dispenser-esp") {
  let text: string;
  try {
    const { status: s } = await robot.send(target, { command: "status" });
    fresh[target] = s.connected && s.stat != null && s.stat_age_s <= 1;
    text = `serial: ${s.connected ? "up" : "DOWN"} (${s.port})\nstat age: ${s.stat_age_s?.toFixed(2) ?? "?"} s${fresh[target] ? "" : "  STALE"}\nlast error: ${s.last_error || "none"}`;
    if (target === "arm-esp" && s.stat) {
      const flag = (i: number) => (s.stat.ok?.[i] ? "ok" : "BAD POT");
      const deg = (i: number) => s.stat.ang?.[i]?.toFixed(1) ?? "?";
      text += `\ndrivers: ${s.stat.en ? "ENABLED" : "disabled"}   speed: ${s.stat.spd}\nshoulder: ${deg(0)}° [${flag(0)}]\nelbow:    ${deg(1)}° [${flag(1)}]\nforearm:  ${deg(2)}°`;
    }
    if (target === "dispenser-esp" && s.stat)
      text += `\nvalves: ${s.stat.valves?.join(" ")}`;
  } catch (e) {
    fresh[target] = false;
    text = `no reply: ${(e as Error).message}`;
  }
  $(target).textContent = text;
  // Never keep pouring without dispenser telemetry.
  if (target === "dispenser-esp" && !fresh[target] && pour && !pour.stuck)
    endPour("telemetry lost");
  refreshButtons();
  // Not setInterval: slow links would pile up requests.
  setTimeout(() => poll(target), 300);
}

async function stopAll() {
  log("STOP");
  releaseJog();
  // Parallel so a slow device can't delay the others.
  // Pausing teleop stops a held gamepad trigger from restarting motion.
  await Promise.all([
    run("teleop", { command: "pause", value: true }),
    run("arm-esp", { command: "stop" }),
    endPour("STOP"),
  ]);
}

async function startPour(drink: string) {
  if (pour) return;
  const secs = Math.min(
    Math.max(Number($<HTMLInputElement>("secs").value) || 0, 0),
    MAX_POUR_S,
  );
  if (!secs) return;
  // Set the close timer before opening: the valve may open even if the reply is lost.
  const mine = {
    drink,
    stuck: false,
    timer: window.setTimeout(() => endPour("done"), secs * 1000),
  };
  pour = mine;
  $("pouring").textContent = `pouring ${drink} (${secs} s)`;
  refreshButtons();
  const ok = await run("dispenser-esp", {
    command: "valve",
    drink,
    open: true,
  });
  // STOP may have landed while the open was in flight.
  if (!ok || pour !== mine) await endPour("open failed or cancelled");
}

// Sends close_all even with no pour active; retries until the dispenser confirms.
async function endPour(reason: string) {
  if (pour) clearTimeout(pour.timer);
  const closed = await run("dispenser-esp", { command: "close_all" });
  if (closed) {
    if (pour) log(`valves closed (${reason})`);
    pour = null;
    $("pouring").textContent = "";
  } else {
    pour ??= { drink: "?", timer: 0, stuck: true };
    pour.stuck = true;
    clearTimeout(pour.timer);
    pour.timer = window.setTimeout(() => endPour("retry"), 500);
    $("pouring").textContent = "VALVE MAY BE OPEN. Cut dispenser power!";
  }
  refreshButtons();
}

function wire() {
  buildJogs();
  const power = $<HTMLInputElement>("power"),
    claw = $<HTMLInputElement>("claw");
  power.oninput = () => ($("powerval").textContent = power.value + "%");
  claw.oninput = () => ($("clawval").textContent = claw.value + "°");
  claw.onchange = () =>
    run("arm-esp", { command: "claw", deg: Number(claw.value) });
  window.addEventListener("blur", releaseJog);
  $("stop").onclick = stopAll;
  document.addEventListener("keydown", (e) => {
    if (e.code === "Escape") stopAll();
  });
  $("resume").onclick = () => run("teleop", { command: "pause", value: false });
  $("enable").onclick = () =>
    run("arm-esp", { command: "enable", value: true });
  $("disable").onclick = () =>
    run("arm-esp", { command: "enable", value: false });
  const speed = $<HTMLInputElement>("speed");
  speed.oninput = () => ($("speedval").textContent = speed.value + "%");
  speed.onchange = () =>
    run("arm-esp", { command: "speed", value: Number(speed.value) / 100 }); // not oninput: one command per drag
  document
    .querySelectorAll<HTMLButtonElement>(".drink")
    .forEach((b) => (b.onclick = () => startPour(b.dataset.drink!)));
  // Best effort: the browser may kill the page before these messages leave.
  const bail = () => {
    releaseJog();
    if (pour) endPour("page hidden");
  };
  document.addEventListener("visibilitychange", () => {
    if (document.hidden) bail();
  });
  window.addEventListener("pagehide", bail);
}

async function start(login: Login | null) {
  try {
    robot = login ? await connect(login) : mockRobot();
  } catch (e) {
    log(`connect failed: ${(e as Error).message}`);
    return;
  }
  $("login").hidden = true;
  wire();
  robot.onLink((up) => {
    linkUp = up;
    // A dropped link or closed tab can leave a valve open.
    if (up) endPour("connected");
    refreshButtons();
  });
  poll("arm-esp");
  poll("dispenser-esp");
}

if (new URLSearchParams(location.search).has("mock")) start(null);
else {
  const hosted = hostedLogin();
  if (hosted) start(hosted);
  else {
    // Manual login for local use; credentials aren't persisted. Hosted logins come from Viam.
    $("login").hidden = false;
    $<HTMLFormElement>("login").onsubmit = (e) => {
      e.preventDefault();
      const v = (id: string) => $<HTMLInputElement>(id).value.trim();
      start({ host: v("host"), keyId: v("keyid"), key: v("key") });
    };
  }
}
