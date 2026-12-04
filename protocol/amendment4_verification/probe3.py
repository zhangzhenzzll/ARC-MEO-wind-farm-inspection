import sys, os, json, time, contextlib, io
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")); sys.path.insert(0, os.path.join(ROOT, "python")); os.chdir(ROOT)
import numpy as np
import init_guard as G
G.MAX_DUPLICATES = 10**9
from scaled_instances import build_scaled_problem
from revision_methods import build_variant_problem
out=open("results/amendment4_probe3.jsonl","w")
def go(tag, p, seed):
    for k in G.LONGEST: G.LONGEST[k]=0
    t=time.perf_counter()
    G.grounded_initial_population(p, np.random.default_rng(seed), 30)
    a=dict(G.LONGEST)
    for k in G.LONGEST: G.LONGEST[k]=0
    G.initial_population(p, np.random.default_rng(seed), 30)
    out.write(json.dumps(dict(tag=tag, seed=seed, longest_grounded_path=a, longest_plain=dict(G.LONGEST), dt=round(time.perf_counter()-t,2)))+"\n"); out.flush()
for site, ns, base, runs in (("locust_ridge",(52,104,156),820_000,range(1,11)),("bear_creek",(96,144,192),650_000,range(1,4))):
    for n in ns:
        for v in (0,1,2):
            with contextlib.redirect_stdout(io.StringIO()):
                _,_,_,p,_ = build_scaled_problem(n, v, site_key=site)
            for r in runs: go(f"{site} N{n} l{v} r{r}", p, base+100*n+20*v+r)
import run_dynamic_replanning as D
for ev in ["Nominal", "RF Shadow", "Two-Base Outage", "Data Surge", "Combined Disturbance", "Recovery"]:
    with contextlib.redirect_stdout(io.StringIO()):
        p,_ = D.event_problem(ev)
    for r in range(1,11): go(f"S4 {ev} r{r}", p, 930_000+r)

from revision_runner import SENSITIVITY
for c,cfg in SENSITIVITY.items():
    cfg=dict(cfg); cfg.pop("weights",None)
    with contextlib.redirect_stdout(io.StringIO()):
        p = build_variant_problem(104, 0, **cfg)
    for r in range(1,11): go(f"S5 {c} r{r}", p, 970_000+r)
print("done")
