"""Small fixed-step solvers. Coordinates in metres, +Z up, independent of bpy."""

import ctypes
from pathlib import Path
import numpy as np

_lib = ctypes.CDLL(str(Path(__file__).resolve().parents[1] / "_work/interaction/ribbon.dll"))
_buf = np.ctypeslib.ndpointer(np.float64, flags="C_CONTIGUOUS")
_lib.project.argtypes = [_buf, ctypes.c_int, _buf, _buf, ctypes.c_int, _buf, ctypes.c_int, ctypes.c_int]
from mathutils import Vector

DT = 1 / 60


class Fringe:
    def __init__(self, points, stiffness=0.36):
        self.x = [p.copy() for p in points]
        self.v = [Vector() for p in points]
        self.edges = [b - a for a, b in zip(points, points[1:])]
        self.stiffness = stiffness

    def step(self, root, head_turn, spheres):
        self.x[0] = root
        for i, rest in enumerate(self.edges, 1):
            parent = self.x[i - 1]
            target = head_turn @ rest
            old = self.x[i]
            # The first segment is attached. Angular springs weaken near the tip.
            free = old + self.v[i] * DT + Vector((0, 0, -5 * DT**2))
            p = free.lerp(parent + target, 1 if i == 1 else max(0.13, self.stiffness - i * 0.025))
            for center, radius in spheres:
                d = p - center
                if d.length < radius:
                    p = center + d.normalized() * radius
            d = p - parent
            if d.dot(target) < 0.35 * rest.length_squared:
                d = d.lerp(target, 0.65)
            p = parent + d.normalized() * rest.length
            self.v[i] = (p - old) * (0.76 / DT)
            self.x[i] = p


class Ribbon:
    """Single sheet; solver positions in world space, output in root-local space."""

    rows, cols = 25, 5

    def __init__(self, centers, capsules, width=0.095, axis=0, rows=25, tether=0.0):
        self.capsules = capsules
        self.rows = rows
        self.axis = axis
        self.tether = tether
        t = np.linspace(0, 1, self.rows)
        centers = np.asarray(centers)
        self.path = np.stack([np.interp(t, np.linspace(0, 1, len(c)), c) for c in centers.T], axis=1)
        self.width = width
        direction = np.eye(3)[axis]
        self.rest = (
            self.path[:, None, :]
            + np.linspace(-0.5, 0.5, self.cols)[None, :, None] * (self.width * direction)
        ).reshape(-1, 3)
        self.x = self.rest.copy()
        self.v = np.zeros_like(self.x)
        ids = np.arange(len(self.x)).reshape(self.rows, self.cols)
        self.w = np.ones(len(self.x))
        self.w[: self.cols] = 0
        self.w[self.cols : 2 * self.cols] = 0.45
        # Disjoint edge sets permit Gauss-Seidel sweeps without scatter conflicts.
        self.groups = []
        for dy, dx, compliance in [
            (1, 0, 2e-7),
            (0, 1, 2e-7),
            (1, 1, 2e-5),
            (1, -1, 2e-5),
            (2, 0, 1e-4),
            (0, 2, 1e-4),
        ]:
            y, x = np.indices(ids.shape)
            for parity in (0, 1):
                mask = (
                    (y + dy < self.rows)
                    & (x + dx >= 0)
                    & (x + dx < self.cols)
                    & (((y // dy if dy else x // dx) % 2) == parity)
                )
                a, b = ids[mask], ids[y[mask] + dy, x[mask] + dx]
                length = np.linalg.norm(self.rest[a] - self.rest[b], axis=1)
                alpha = compliance / DT**2
                self.groups.append((a, b, length, alpha))
        self.edges = np.vstack(
            [
                np.column_stack((a, b, l, np.full(len(a), alpha), np.zeros(len(a))))
                for a, b, l, alpha in self.groups
            ]
        )
        self.contacts = 0
        self.depth = 0.0
        self.shift = np.zeros(3)
        self.compliance = self.edges[:, 3].copy()

    def bind(self, vertices):
        # Map the two decorative layers to the same triangles, preserving offsets.
        z = self.path[:, 2]
        row = np.interp(vertices[:, 2], z[::-1], np.arange(self.rows)[::-1])
        cx = np.interp(row, np.arange(self.rows), self.path[:, self.axis])
        col = np.clip((vertices[:, self.axis] - cx) / self.width + 0.5, 0, 1) * (self.cols - 1)
        i = np.minimum(row.astype(int), self.rows - 2)
        j = np.minimum(col.astype(int), self.cols - 2)
        u, v = col - j, row - i
        a = i * self.cols + j
        self.tri = np.stack([a, a + np.where(u > v, 1, self.cols), a + self.cols + 1], axis=1)
        self.bary = np.stack([1 - np.maximum(u, v), abs(u - v), np.minimum(u, v)], axis=1)
        self.bary *= np.clip(row[:, None] / 3, 0, 1)

    def offsets(self, shift):
        return np.einsum("ij,ijk->ik", self.bary, (self.x - self.rest - shift)[self.tri])

    def strains(self):
        return np.concatenate(
            [np.linalg.norm(self.x[a] - self.x[b], axis=1) / l for a, b, l, *_ in self.groups[:4]]
        )

    def step(self, shift):
        # Feed sharp mouse jumps to the solver in several smaller moves.
        motion = shift - self.shift
        count = int(np.ceil(np.linalg.norm(motion) / 0.025))
        count = min(max(count, 1), 4)
        if count > 1:
            self.edges[:, 3] = self.compliance * count**2
        self.contacts = 0
        for i in range(1, count + 1):
            self._substep(self.shift + motion * (i / count), DT / count)
        if count > 1:
            self.edges[:, 3] = self.compliance
        self.shift[:] = shift
        self.depth = 0.0
        for start, end, radius in self.capsules:
            axis = end - start
            q = self.x[self.w > 0] - (start + shift)
            d = q - np.clip((q @ axis) / (axis @ axis), 0, 1)[:, None] * axis
            self.depth = max(self.depth, float(radius - np.linalg.norm(d, axis=1).min()))

    def _substep(self, shift, dt):
        old = self.x.copy()
        self.x += self.v * dt
        self.x[:, 2] -= 9.81 * dt**2
        if self.tether:
            self.x += (self.tether * (dt / DT)) * (self.rest + shift - self.x)
        self.x[: self.cols] = self.rest[: self.cols] + shift
        # Soft second row keeps the seam tangent, while the remainder hangs free.
        band = slice(self.cols, 2 * self.cols)
        self.x[band] += 0.4 * (self.rest[band] + shift - self.x[band])
        caps = np.array([[*(a + shift), *(b + shift), r] for a, b, r in self.capsules])
        iterations = 60 if np.abs(self.v).max() > 0.8 else 36
        self.contacts += _lib.project(
            self.x, len(self.x), self.w, self.edges, len(self.edges), caps, len(caps), iterations
        )
        self.v = (self.x - old) * (0.94 ** (dt / DT) / dt)
