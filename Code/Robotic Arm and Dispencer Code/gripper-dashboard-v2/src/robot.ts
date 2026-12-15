// All Viam-specific code lives here
// the UI sees only the 'Robot' interface
import * as VIAM from "@viamrobotics/sdk";
import { getCookie } from "typescript-cookie";

export type Target = "arm-esp" | "dispenser-esp" | "teleop";
export type Reply = { ok: boolean; error?: string; [k: string]: any };
export interface Robot {
  // Rejects if the request fails or the reply is not ok.
  send(target: Target, command: Record<string, any>): Promise<Reply>;
  onLink(cb: (up: boolean) => void): void;
}
export type Login = { host: string; keyId: string; key: string };

// Reads the cookie Viam sets for hosted apps.
// null if absent and throws if malformed.
export function hostedLogin(): Login | null {
  const [, kind, machineId] = location.pathname.split("/");
  if (kind !== "machine" || !machineId) {
    return null;
  }
  const raw = getCookie(machineId);
  if (!raw) {
    return null;
  }
  const c = JSON.parse(raw);

  return { 
    host: c.hostname, 
    keyId: c.apiKey.id, 
    key: c.apiKey.key 
  };
}

export async function connect(login: Login): Promise<Robot> {
  // WebRTC: Viam only does signaling, the browser and Pi talk P2P.
  const machine = await VIAM.createRobotClient({
    host: login.host,
    credentials: {
      type: "api-key",
      authEntity: login.keyId,
      payload: login.key,
    },
    signalingAddress: "https://app.viam.com:443",
  });
  
  const clients = {
    "arm-esp": new VIAM.GenericComponentClient(machine, "arm-esp"),
    "dispenser-esp": new VIAM.GenericComponentClient(machine, "dispenser-esp"),
    teleop: new VIAM.GenericComponentClient(machine, "teleop"),
  };
  return {
    async send(target, command) {
      const reply = (await clients[target].doCommand(command, {
        timeoutMs: 2000,
      })) as Reply;
      if (!reply.ok)
        throw new Error(reply.error ?? `${target} refused ${command.command}`);
      return reply;
    },
    onLink(cb) {
      machine.on("connectionstatechange", (e: any) =>
        cb(e.eventType === VIAM.MachineConnectionEvent.CONNECTED),
      );
      cb(true);
    },
  };
}

// Backs `?mock`, so the UI runs with no hardware.
export function mockRobot(): Robot {
  let en = false,
    spd = 0.5;
  const valves = [0, 0, 0],
    drinks = ["tea", "juice", "water"];
  return {
    async send(target, c) {
      console.log("mock", target, JSON.stringify(c));
      if (c.command === "enable") { 
        en = c.value; 
      } if (c.command === "speed") {
        spd = c.value;
      } if (c.command === "valve") {
        valves[drinks.indexOf(c.drink)] = c.open ? 1 : 0;
      } if (c.command === "close_all") {
        valves.fill(0);
      } if (c.command === "status") {
        const arm = target === "arm-esp";
        return {
          ok: true,
          status: {
            connected: true,
            port: arm ? "/dev/fake0" : "/dev/fake1",
            last_error: null,
            stat_age_s: 0.05,
            drinks,
            stat: arm
              ? { en, spd, ang: [31.2, 74.8, 43.6], ok: [1, 0] }
              : { valves: [...valves] },
          },
        };
      }
      return { ok: true };
    },
    onLink(cb) {
      cb(true);
    },
  };
}
