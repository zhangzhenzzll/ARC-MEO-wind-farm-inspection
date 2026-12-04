import sys, os, json, contextlib, io
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")); sys.path.insert(0, os.path.join(ROOT, "python")); os.chdir(ROOT)
import numpy as np, discrete_meo as F, site_zones, site_instances
reg = json.load(open("config/new_sites_registration.json")); zones=[]
for s in sorted(reg["sites"]): zones += site_zones.make_zones(s)
z="beech_ridge__z6"; zi=zones.index(z)
for l in (0,1,2):
    with contextlib.redirect_stdout(io.StringIO()):
        p,meta = site_instances.build_site_problem(z, 8, l)
    rng=np.random.default_rng(1)
    S=set(); B=set()
    for i in range(30000):
        st=F.random_state(p,rng,constructive=True); S.add(st); B.add(tuple(sorted(st.bases)))
    print(z, "v8 l", l, "zone_index", zi, "K", meta["fleet_size"], "available bases", len(F._available_bases(p)), "distinct constructive states", len(S), "distinct base sets", len(B))
