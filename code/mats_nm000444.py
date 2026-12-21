import sys, glob, os, json
import numpy as np, scipy.io as sio
C = sys.argv[1]; out = {}
for f in sorted(glob.glob(C + "/sourcedata/sub-*/pennsieve-*/files/*.mat")):
    rel = os.path.relpath(f, C); m = sio.loadmat(f, squeeze_me=True, struct_as_record=False); d = {}
    if "MinutesFromStart" in m:
        d["MinutesFromStart"] = np.atleast_1d(m["MinutesFromStart"]).astype(float).tolist()
    if "time" in m:
        t = np.atleast_1d(m["time"]).astype(float); d.update(time_min=float(t.min()), time_max=float(t.max()), n=int(t.size),
                                                               stage_counts={str(k): int(v) for k, v in zip(*np.unique(m["stage"], return_counts=True))})
        d["stageCode"] = [str(x) for x in np.atleast_1d(m["stageCode"])]
    out[rel] = d
json.dump(out, sys.stdout, indent=1)
