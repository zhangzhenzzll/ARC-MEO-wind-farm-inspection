import sys, os, json, contextlib, io
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")); sys.path.insert(0, os.path.join(ROOT, "python")); os.chdir(ROOT)
import numpy as np, init_guard as G, discrete_meo as F, site_zones, site_instances
from scaled_instances import build_scaled_problem
reg = json.load(open("config/new_sites_registration.json")); zones=[]
for s in sorted(reg["sites"]): zones += site_zones.make_zones(s)
origG, origI = G._ORIGINAL["grounded_initial_population"], G._ORIGINAL["initial_population"]
HANG = {("beech_ridge__z6",8,1)}
n=same=0
def cmp(p, seed):
    global n, same
    r1=np.random.default_rng(seed); a=origG(p,r1,30)
    r2=np.random.default_rng(seed); b=G.grounded_initial_population(p,r2,30)
    r3=np.random.default_rng(seed); c=origI(p,r3,30)
    r4=np.random.default_rng(seed); d=G.initial_population(p,r4,30)
    ok = a==b and c==d and r1.bit_generator.state==r2.bit_generator.state and r3.bit_generator.state==r4.bit_generator.state
    n+=1; same+=ok
    if not ok: print("DIFF", seed)
for zi,z in enumerate(zones):
    for views in (4,8):
        try:
            with contextlib.redirect_stdout(io.StringIO()): p,_=site_instances.build_site_problem(z,views)
        except ValueError: continue
        if int((~(p.communication_rate_Mbps >= p.mission.min_uplink_rate_Mbps).any(axis=0)).sum()): continue
        for l in (0,1,2):
            if (z,views,l) in HANG: continue
            with contextlib.redirect_stdout(io.StringIO()): p,_=site_instances.build_site_problem(z,views,l)
            for r in (1,2,3): cmp(p, 860000+1000*zi+100*views+20*l+r)
for site, ns, base, runs in (("locust_ridge",(52,104,156),820_000,range(1,11)),("bear_creek",(96,144,192),650_000,range(1,4))):
    for nn in ns:
        for v in (0,1,2):
            with contextlib.redirect_stdout(io.StringIO()): p=build_scaled_problem(nn,v,site_key=site)[3]
            for r in runs: cmp(p, base+100*nn+20*v+r)
print(f"identical populations and RNG states: {same}/{n}")
