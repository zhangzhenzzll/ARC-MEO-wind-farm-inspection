import sys, os, json, time, contextlib, io
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")); sys.path.insert(0, os.path.join(ROOT, "python")); os.chdir(ROOT)
import numpy as np
import init_guard as G
G.MAX_DUPLICATES = int(sys.argv[1])
import site_zones, site_instances
reg = json.load(open("config/new_sites_registration.json"))
zones = []
for s in sorted(reg["sites"]): zones += site_zones.make_zones(s)
out = open(f"results/amendment4_probe2_{sys.argv[1]}.jsonl","w")
for zi, z in enumerate(zones):
    for views in (4, 8):
        try:
            with contextlib.redirect_stdout(io.StringIO()):
                p, meta = site_instances.build_site_problem(z, views)
        except ValueError: continue
        if int((~(p.communication_rate_Mbps >= p.mission.min_uplink_rate_Mbps).any(axis=0)).sum()): continue
        for l in (0,1,2):
            with contextlib.redirect_stdout(io.StringIO()):
                p, meta = site_instances.build_site_problem(z, views, l)
            for r in (1,2,3):
                seed = 860000 + 1000*zi + 100*views + 20*l + r
                for k in G.LONGEST: G.LONGEST[k]=0
                b = dict(G.TRIGGERED); t=time.perf_counter()
                G.grounded_initial_population(p, np.random.default_rng(seed), 30)
                rec = dict(zone=z, views=views, l=l, r=r, K=meta["fleet_size"], N=meta["task_count"], dt=round(time.perf_counter()-t,2),
                           longest=dict(G.LONGEST), trig={k:G.TRIGGERED[k]-b[k] for k in b})
                out.write(json.dumps(rec)+"\n"); out.flush()
print("done")
