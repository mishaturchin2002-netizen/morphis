"""Reconstruct the V1.0 quasistatic force continuation in mm, N and radians."""
from pathlib import Path
import sys
import numpy as np
from scipy.optimize import minimize

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "baseline"))
import generate_gripper as v01

OPEN = np.radians([-16., -24.])
STOP = np.radians([62., 78.])
RADII = np.array([10., 7.])
STIFFNESS = np.array([150., 280.])
PRELOAD = np.array([7., 45.])
FORCE_LIMITS = {"Nut": 90., "Egg": 63., "Ball": 90., "Bottle": 142., "Offset": 90., "Empty": 93.}
ORDER = [1, 2, 0]


def poly_distance(points, corners, revolution=False):
    starts = np.array(corners)
    ends = np.roll(starts, -1, axis=0)
    steps = ends - starts
    diff = points[..., None, :] - starts
    lengths = np.maximum(np.sum(steps * steps, axis=1), 1.e-20)
    ratio = np.clip(np.sum(diff * steps, axis=-1) / lengths, 0, 1)
    distance = np.sum((diff - ratio[..., None] * steps) ** 2, axis=-1)
    if revolution:
        index = (abs(starts[:, 0]) < 1.e-10) & (abs(ends[:, 0]) < 1.e-10)
        distance[..., index] = np.inf
    x, y = points[..., 0, None], points[..., 1, None]
    toggles = ((starts[:, 1] > y) != (ends[:, 1] > y)) & (
        x < starts[:, 0] + (y - starts[:, 1]) * steps[:, 0] / np.where(steps[:, 1] != 0, steps[:, 1], 1))
    return np.sqrt(np.min(distance, axis=-1)) * np.where(np.count_nonzero(toggles, axis=-1) % 2, -1., 1.)


def sdf(p, fixture):
    if fixture is None:
        return np.full(p.shape[:-1], 1.e3)
    q = p - np.array([*fixture["offset"], fixture["depth"]])
    kind = fixture["type"]
    radial = np.linalg.norm(q[..., :2], axis=-1)
    if kind == "ball":
        return np.linalg.norm(q, axis=-1) - fixture["diameter"] / 2
    if kind == "nut":
        ds = np.maximum(poly_distance(q[..., :2], v01.hex_profile(fixture)), fixture["bore"] / 2 - radial)
        dz = np.abs(q[..., 2]) - fixture["height"] / 2
        return np.hypot(np.maximum(ds, 0), np.maximum(dz, 0)) + np.minimum(np.maximum(ds, dz), 0)
    if kind == "egg":
        t = np.linspace(0, np.pi, 57)
        x = np.sin(t) * (1 + .16 * np.cos(t))
        profile = np.column_stack((21.5 * x / max(x), 29 * np.cos(t)))
    else:
        profile = v01.bottle_profile(fixture)
    return poly_distance(np.stack((radial, q[..., 2]), axis=-1), profile, True)


def gaps(q, i, fixture, count=41):
    knee, spans = v01.finger_geometry(q)
    spans.append(("Elbow", knee, knee, 5.5))
    _, start, end, radii = zip(*spans)
    start = np.array(start)
    end = np.array(end)
    sample = start[:, None] + (end - start)[:, None] * np.linspace(0, 1, count)[None, :, None]
    c, s = v01.finger_direction(i)
    points = np.dstack((c * sample[..., 0], s * sample[..., 0], sample[..., 1]))
    return np.min(sdf(points, fixture), axis=1) - radii


def equilibrium(previous, i, fixture, tension):
    load = tension * RADII - PRELOAD
    ideal = np.clip(OPEN + load / STIFFNESS, OPEN, STOP)
    if np.max(abs(ideal - previous)) < .035 and np.min(gaps(ideal, i, fixture)) >= .13:
        return ideal
    opt = minimize(lambda q: .5 * (STIFFNESS * (q - OPEN)) @ (q - OPEN) - load @ (q - OPEN),
                   previous, jac=lambda q: STIFFNESS * (q - OPEN) - load,
                   bounds=list(zip(np.maximum(OPEN, previous - .045), np.minimum(STOP, previous + .045))),
                   constraints=[{"type": "ineq", "fun": lambda q: gaps(q, i, fixture) - .13}],
                   method="SLSQP", options={"ftol": 3.e-8, "maxiter": 45})
    if np.min(gaps(opt.x, i, fixture)) < .128:
        raise RuntimeError((i, tension, opt.message))
    return opt.x


def solve(case):
    fixture = v01.FIXTURES.get(case)
    symmetric = case != "Offset"
    q = np.repeat(OPEN[None, :], 3, axis=0)
    trace = []
    for f in np.arange(0, FORCE_LIMITS[case] + .01, .5):
        if f:
            q = np.array([equilibrium(q[i], i, fixture, f / 3) for i in range(1 if symmetric else 3)])
            if symmetric:
                q = np.repeat(q, 3, axis=0)
        pulls = (q - OPEN) @ RADII
        u = float(np.mean(pulls))
        if u > 11.75:
            break
        a, b, c = pulls[ORDER]
        angles = [np.arcsin(((b + c) / 2 - a) / 66), np.arcsin((c - b) / 58)]
        trace.append(dict(F=float(f), q=q.tolist(), s=pulls.tolist(), u=u,
                          drive=u + float(f) / 30, rocker=angles,
                          gaps=[gaps(p, i, fixture, 101).tolist() for i, p in enumerate(q)]))
    return trace
