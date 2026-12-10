"""Certify piecewise-linear angular paths for capsule proxies and estimate lifting load."""
import json
from itertools import combinations
import numpy as np
from scipy.optimize import linprog, nnls
from trajectory import ROOT, OPEN, PRELOAD, STIFFNESS, RADII, gaps, sdf, v01

MASS = {"Nut": .006, "Egg": .065, "Ball": .058, "Bottle": .54, "Offset": .058}


def segments(q, i):
    knee, spans = v01.finger_geometry(q)
    spans.append(("Elbow", knee, knee, 5.5))
    x, y = v01.finger_direction(i)
    return [(np.array([x*r, y*r, z]), np.array([x*s, y*s, t]), h)
            for _, (r,z), (s,t), h in spans]


def pair_clearance(left, right):
    a,b,r = map(np.array, zip(*left))
    c,d,s = map(np.array, zip(*right))
    U = (b-a)[:,None]
    V = (d-c)[None,:]
    W = a[:,None]-c[None,:]
    uu = np.sum(U*U,axis=-1)
    vv = np.sum(V*V,axis=-1)
    uv = np.sum(U*V,axis=-1)
    uw = np.sum(U*W,axis=-1)
    vw = np.sum(V*W,axis=-1)
    rows = []
    for x in (0.,1.):
        y = np.clip((vw+x*uv)/np.maximum(vv,1.e-18),0,1)
        rows.append(np.linalg.norm(W+x*U-y[...,None]*V,axis=-1))
    for y in (0.,1.):
        x = np.clip((y*uv-uw)/np.maximum(uu,1.e-18),0,1)
        rows.append(np.linalg.norm(W+x[...,None]*U-y*V,axis=-1))
    determinant = uu*vv-uv**2
    safe = np.where(determinant>1.e-10,determinant,1)
    x = (uv*vw-vv*uw)/safe
    y = (uu*vw-uv*uw)/safe
    middle = np.linalg.norm(W+x[...,None]*U-y[...,None]*V,axis=-1)
    rows.append(np.where((determinant>1.e-10)&(x>=0)&(x<=1)&(y>=0)&(y<=1),middle,np.inf))
    return np.min(np.min(rows,axis=0)-r[:,None]-s[None,:])


def motion_bound(a,b):
    return abs(np.asarray(a)-np.asarray(b)) @ [100,50]


def fixture_gap(q,i,f,count=241):
    spans = segments(q,i)
    spacing = np.array([np.linalg.norm(b-a) for a,b,_ in spans]) / (count-1)
    return np.min(gaps(q,i,f,count)-spacing/2)


def interval_gap(a,b,ga,gb,i,f,level=0):
    lower = min(ga,gb)-motion_bound(a,b)/2
    if lower>0 or level==8:
        return lower, int(lower<=0)
    mid = (a+b)/2
    m = fixture_gap(mid,i,f)
    left = interval_gap(a,mid,ga,m,i,f,level+1)
    right = interval_gap(mid,b,m,gb,i,f,level+1)
    return min(left[0],right[0]), left[1]+right[1]


def contact_budget(row, f):
    nnormal = []
    joint = []
    for i,q in enumerate(np.array(row["q"])):
        torque = row["F"]/3*RADII-PRELOAD-STIFFNESS*(q-OPEN)
        g = gaps(q,i,f,101)
        active = np.flatnonzero(g<=.23)
        gradient = np.column_stack([(gaps(q+d,i,f,101)-gaps(q-d,i,f,101))/2.e-5
                                    for d in np.eye(2)*1.e-5])
        columns = [-gradient[k] for k in active]
        if not columns:
            joint.append(float(np.linalg.norm(torque)))
            continue
        magnitudes,residual = nnls(np.array(columns).T,torque)
        joint.append(float(residual))
        for k,load in zip(active,magnitudes):
            if load<.01:
                continue
            a,b,r = segments(q,i)[k]
            p = a+np.linspace(0,1,1001)[:,None]*(b-a)
            p = p[np.argmin(sdf(p,f))]
            gradient = np.array([(sdf(p+d,f)-sdf(p-d,f))/.002 for d in np.eye(3)*.001])
            gradient /= np.linalg.norm(gradient)
            nnormal.append((p-r*gradient,-gradient,float(load)))
    return nnormal,joint


def lift(contacts, f, mu):
    center = np.array([*f["offset"],f["depth"]+(102 if f["type"]=="bottle" else 0)])
    if not contacts:
        return 0.
    vectors = []
    for p,n,_ in contacts:
        d = np.cross(n,[0,0,1])
        if np.linalg.norm(d)<1.e-7:
            d = np.cross(n,[1,0,0])
        d /= np.linalg.norm(d)
        e = np.cross(n,d)
        for a in np.arange(16)*np.pi/8:
            force = n+mu*(np.cos(a)*d+np.sin(a)*e)
            vectors.append(np.r_[force,np.cross((p-center)/100,force)])
    matrix = np.column_stack([*vectors,[0,0,1,0,0,0]])
    caps = np.zeros((len(contacts), len(vectors)+1))
    for i in range(len(contacts)):
        caps[i,16*i:16*(i+1)] = 1
    result = linprog(np.r_[np.zeros(len(vectors)),-1],A_ub=caps,b_ub=[f for _,_,f in contacts],
                     A_eq=matrix,b_eq=np.zeros(6),bounds=(0,None),method="highs")
    return float(result.x[-1]) if result.success else 0.


def run():
    path = ROOT/"checks"
    traces = json.loads((path/"trajectories.json").read_text(encoding="utf8"))
    checks = {}
    for name,trace in traces.items():
        samples = np.array([x["q"] for x in trace])
        work = []
        for item in samples:
            shape = [segments(q,i) for i,q in enumerate(item)]
            work.append(min(pair_clearance(shape[i],shape[j]) for i,j in combinations(range(3),2)))
        lower = min(max(work[i],work[i+1])-sum(sorted(motion_bound(a,b))[-2:])
                    for i,(a,b) in enumerate(zip(samples,samples[1:])))
        f = v01.FIXTURES.get(name)
        limits = []
        count = 0
        if f:
            for i in (range(3) if name=="Offset" else range(1)):
                baseline = [fixture_gap(q,i,f) for q in samples[:,i]]
                intervals = [interval_gap(a,b,baseline[k],baseline[k+1],i,f)
                             for k,(a,b) in enumerate(zip(samples[:,i],samples[1:,i]))]
                limits.append(min(c[0] for c in intervals))
                count += sum(c[1] for c in intervals)
        values = dict(samples=len(trace), core_cross_min_mm=float(lower),
                      core_fixture_min_mm=float(min(limits)) if limits else None,
                      without_positive_bound=count)
        if f:
            final = trace[-1]
            lower_load = min(trace,key=lambda r:abs(r["F"]-.8*final["F"]))
            full,residual = contact_budget(final,f)
            low,_ = contact_budget(lower_load,f)
            values.update(weight_N=MASS[name]*9.81, torque_residual_Nmm=residual,
                          lift_N={str(mu):lift(full,f,mu) for mu in (.35,.5,.65)},
                          lift_at_20pct_loss_N={str(mu):lift(low,f,mu) for mu in (.35,.5,.65)})
        print(name,values,flush=True)
        checks[name] = values
    (path/"motion_audit.json").write_text(json.dumps(checks,indent=2),encoding="utf8")


if __name__=="__main__":
    run()
