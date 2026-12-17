"""Arm kinematics in the 2D drawing frame (mm, x = out from the base, y = up).

Copied from gripper-firmware/pi/move_to_position.py, which is a port of kinematics.h. No Viam imports.
"""

import math


def vsub(a, b): return (a[0] - b[0], a[1] - b[1])
def vadd(a, b): return (a[0] + b[0], a[1] + b[1])
def vnorm(a): return math.hypot(a[0], a[1])
def vcross(a, b): return a[0] * b[1] - a[1] * b[0]
def vrot(r, th):
    c, s = math.cos(th), math.sin(th)
    return (c * r[0] - s * r[1], s * r[0] + c * r[1])


class ActuatorTriangle:
    def __init__(self, pivot, base, lever):
        a, c = vsub(base, pivot), vsub(lever, pivot)
        self.d = vnorm(a)
        self.r = vnorm(c)
        self.l0 = vnorm(vsub(base, lever))
        self.side = 1.0 if vcross(a, c) >= 0.0 else -1.0
        self.phi0 = self._angle(self.l0)

    def _angle(self, l):
        c = (self.d ** 2 + self.r ** 2 - l * l) / (2.0 * self.d * self.r)
        return math.acos(max(-1.0, min(1.0, c)))

    def rotation(self, dl):
        """Rotation of the lever for a length change dl, or None if the triangle can't close."""
        l = self.l0 + dl
        c = (self.d ** 2 + self.r ** 2 - l * l) / (2.0 * self.d * self.r)
        if c < -1.0 or c > 1.0:
            return None
        return self.side * (math.acos(c) - self.phi0)


class TwoActuatorArm:
    def __init__(self, p, b, y0, x0, m20, zend0, tip0):
        self.P, self.y0, self.x0, self.m20, self.z0, self.t0 = p, y0, x0, m20, zend0, tip0
        self.a1 = ActuatorTriangle(p, b, y0)
        self.a2 = ActuatorTriangle(x0, m20, zend0)

    def solve(self, dl1, da):
        """Forward kinematics, same as TwoActuatorArm::solve. Returns a dict or None."""
        th1 = self.a1.rotation(dl1)
        rel2 = self.a2.rotation(da)
        if th1 is None or rel2 is None:
            return None
        th2 = th1 + rel2
        x = vadd(self.P, vrot(vsub(self.x0, self.P), th1))
        return {
            "theta1": th1, "theta2": th2,
            "y":  vadd(self.P, vrot(vsub(self.y0, self.P), th1)),
            "x":  x,
            "m2": vadd(self.P, vrot(vsub(self.m20, self.P), th1)),
            "zEnd": vadd(x, vrot(vsub(self.z0, self.x0), th2)),
            "tip":  vadd(x, vrot(vsub(self.t0, self.x0), th2)),
        }

    def tip(self, dl1, da):
        s = self.solve(dl1, da)
        return None if s is None else s["tip"]

    # ---- inverse kinematics  -------------------------------------------
    def inverse(self, target, dl1_range, da_range, prefer=(0.0, 0.0), tolerance_mm=0.5):
        """
        Find (dl1, da) so the tip lands on target, staying inside the given dl ranges.
        Coarse grid search, then Newton refinement from the best few grid points.
        Returns (dl1, da, error_mm) for the solution closest to `prefer`, or None.
        """
        lo1, hi1 = dl1_range
        lo2, hi2 = da_range
        N = 40
        seeds = []
        for i in range(N + 1):
            d1 = lo1 + (hi1 - lo1) * i / N
            for j in range(N + 1):
                d2 = lo2 + (hi2 - lo2) * j / N
                t = self.tip(d1, d2)
                if t is not None:
                    seeds.append((vnorm(vsub(t, target)), d1, d2))
        if not seeds:
            return None
        seeds.sort()

        solutions = []
        for _, d1, d2 in seeds[:12]:
            sol = self._newton(target, d1, d2, dl1_range, da_range)
            if sol and sol[2] <= tolerance_mm:
                if all(abs(sol[0] - s[0]) > 1.0 or abs(sol[1] - s[1]) > 1.0 for s in solutions):
                    solutions.append(sol)
        if not solutions:
            d1, d2 = seeds[0][1], seeds[0][2]
            best = self._newton(target, d1, d2, dl1_range, da_range) or (d1, d2, seeds[0][0])
            return ("unreachable",) + best
        # Several poses can reach the same point (e.g. elbow up / elbow down):
        # take the one needing the least actuator travel from where we are now.
        solutions.sort(key=lambda s: abs(s[0] - prefer[0]) + abs(s[1] - prefer[1]))
        return solutions[0]

    def _newton(self, target, d1, d2, r1, r2, iters=30, h=0.01):
        for _ in range(iters):
            t = self.tip(d1, d2)
            if t is None:
                return None
            e = vsub(t, target)
            if vnorm(e) < 1e-3:
                break
            ta, tb = self.tip(d1 + h, d2), self.tip(d1, d2 + h)
            if ta is None or tb is None:
                ta, tb = self.tip(d1 - h, d2), self.tip(d1, d2 - h)
                if ta is None or tb is None:
                    return None
                h = -h
            j11, j21 = (ta[0] - t[0]) / h, (ta[1] - t[1]) / h
            j12, j22 = (tb[0] - t[0]) / h, (tb[1] - t[1]) / h
            det = j11 * j22 - j12 * j21
            if abs(det) < 1e-9:
                return None
            s1 = (j22 * e[0] - j12 * e[1]) / det
            s2 = (-j21 * e[0] + j11 * e[1]) / det
            # Damped step, clamped into travel.
            step = 1.0
            while step > 1e-3:
                n1 = min(max(d1 - step * s1, r1[0]), r1[1])
                n2 = min(max(d2 - step * s2, r2[0]), r2[1])
                nt = self.tip(n1, n2)
                if nt is not None and vnorm(vsub(nt, target)) < vnorm(e):
                    d1, d2 = n1, n2
                    break
                step *= 0.5
            else:
                break
        t = self.tip(d1, d2)
        return None if t is None else (d1, d2, vnorm(vsub(t, target)))
