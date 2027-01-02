"""Headless Newton VBD comparison. Run outside Blender with newton==1.9.0."""
import argparse
import json
from pathlib import Path
import time

import newton
import numpy as np
import warp as wp


def simulate(scene, path, device, capture, radius, contact_ke):
    with np.load(scene, allow_pickle=False) as data:
        rest, faces, pins = data["rest"], data["cloth_faces"], data["pins"]
        collider, collider_faces = data["collider"], data["collider_faces"]
        bed_center, bed_half_size = data["bed_center"], data["bed_size"]*.5
        count, fps = int(data["frames"]), int(data["fps"])
    with wp.ScopedDevice(device):
        run(rest, faces, pins, collider, collider_faces, bed_center, bed_half_size,
            count, fps, path, wp.get_device(), capture, radius, contact_ke)


def run(rest, faces, pins, collider, collider_faces, bed_center, bed_half_size,
        count, fps, path, device, capture, radius, contact_ke):
    builder = newton.ModelBuilder()
    builder.add_cloth_mesh(pos=wp.vec3(), rot=wp.quat_identity(), scale=1, vel=wp.vec3(),
                           vertices=rest.tolist(), indices=faces.ravel().tolist(),
                           density=.15, tri_ke=1000, tri_ka=1000, tri_kd=.01,
                           edge_ke=.001, particle_radius=radius)
    for i in pins:
        builder.particle_flags[i] &= ~int(newton.ParticleFlags.ACTIVE)
    builder.add_shape_box(body=-1, xform=wp.transform(wp.vec3(*bed_center), wp.quat_identity()),
                          hx=bed_half_size[0], hy=bed_half_size[1], hz=bed_half_size[2])
    builder.add_shape_mesh(body=-1, mesh=newton.Mesh(collider, collider_faces.ravel(), is_solid=False))
    builder.color(include_bending=True)
    model = builder.finalize(device=device)
    model.soft_contact_ke = contact_ke
    model.soft_contact_kd = .01
    model.soft_contact_mu = .5
    pipeline = newton.CollisionPipeline(model)
    contacts = pipeline.contacts()
    solver = newton.solvers.SolverVBD(model, iterations=10, particle_enable_self_contact=True,
                                     particle_self_contact_margin=.008, particle_self_contact_gap=.004)
    current, next_state = model.state(), model.state()
    control = model.control()
    substeps = 4
    def step():
        nonlocal current, next_state
        for _ in range(substeps):
            current.clear_forces()
            pipeline.collide(current, contacts)
            solver.step(current, next_state, control, contacts, 1/(fps*substeps))
            current, next_state = next_state, current

    frames, timings = [current.particle_q.numpy()], []
    capture_start = time.perf_counter()
    if capture:
        if not device.is_cuda:
            raise ValueError("--capture requires a CUDA device")
        # An even number of substeps leaves the current state at the same
        # address, so the recorded calls can be reused for each output frame.
        with wp.ScopedCapture() as graph:
            step()
    setup_seconds = time.perf_counter()-capture_start
    for _ in range(1, count):
        start = time.perf_counter()
        if capture:
            wp.capture_launch(graph.graph)
        else:
            step()
        frames.append(current.particle_q.numpy())  # synchronize and include transfer cost
        timings.append(time.perf_counter()-start)
    frames = np.asarray(frames)
    if not np.isfinite(frames).all() or not np.allclose(frames[:, pins], rest[pins], atol=1e-6):
        raise RuntimeError("Newton returned non-finite frames or moved the supports")
    np.savez_compressed(path, frames=frames, rest=rest, seconds=sum(timings))
    print("NEWTON", json.dumps(dict(device=str(device), gpu=getattr(device, "name", None),
          version=newton.__version__, warp=wp.__version__, frames=len(frames),
          capture=capture, capture_setup_ms=setup_seconds*1000,
          contact_radius=radius, contact_stiffness=contact_ke,
          first_step_ms=timings[0]*1000, steady_mean_ms=float(np.mean(timings[1:])*1000),
          steady_p95_ms=float(np.percentile(timings[1:], 95)*1000), step_ms=[t*1000 for t in timings])),
          flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("scene", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--device", default="cuda:0")
    parser.add_argument("--capture", action="store_true")
    parser.add_argument("--contact-radius", type=float, default=.004)
    parser.add_argument("--contact-stiffness", type=float, default=1000)
    args = parser.parse_args()
    simulate(args.scene, args.output, args.device, args.capture, args.contact_radius, args.contact_stiffness)
