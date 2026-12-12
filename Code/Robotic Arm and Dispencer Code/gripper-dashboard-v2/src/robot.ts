// Everything that knows about Viam lives here. The UI only sees the small `Robot` interface.
import * as VIAM from '@viamrobotics/sdk';
import { getCookie } from 'typescript-cookie';

export type Target = 'arm-esp' | 'dispenser-esp' | 'teleop';
export type Reply = { ok: boolean; error?: string; [k: string]: any };
export interface Robot {
  send(target: Target, command: Record<string, any>): Promise<Reply>;
  onLink(cb: (up: boolean) => void): void;
}
export type Login = { host: string; keyId: string; key: string };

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
    async send(target, command) {
      // Always set a timeout: a hung request must not look like a successful one.
      const reply = (await clients[target].doCommand(command, { timeoutMs: 2000 })) as Reply;
      if (!reply.ok) throw new Error(reply.error ?? `${target} refused ${command.command}`);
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
  let en = false, spd = 0.5;
  const valves = [0, 0, 0], drinks = ['tea', 'juice', 'water'];
  return {
    async send(target, c) {
      console.log('mock', target, JSON.stringify(c));
      if (c.command === 'enable') en = c.value;
      if (c.command === 'speed') spd = c.value;
      if (c.command === 'valve') valves[drinks.indexOf(c.drink)] = c.open ? 1 : 0;
      if (c.command === 'close_all') valves.fill(0);
      if (c.command === 'status') {
        const arm = target === 'arm-esp';
        return { ok: true, status: { connected: true, port: arm ? '/dev/fake0' : '/dev/fake1', last_error: null, stat_age_s: 0.05, drinks,
          stat: arm ? { en, spd, ang: [31.2, 74.8, 43.6], ok: [1, 0] } : { valves: [...valves] } } };
      }
      return { ok: true };
    },
    onLink(cb) { cb(true); },
  };
}
