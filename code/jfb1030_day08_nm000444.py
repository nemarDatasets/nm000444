import sys, json, csv, os
import numpy as np
C = sys.argv[1]; d = C + "/sub-UMHS0023/ses-0005/ieeg/"
st = d + "sub-UMHS0023_ses-0005_task-ltm_acq-day08_"
rows = list(csv.DictReader(open(st + "channels.tsv"), delimiter="\t")); n = len(rows)
hdr = open(st + "ieeg.vhdr").read()
fmt = "<i4" if "INT_32" in hdr else "<i2"
x = np.memmap(st + "ieeg.eeg", dtype=fmt, mode="r").reshape(-1, n)
fs = 4096; W = 10 * fs; nw = x.shape[0] // W
out = {"n_samples": int(x.shape[0]), "dur_s": x.shape[0] / fs, "fmt": fmt, "windows": []}
cidx = [i for i, r in enumerate(rows) if r["name"].startswith("C")]
for w in range(nw):
    seg = np.asarray(x[w * W:(w + 1) * W, :][:, cidx], dtype=np.float64)
    sd = seg.std(axis=0)
    # 60 Hz share of power on the median channel
    k = int(np.argsort(sd)[len(sd) // 2]); s = seg[:, k] - seg[:, k].mean()
    P = np.abs(np.fft.rfft(s)) ** 2; f = np.fft.rfftfreq(len(s), 1 / fs)
    p60 = P[(f > 58) & (f < 62)].sum() / (P[(f > 0.5) & (f < 1000)].sum() or 1)
    lo = P[(f > 0.5) & (f < 30)].sum() / (P[(f > 0.5) & (f < 1000)].sum() or 1)
    cc = np.corrcoef(seg[::8, :90].T); iu = np.triu_indices(90, 1)
    out["windows"].append([w * 10, float(np.median(sd)), float(np.percentile(sd, 10)), float(np.percentile(sd, 90)),
                           float(p60), float(lo), float(np.nanmedian(np.abs(cc[iu])))])
json.dump(out, sys.stdout)
