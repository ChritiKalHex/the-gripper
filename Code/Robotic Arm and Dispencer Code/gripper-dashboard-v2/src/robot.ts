// Everything that knows about Viam lives here. The UI only sees the small `Robot` interface.
import * as VIAM from '@viamrobotics/sdk';
import { getCookie } from 'typescript-cookie';

export type Target = 'arm-esp' | 'dispenser-esp' | 'teleop';
export type Reply = { ok: boolean; error?: string; [k: string]: any };
export interface Robot {
  send(target: Target, command: Record<string, any>, timeoutMs?: number): Promise<Reply>;
  onLink(cb: (up: boolean) => void): void;
}
export type Login = { host: string; keyId: string; key: string };

/** A refused command. Keeps the whole reply, because pot_sync explains itself in `results`. */
export class Refused extends Error {
  constructor(message: string, readonly reply: Reply) { super(message); }
}

/** Hosted on Viam: after login, a cookie named after the machine ID holds the credentials. */
export function hostedLogin(): Login | null {
  const [, kind, machineId] = location.pathname.split('/');
  if (kind !== 'machine' || !machineId) return null;
  const raw = getCookie(machineId);
  if (!raw) return null;
  const c = JSON.parse(raw);
  return { host: c.hostname, keyId: c.apiKey.id, key: c.apiKey.key };
}

export async function connect(login: Login): Promise<Robot> {
  // WebRTC: Viam's cloud only introduces the browser and the Pi ("signaling"),
  // then commands flow peer-to-peer when the network allows it.
  const machine = await VIAM.createRobotClient({
    host: login.host,
    credentials: { type: 'api-key', authEntity: login.keyId, payload: login.key },
    signalingAddress: 'https://app.viam.com:443',
  });
  // One client per resource. The name must match the name in your machine config.
  const clients = {
    'arm-esp': new VIAM.GenericComponentClient(machine, 'arm-esp'),
    'dispenser-esp': new VIAM.GenericComponentClient(machine, 'dispenser-esp'),
    teleop: new VIAM.GenericComponentClient(machine, 'teleop'),
  };
  return {
    async send(target, command, timeoutMs = 2000) {
      // Always set a timeout: a hung request must not look like a successful one.
      const reply = (await clients[target].doCommand(command, { timeoutMs })) as Reply;
      if (!reply.ok) throw new Refused(reply.error ?? `${target} refused ${command.command}`, reply);
      return reply;
    },
    onLink(cb) {
      machine.on('connectionstatechange', (e: any) => cb(e.eventType === VIAM.MachineConnectionEvent.CONNECTED));
      cb(true);
    },
  };
}

/** Fake robot for `?mock`, so the UI can be exercised with nothing plugged in. */
export function mockRobot(): Robot {
  let en = false, spd = 0.5, claw = 90;
  const valves = [0, 0, 0], drinks = ['tea', 'juice', 'water'];
  const pos = [0, 0, 0, 0, 0], axes = ['SH', 'EL', 'BASE', 'PITCH', 'ROLL'];
  const aspd = [1, 1, 1, 1, 1], acc = [1, 1, 1, 1, 1]; // per-motor speed trim and accel scale, like the firmware's aspd= / acc=
  return {
    async send(target, c) {
      console.log('mock', target, JSON.stringify(c));
      if (c.command === 'enable') en = c.value;
      if (c.command === 'speed') { if (c.axis) aspd[axes.indexOf(c.axis)] = c.value; else spd = c.value; }
      if (c.command === 'accel') acc[axes.indexOf(c.axis)] = Math.max(0.05, c.value);
      if (c.command === 'claw') claw = c.deg;
      if (c.command === 'move') pos[axes.indexOf(c.axis)] = c.value;
      if (c.command === 'valve') valves[drinks.indexOf(c.drink)] = c.open ? 1 : 0;
      if (c.command === 'close_all') valves.fill(0);
      if (c.command === 'status') {
        const arm = target === 'arm-esp';
        return { ok: true, status: { connected: true, port: arm ? '/dev/fake0' : '/dev/fake1', last_error: null, stat_age_s: 0.05, drinks,
          stat: arm ? { en: en ? 1 : 0, spd, claw, pos: [...pos], ang: [31.2, 74.8, 43.6], ok: [1, 0], aspd: [...aspd], acc: [...acc] } : { valves: [...valves] } } };
      }
      return { ok: true };
    },
    onLink(cb) { cb(true); },
  };
}