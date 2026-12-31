"""Summarize usable frame traces and retain each repetition separately."""
import csv
import json
import math
import statistics as st
import sys
from collections import defaultdict
from pathlib import Path


def pct(xs, p):
    xs = sorted(xs)
    i = (len(xs)-1)*p
    lo = math.floor(i)
    return xs[lo] + (xs[min(lo+1,len(xs)-1)]-xs[lo])*(i-lo)


def summary(rs):
    def vals(key):
        return [float(r[key]) for r in rs]

    frame = vals("frame_ms")
    gpu = vals("gpu_ms")
    assert len(frame)>60 and min(frame)>0 and all(map(math.isfinite, frame)), "Invalid or too few frames"
    return dict(frames=len(rs), mean_fps=1000/st.mean(frame), frame_p50=pct(frame,.50),
                frame_p95=pct(frame,.95), frame_p99=pct(frame,.99),
                gt_p50=st.median(vals("game_ms")), rt_p50=st.median(vals("render_ms")),
                gpu_p50=st.median(gpu) if sum(v>0 for v in gpu)>len(gpu)*.95 else None,
                solver_mean=st.mean(vals("solver_ms")), solver_p95=pct(vals("solver_ms"),.95),
                mesh_mean=st.mean(vals("surface_ms")), steps_mean=st.mean(vals("steps")),
                strain95_p95=pct(vals("edge_strain95"),.95)*100,
                proxy_pen_p95=pct(vals("proxy_penetration_cm"),.95),
                proxy_pen_max=max(vals("proxy_penetration_cm")))


root = Path(sys.argv[1])
results, combined = [], []
for trace in sorted(root.glob("*/frames.csv"), key=lambda t: int(t.parent.name.removesuffix("p"))):
    groups = defaultdict(list)
    all_runs = defaultdict(list)
    for row in csv.DictReader(trace.open(encoding="utf-8-sig",newline="")):
        groups[row["run"],row["case"]].append(row)
        all_runs[row["case"]].append(row)
    assert set(all_runs)=={"layered_sim","masked_sim","translucent_sim","layered_rigid"}, f"Incomplete cases: {trace}"
    for (run, case), rows in groups.items():
        results.append(dict(resolution=trace.parent.name, run=int(run), case=case, **summary(rows)))
    for case, rows in all_runs.items():
        combined.append(dict(resolution=trace.parent.name,case=case,**summary(rows)))
if not combined:
    raise SystemExit("No frame traces in " + str(root))
(root/"summary.json").write_text(json.dumps({"combined":combined,"by_run":results},indent=2)+"\n",encoding="utf-8")
with (root/"summary.csv").open("w",encoding="utf-8",newline="") as f:
    w=csv.DictWriter(f,fieldnames=list(combined[0]))
    w.writeheader()
    w.writerows(combined)
print("resolution case               frames    FPS   frame median/p95/p99     GPU     solver (mean)   mesh (mean)")
for r in combined:
    print(f"{r['resolution']:>6s} {r['case']:16s} {r['frames']:7d} {r['mean_fps']:6.1f}"
          f" {r['frame_p50']:7.2f}/{r['frame_p95']:5.2f}/{r['frame_p99']:5.2f}"
          f" {(r['gpu_p50'] or 0):8.2f} {r['solver_mean']:10.3f}        {r['mesh_mean']:7.3f}")
