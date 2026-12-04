"""Candidate terrain library with explicit node/grid connectors and safety audits.

This module does not edit the frozen optimiser, physical scene, or original cache.
It is a model-assessment candidate, not a certified flight planner. The original
8-neighbour DEM energy law is retained; unsafe graph edges are removed before
directed shortest-path search, with explicit safe endpoint connectors.
Turbine collision checks are analytic against the prescribed parked capsules.
Terrain checks sample the supplied bilinear DEM, and do not prove continuous
terrain clearance or account for obstacles absent from those input models.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
import hashlib
import math
from typing import Any

import numpy as np
import windfarm_model as W


_GRAPH_CACHE: dict[str, tuple[Any, ...]] = {}
_SEGMENT_AUDIT_CACHE: dict[tuple, tuple] = {}


@dataclass
class CandidateTerrain:
    library: Any
    anchor_offsets: np.ndarray
    anchor_xyz: np.ndarray
    audit: list[dict]
    usable_for_planning: bool
    graph_cache_hit: bool
    model_status: str
    max_absolute_path_cost_error: float
    graph_audit: dict


class UnsafeCandidateError(RuntimeError):
    def __init__(self, candidate: CandidateTerrain):
        self.candidate = candidate
        super().__init__("Candidate terrain library has unsafe/unverified paths; inspect candidate.audit")


def _geometry(module=None):
    if module is not None:
        return module
    from . import safe_geometry
    return safe_geometry


def _digest(*items):
    h = hashlib.sha256()
    for item in items:
        if isinstance(item, np.ndarray):
            a = np.ascontiguousarray(item)
            h.update(str(a.shape).encode()); h.update(str(a.dtype).encode()); h.update(a.tobytes())
        else:
            h.update(repr(item).encode())
        h.update(b"\0")
    return h.hexdigest()


def _dem_at(scene, xy):
    """Bilinear DEM evaluation; a separate flag prevents clamping being accepted."""
    pts = np.atleast_2d(np.asarray(xy, float))
    xx, yy, zz = np.asarray(scene.dem_x), np.asarray(scene.dem_y), np.asarray(scene.dem_z)
    if xx[0] > xx[-1]:
        xx, zz = xx[::-1], zz[:, ::-1]
    if yy[0] > yy[-1]:
        yy, zz = yy[::-1], zz[::-1, :]
    outside = ((pts[:, 0] < xx[0]-1e-8) | (pts[:, 0] > xx[-1]+1e-8)
               | (pts[:, 1] < yy[0]-1e-8) | (pts[:, 1] > yy[-1]+1e-8))
    col = np.clip(np.searchsorted(xx, pts[:, 0], side="right")-1, 0, len(xx)-2)
    row = np.clip(np.searchsorted(yy, pts[:, 1], side="right")-1, 0, len(yy)-2)
    fx = (pts[:, 0]-xx[col])/(xx[col+1]-xx[col])
    fy = (pts[:, 1]-yy[row])/(yy[row+1]-yy[row])
    z = ((1-fx)*(1-fy)*zz[row,col] + fx*(1-fy)*zz[row,col+1]
         + (1-fx)*fy*zz[row+1,col] + fx*fy*zz[row+1,col+1])
    return z, outside


def segment_cost(p, q, uav, wind):
    """Energy, 3-D length, time on one explicit connector segment.

    Nonvertical segments use exactly the original graph's power law evaluated
    at the segment's actual mean altitude. Vertical segments use the original
    prescribed climb/descent speeds and vertical-power terms, also at actual
    mean altitude. As in the original vertical model, vertical wind drag is
    omitted. These are prescribed model costs, not flight-data calibration.
    """
    p, q = np.asarray(p, float), np.asarray(q, float)
    delta = q-p; horizontal = float(np.linalg.norm(delta[:2])); dz = float(delta[2])
    length = float(np.linalg.norm(delta))
    if length <= 1e-12:
        return 0.0, 0.0, 0.0
    rho = W._air_density(float((p[2]+q[2])/2))
    hover = uav.hover_power_sea_level_W*math.sqrt(1.225/rho)
    if horizontal <= 1e-9:
        velocity = 3.0 if dz > 0 else -2.0
        dt = abs(dz)/abs(velocity); drag = 0.0
    else:
        dt = horizontal/uav.cruise_ground_speed_mps
        velocity = dz/dt
        airspeed = float(np.linalg.norm(delta[:2]/dt-wind))
        drag = 0.5*rho*uav.drag_coefficient*uav.frontal_area_m2*airspeed**3
    vertical = uav.mass_kg*uav.gravity*velocity
    if velocity < 0:
        vertical *= uav.descent_recovery_ratio
    power = max((hover+drag+vertical+uav.avionics_power_W)/uav.propulsion_efficiency,
                uav.minimum_power_W)
    return power*dt, length, dt


def path_cost(path, uav, wind):
    path=np.asarray(path,float)
    if len(path)<2:
        return np.zeros(3)
    return np.sum(_segment_cost_array(path[:-1],path[1:],uav,wind),axis=0)


def _segment_cost_array(p,q,uav,wind):
    """Vector form of segment_cost; columns are energy, distance, time."""
    p=np.asarray(p,float);q=np.asarray(q,float);delta=q-p
    horizontal=np.linalg.norm(delta[:,:2],axis=1);length=np.linalg.norm(delta,axis=1)
    moving=horizontal>1e-9;vertical=(~moving)&(length>1e-12)
    dt=np.zeros(len(p));dt[moving]=horizontal[moving]/uav.cruise_ground_speed_mps
    dt[vertical]=np.abs(delta[vertical,2])/np.where(delta[vertical,2]>0,3.0,2.0)
    vz=np.divide(delta[:,2],dt,out=np.zeros(len(p)),where=dt>0)
    mean_z=(p[:,2]+q[:,2])/2
    rho=1.225*np.maximum(0.25,(1-0.0065*mean_z/288.15)**(5.25588-1))
    hover=uav.hover_power_sea_level_W*np.sqrt(1.225/rho);drag=np.zeros(len(p))
    air=delta[moving,:2]/dt[moving,None]-wind
    drag[moving]=0.5*rho[moving]*uav.drag_coefficient*uav.frontal_area_m2*np.linalg.norm(air,axis=1)**3
    lift=uav.mass_kg*uav.gravity*vz*np.where(vz<0,uav.descent_recovery_ratio,1.0)
    power=np.maximum((hover+drag+lift+uav.avionics_power_W)/uav.propulsion_efficiency,uav.minimum_power_W)
    return np.column_stack((power*dt,length,dt))


def _capsules(scene, layout, geom, wind):
    capsules = []
    for i, xy in enumerate(scene.turbine_xy):
        attr = scene.turbine_attributes[i]
        hub = float(attr["t_hh"]); radius = float(attr["t_rd"])/2
        origin = np.r_[xy, float(scene.turbine_elevation_m[i])+hub]
        for cap in geom.turbine_capsules(radius, hub, wind, 17.0*layout):
            capsules.append((origin+cap.start, origin+cap.end, float(cap.radius),
                             f"{scene.turbine_ids[i]}:{cap.label}"))
    return capsules


def audit_polylines(paths, scene, uav, layout=0, geometrymodule=None, *,
                    wind_from_deg=None, clearance=10.0, terrain_sample_spacing_m=5.0):
    """Audit world-XYZ polylines against *all* physical turbines and sampled DEM.

    Returns (edge records, all_pass). AABB lower bounds may certify a capsule is
    farther than the requested clearance. Every potentially close capsule gets
    exact segment/capsule distance. ``min_clearance_m`` is a conservative bound,
    explicitly flagged; it must not be presented as an exact minimum otherwise.
    The terrain test is sampled nonpenetration (>= 0 AGL), allowing takeoff and
    landing at ground. It is not a continuous or 35-m terrain-clearance proof.
    """
    if terrain_sample_spacing_m <= 0 or clearance < 0:
        raise ValueError("Invalid audit spacing or clearance")
    geom = _geometry(geometrymodule)
    wind = 270.0 if wind_from_deg is None else float(wind_from_deg)
    caps = _capsules(scene, layout, geom, wind)
    aa = np.asarray([x[0] for x in caps]); bb = np.asarray([x[1] for x in caps])
    rr = np.asarray([x[2] for x in caps])
    cap_lo = np.minimum(aa, bb); cap_hi = np.maximum(aa, bb)
    context = _digest(scene.dem_x,scene.dem_y,scene.dem_z,aa,bb,rr,clearance,terrain_sample_spacing_m)
    records = []
    for label, raw_path in paths.items():
        path = np.asarray(raw_path,float)
        if path.ndim != 2 or path.shape[1:] != (3,) or len(path)==0 or not np.isfinite(path).all():
            records.append({"path_key":str(label),"unsafe_turbine":True,"unsafe_terrain_sample":True,
                            "outside_dem":True,"min_clearance_m":None,"min_clearance_is_lower_bound":True,
                            "min_sampled_agl_m":None,"segment_count":0,"error":"invalid path"})
            continue
        # A one-point path still requires endpoint safety checks.
        pairs = list(zip(path[:-1], path[1:])) or [(path[0],path[0])]
        min_clear = math.inf; min_agl = math.inf; unsafe = False; outside = False; bound = False
        nearest = ""; failures = []
        for ix,(p,q) in enumerate(pairs):
            # Audit is direction-independent; use exact float bytes without rounding.
            pb,qb=p.tobytes(),q.tobytes(); key=(context,min(pb,qb),max(pb,qb))
            cached = _SEGMENT_AUDIT_CACHE.get(key)
            if cached is None:
                if len(caps):
                    gap = np.maximum(np.maximum(cap_lo-np.maximum(p,q),np.minimum(p,q)-cap_hi),0)
                    lows = np.linalg.norm(gap,axis=1)-rr
                    values=lows.copy(); exact=lows < clearance+1e-8
                    for j in np.flatnonzero(exact):
                        values[j]=geom.segment_segment_distance(p,q,aa[j],bb[j])-rr[j]
                    idx=int(np.argmin(values)); mc=float(values[idx]); mb=not bool(exact[idx])
                    bad_indices=np.flatnonzero(values < clearance-1e-7)
                    bad=bool(len(bad_indices)); who=caps[idx][3]
                else:
                    mc,mb,bad,who=math.inf,False,False,""
                n=max(1,int(math.ceil(float(np.linalg.norm(q[:2]-p[:2]))/terrain_sample_spacing_m)))
                points=p+(q-p)*np.linspace(0,1,n+1)[:,None]
                dem,off=_dem_at(scene,points[:,:2]); agl=float(np.min(points[:,2]-dem))
                cached=(mc,mb,bad,who,agl,bool(np.any(off)))
                _SEGMENT_AUDIT_CACHE[key]=cached
            mc,mb,bad,who,agl,off=cached
            if mc < min_clear:
                min_clear,bound,nearest=mc,mb,who
            min_agl=min(min_agl,agl); unsafe |= bad; outside |= off
            if bad and len(failures)<5:
                failures.append({"segment":ix,"capsule":who,"clearance_m":mc})
        records.append({"path_key":str(label),"unsafe_turbine":bool(unsafe),
                        "unsafe_terrain_sample":bool(min_agl < -1e-6),"outside_dem":bool(outside),
                        "min_clearance_m":float(min_clear),"min_clearance_is_lower_bound":bool(bound),
                        "min_sampled_agl_m":float(min_agl),"segment_count":len(pairs),
                        "closest_capsule_or_bound":nearest,"capsule_failures":failures})
    passed=all(not(r["unsafe_turbine"] or r["unsafe_terrain_sample"] or r["outside_dem"]) for r in records)
    return records,passed


def _deduplicate(path):
    p=np.asarray(path,float)
    return p[np.r_[True,np.linalg.norm(np.diff(p,axis=0),axis=1)>1e-12]]


def _grid_graph(scene,uav,wind,caps,geom,clearance=10.0):
    """Construct an obstacle-filtered graph; every candidate grid edge is audited."""
    from scipy.sparse import csr_matrix
    rows,cols=scene.dem_z.shape
    xx,yy=np.meshgrid(scene.dem_x,scene.dem_y)
    points=np.column_stack((xx.ravel(),yy.ravel(),scene.dem_z.ravel()+uav.terrain_clearance_m))
    index=np.arange(rows*cols).reshape(rows,cols)
    pairs=[]
    for dr,dc in ((0,1),(1,0),(1,1),(1,-1)):
        r0=max(0,-dr);r1=min(rows,rows-dr);c0=max(0,-dc);c1=min(cols,cols-dc)
        pairs.append(np.column_stack((index[r0:r1,c0:c1].ravel(),index[r0+dr:r1+dr,c0+dc:c1+dc].ravel())))
    edges=np.vstack(pairs);p=points[edges[:,0]];q=points[edges[:,1]]
    lo=np.minimum(p,q);hi=np.maximum(p,q);blocked=np.zeros(len(edges),dtype=bool)
    exact_checks=0
    for a,b,r,_ in caps:
        gap=np.maximum(np.maximum(np.minimum(a,b)-hi,lo-np.maximum(a,b)),0)
        nearby=(np.sum(gap*gap,axis=1)<(r+clearance+1e-8)**2)&(~blocked)
        for j in np.flatnonzero(nearby):
            exact_checks+=1
            if geom.segment_segment_distance(p[j],q[j],a,b)-r<clearance-1e-7:
                blocked[j]=True
    # Sample the actual bilinear DEM along edges; only nonpenetration is certified
    # by this test. Configured graph nodes remain terrain_clearance_m above DEM.
    terrain_bad=np.zeros(len(edges),dtype=bool)
    samples=max(1,int(math.ceil(float(np.max(np.linalg.norm(q[:,:2]-p[:,:2],axis=1)))/5.0)))
    for frac in np.linspace(0,1,samples+1):
        xyz=p+frac*(q-p);z,out=_dem_at(scene,xyz[:,:2])
        terrain_bad|=(xyz[:,2]-z < -1e-6)|out
    allowed=~(blocked|terrain_bad)
    keep=edges[allowed];a=points[keep[:,0]];b=points[keep[:,1]]
    forward=_segment_cost_array(a,b,uav,wind)[:,0]
    backward=_segment_cost_array(b,a,uav,wind)[:,0]
    graph=csr_matrix((np.r_[forward,backward],
                      (np.r_[keep[:,0],keep[:,1]],np.r_[keep[:,1],keep[:,0]])),
                     shape=(len(points),len(points)))
    graph.sort_indices()
    return graph,points,{"grid_nodes":len(points),"undirected_edges_total":len(edges),
                         "undirected_edges_blocked_capsules":int(blocked.sum()),
                         "undirected_edges_blocked_sampled_dem":int(terrain_bad.sum()),
                         "undirected_edges_allowed":int(allowed.sum()),
                         "exact_segment_capsule_tests":exact_checks}


def _safe_connectors(nodes,scene,obstacles,uav,layout,geom,wind_deg,gridpoints,active_grid_nodes=None):
    """Nearest verified grid connector, deterministic on horizontal distance/index.

    Try the explicit vertical/near-grid chain first and then a direct connector.
    Both are audited against all obstacles. A turbine connector also retains at
    least 20 m sampled AGL; support takeoff/landing may touch ground. Search the
    nearest 32 points, then successive batches, until a connector is found.
    """
    ground,_=_dem_at(scene,nodes[:,:2]);flight=nodes.copy();flight[:,2]=ground+uav.terrain_clearance_m
    chosen=[];paths=[];records=[]
    for i,node in enumerate(nodes):
        endpoint,endpoint_ok=audit_polylines({"endpoint":node[None,:]},obstacles,uav,layout,geom,wind_from_deg=wind_deg)
        if not endpoint_ok or (i>=len(scene.candidate_ids) and endpoint[0]["min_sampled_agl_m"]<20-1e-6):
            chosen.append(-1);paths.append(None)
            records.append({"node":i,"grid_index":None,"grid_candidates_tried":0,"passed":False,
                            "reason":"endpoint itself fails capsule/DEM/anchor-height checks"})
            continue
        dist=np.sum((gridpoints[:,:2]-node[:2])**2,axis=1)
        order=np.lexsort((np.arange(len(gridpoints)),dist))
        if active_grid_nodes is not None:
            order=order[np.asarray(active_grid_nodes,dtype=bool)[order]]
        found=False;tried=0
        for start in range(0,len(order),32):
            for index in order[start:start+32]:
                tried+=1
                candidates=(_deduplicate([node,flight[i],gridpoints[index]]),
                            _deduplicate([node,gridpoints[index]]))
                for option,path in enumerate(candidates):
                    rows,ok=audit_polylines({"connector":path},obstacles,uav,layout,geom,wind_from_deg=wind_deg)
                    if ok and (i<len(scene.candidate_ids) or rows[0]["min_sampled_agl_m"]>=20-1e-6):
                        chosen.append(int(index));paths.append(path)
                        records.append({"node":i,"grid_index":int(index),"grid_candidates_tried":tried,
                                        "connector_option":"vertical_then_grid" if option==0 else "direct",
                                        "passed":True})
                        found=True;break
                if found:break
            if found:break
        if not found:
            chosen.append(-1);paths.append(None)
            records.append({"node":i,"grid_index":None,"grid_candidates_tried":tried,"passed":False,
                            "reason":"no audited node-to-grid connector"})
    return chosen,paths,records


def build(scene, uav, mission, layout=0, geometrymodule=None, *, require_safe=True,
          obstacle_scene=None):
    """Build an obstacle-aware safe-anchor candidate without modifying frozen V5.

    Cache is process-local and content-keyed over DEM, endpoints, UAV parameters
    wind, and every physical capsule. Grid searches are reused across view counts
    when physical endpoints and obstacle phase are identical. This finite graph
    does not claim a globally shortest collision-free continuous trajectory.
    ``require_safe=False`` returns failed paths for assessment; the runner must
    gate planning/promotion on ``usable_for_planning``. No on-disk cache writes.
    ``obstacle_scene`` may retain real turbines removed from the task subset;
    it must use the same local coordinate reference as ``scene``.
    """
    from scipy.sparse.csgraph import dijkstra
    geom=_geometry(geometrymodule)
    obstacles=scene if obstacle_scene is None else obstacle_scene
    for coordinate in ("reference_lon","reference_lat"):
        if hasattr(scene,coordinate) and hasattr(obstacles,coordinate):
            if abs(getattr(scene,coordinate)-getattr(obstacles,coordinate))>1e-10:
                raise ValueError("obstacle_scene must use the same local coordinate reference")
    wind_deg=float(mission.wind_from_deg); wind_speed=float(mission.wind_speed_mps)
    offsets=[]; xyz=[]
    for i,xy in enumerate(scene.turbine_xy):
        attr=scene.turbine_attributes[i]; hub=float(attr["t_hh"]); radius=float(attr["t_rd"])/2
        offset=np.asarray(geom.safe_anchor(radius,hub,wind_deg,17.0*layout),float)
        offsets.append(offset); xyz.append(np.r_[xy,float(scene.turbine_elevation_m[i])+hub]+offset)
    offsets=np.asarray(offsets); anchors=np.asarray(xyz)
    nodes=np.vstack((np.column_stack((scene.candidate_xy,scene.candidate_elevation_m)),anchors))
    node_ids=list(scene.candidate_ids)+[f"{s}:safe_anchor" for s in scene.turbine_ids]
    caps=_capsules(obstacles,layout,geom,wind_deg)
    cap_array=np.asarray([np.r_[a,b,r] for a,b,r,_ in caps])
    cache_key=_digest("masked_grid_v1",scene.dem_x,scene.dem_y,scene.dem_z,nodes,asdict(uav),wind_speed,wind_deg,cap_array)
    hit=cache_key in _GRAPH_CACHE
    if hit:
        e,d,t,paths,cost_error,graph_report=_GRAPH_CACHE[cache_key]
    else:
        wind=W._wind_vector(wind_speed,wind_deg); n=len(nodes)
        graph,gridpoints,graph_report=_grid_graph(scene,uav,wind,caps,geom)
        grid,departures,connector_records=_safe_connectors(nodes,scene,obstacles,uav,layout,geom,wind_deg,gridpoints,
                                                         np.diff(graph.indptr)>0)
        graph_report["connectors"]=connector_records
        e=np.full((n,n),np.inf);d=e.copy();t=e.copy();paths={};cost_error=0.0
        np.fill_diagonal(e,0);np.fill_diagonal(d,0);np.fill_diagonal(t,0)
        valid_sources=[i for i,index in enumerate(grid) if index>=0]
        distances,preds=dijkstra(graph,directed=True,indices=[grid[i] for i in valid_sources],return_predecessors=True)
        dep=[path_cost(p,uav,wind) if p is not None else None for p in departures]
        arr=[path_cost(p[::-1],uav,wind) if p is not None else None for p in departures]
        unreachable=[]
        for row,s in enumerate(valid_sources):
            for target in range(n):
                if target==s:
                    continue
                if grid[target]<0 or not np.isfinite(distances[row,grid[target]]):
                    unreachable.append((s,target));continue
                chain=[grid[target]]
                while chain[-1]!=grid[s]:
                    predecessor=int(preds[row,chain[-1]])
                    if predecessor<0 or len(chain)>len(gridpoints):
                        raise RuntimeError("invalid shortest-path predecessor chain")
                    chain.append(predecessor)
                gp=gridpoints[np.asarray(chain[::-1])]
                path=_deduplicate(np.vstack((departures[s],gp,departures[target][::-1])))
                grid_cost=path_cost(gp,uav,wind)
                cost_error=max(cost_error,abs(float(distances[row,grid[target]]-grid_cost[0])))
                combined=grid_cost+dep[s]+arr[target]
                e[s,target],d[s,target],t[s,target]=combined
                paths[(s,target)]=path
                check=path_cost(path,uav,wind)
                cost_error=max(cost_error,float(np.max(np.abs(check-combined))))
        graph_report["unreachable_pairs"]=unreachable
        graph_report["missing_connector_nodes"]=[i for i,g in enumerate(grid) if g<0]
        _GRAPH_CACHE[cache_key]=(e,d,t,paths,cost_error,graph_report)
    audit,safe=audit_polylines(paths,obstacles,uav,layout,geom,wind_from_deg=wind_deg)
    if not(np.isfinite(e).all() and np.isfinite(d).all() and np.isfinite(t).all()) or cost_error>1e-5:
        safe=False
        audit.append({"path_key":"cost_consistency","unsafe_turbine":False,"unsafe_terrain_sample":False,
                      "outside_dem":False,"max_absolute_path_cost_error":cost_error,"error":"nonfinite or inconsistent costs"})
    library=W.EnergyLibrary(e.copy(),d.copy(),t.copy(),paths,node_ids,nodes[:,:2].copy(),nodes[:,2].copy(),wind_speed,wind_deg)
    candidate=CandidateTerrain(library,offsets,anchors,audit,safe,hit,
        "candidate_passed_prescribed_capsules_and_sampled_dem" if safe else "candidate_failed_path_audit",cost_error,graph_report)
    if require_safe and not safe:
        raise UnsafeCandidateError(candidate)
    return candidate


def clear_memory_caches():
    _GRAPH_CACHE.clear();_SEGMENT_AUDIT_CACHE.clear()
