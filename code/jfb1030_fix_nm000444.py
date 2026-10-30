#!/usr/bin/env python3
"""Julien-feedback fixes for NEMAR nm000444 (Oct 2026, external review by J. Gadonneix). Text files only; idempotent.

  item 1  sub-UMHS0023 ses-0005 acq-day08 (C1..C148 + Event, 14.4 h): signal state measured in a Voyager Job
          (code/jfb1030_day08_nm000444.py on the annexed .eeg, results <day08.json>); README section, ieeg.json RecordingNotes,
          and one events.tsv row per contiguous stretch without physiological signal.
  item 2  sleep scores: scans.tsv column sleep_score_axis_start_min (file start on the time axis of the source
          *-sleep-scores.mat), README section with the evidence and the source MinutesFromStart*.mat lists mapped to files.
          Inputs from code/jfb1030_mats_nm000444.py (<mats.json>).
  item 3  orphan UMHS-0023-0003.day-07.dat: README note extended (start time from MinutesFromStartFiles2b-8.mat).
Usage: python code/jfb1030_fix_nm000444.py <nm000444 root> <mats.json> [<day08.json>]
"""
import glob, json, os, re, sys

ROOT, MATS = sys.argv[1], sys.argv[2]
DAY08 = sys.argv[3] if len(sys.argv) > 3 else None
ch = []


def wtext(rel, s):
    f = os.path.join(ROOT, rel)
    if os.path.exists(f) and open(f, encoding="utf-8").read() == s:
        return
    open(f, "w", encoding="utf-8").write(s); ch.append(rel)


def tod_min(acq):
    hh, mm, ss = map(int, acq.split("T")[1].split(":"))
    return hh * 60 + mm + ss / 60


M = json.load(open(MATS, encoding="utf-8"))
sleep = {re.search(r"UMHS-(\d{4})", k).group(1): v for k, v in M.items() if k.endswith("sleep-scores.mat")}
mfs = {re.search(r"sub-UMHS(\d{4})", k).group(1): (os.path.basename(k), v["MinutesFromStart"]) for k, v in M.items() if "MinutesFromStart" in v}

# ---- item 2: scans.tsv column ----
starts = {}
for f in sorted(glob.glob(os.path.join(ROOT, "sub-*/sub-*_scans.tsv")) + glob.glob(os.path.join(ROOT, "sub-*/ses-*/sub-*_scans.tsv"))):
    rel = os.path.relpath(f, ROOT); pid = re.search(r"sub-UMHS(\d{4})", rel).group(1)
    L = open(f, encoding="utf-8").read().rstrip("\n").split("\n"); h = L[0].split("\t"); rows = [l.split("\t") for l in L[1:]]
    ia, idy = h.index("acq_time"), h.index("monitoring_day")
    if "sleep_score_axis_start_min" not in h:
        h.append("sleep_score_axis_start_min"); rows = [r + [""] for r in rows]
    k = h.index("sleep_score_axis_start_min")
    for r in rows:
        v = int(r[idy]) * 1440 + tod_min(r[ia])
        r[k] = f"{v:.2f}" if pid in sleep else "n/a"
        starts.setdefault(pid, []).append((v, r[h.index("source_file")] if "source_file" in h else r[0]))
    wtext(rel, "\t".join(h) + "\n" + "".join("\t".join(r) + "\n" for r in rows))
sj_path = os.path.join(ROOT, "scans.json")
sj = json.load(open(sj_path, encoding="utf-8")) if os.path.exists(sj_path) else {}
if "sleep_score_axis_start_min" not in sj:
    sj["sleep_score_axis_start_min"] = {
        "Description": "Start of this file on the time axis of the source sleep scores (field `time` of UMHS-xxxx-sleep-scores.mat, minutes): "
                       "monitoring_day x 1440 + time of day of acq_time in minutes. Inferred for NEMAR (Oct 2026), not stated by the source; "
                       "see README, Sleep scores. n/a for patients without sleep scores.", "Units": "min"}
    wtext("scans.json", json.dumps(sj, indent=2, ensure_ascii=False) + "\n")

# evidence: first sleep-score time vs file starts on that axis
ev = []
for pid, v in sorted(sleep.items()):
    st = sorted(starts.get(pid, []))
    near = min(st, key=lambda s: abs(s[0] - v["time_min"])) if st else None
    ev.append((pid, v["time_min"], v["time_max"], v["n"], near))

# ---- item 1: ses-0005 day08 ----
d8txt = ""
if DAY08 and os.path.exists(DAY08):
    D = json.load(open(DAY08, encoding="utf-8"))
    W = D["windows"]   # [t0, median sd, p10 sd, p90 sd, p60 share, <30 Hz share, median |r| C1..C90]
    # physiological window: channels not dominated by one common-mode signal (median |r| over C1..C90 < 0.8) and no
    # disconnection transients (90th-percentile channel SD < 2000); gaps of one window merged
    good = [w for w in W if w[6] < 0.8 and w[3] < 2000]
    segs = []
    for w in good:
        if segs and w[0] - segs[-1][1] <= 10:
            segs[-1][1] = w[0] + 10
        else:
            segs.append([w[0], w[0] + 10])
    D["physiological_10s_windows"] = len(good)
    dur = D["dur_s"]
    phys = [s for s in segs if s[1] - s[0] >= 60]
    d8txt = json.dumps({"phys": phys, "n_windows": len(W), "n_good": len(good), "dur_s": dur})
    st = "sub-UMHS0023/ses-0005/ieeg/sub-UMHS0023_ses-0005_task-ltm_acq-day08_"
    # events: one row per stretch without physiological signal
    E = open(os.path.join(ROOT, st + "events.tsv"), encoding="utf-8").read().rstrip("\n").split("\n"); h = E[0].split("\t")
    if not any("no_physiological_signal" in l for l in E):
        gaps, t = [], 0.0
        for a, b in phys:
            if a > t: gaps.append((t, a - t))
            t = b
        if t < dur: gaps.append((t, dur - t))
        rows = [l.split("\t") for l in E[1:]]
        for o, du in gaps:
            fs8 = float(json.load(open(os.path.join(ROOT, st + "ieeg.json"), encoding="utf-8"))["SamplingFrequency"])
            r = ["n/a"] * len(h); r[h.index("onset")] = f"{o:.1f}"; r[h.index("duration")] = f"{du:.1f}"
            if "sample" in h: r[h.index("sample")] = str(int(round(o * fs8)))
            if "event_source" in h: r[h.index("event_source")] = "nemar_signal_check"
            r[h.index("trial_type")] = "no_physiological_signal"
            if "description" in h: r[h.index("description")] = "measured for NEMAR (Oct 2026): flat or disconnected-amplifier signal on C1..C148, see README"
            rows.append(r)
        rows.sort(key=lambda r: float(r[h.index("onset")]))
        wtext(st + "events.tsv", E[0] + "\n" + "".join("\t".join(r) + "\n" for r in rows))
    ejp = st + "events.json"; ej = json.load(open(os.path.join(ROOT, ejp), encoding="utf-8"))
    if "nemar_signal_check" not in ej.get("event_source", {}).get("Levels", {}):
        ej["event_source"]["Description"] = "persyst_comment, persyst_sampletimes or nemar_signal_check"
        ej["event_source"]["Levels"]["nemar_signal_check"] = "added for NEMAR (Oct 2026): stretch without physiological signal measured on the data, see README"
        ej["trial_type"]["Description"] += "; or no_physiological_signal (added for NEMAR, see README)"
        wtext(ejp, json.dumps(ej, indent=2, ensure_ascii=False) + "\n")
    jp = st + "ieeg.json"; j = json.load(open(os.path.join(ROOT, jp), encoding="utf-8"))
    note = ("Measured for NEMAR (Oct 2026, 10-s windows over the whole file): physiological signal on C1..C148 only in "
            + ", ".join(f"{a:.0f}-{b:.0f} s" for a, b in phys) + f" of {dur / 3600:.1f} h; the rest has no physiological signal "
            "(disconnected amplifier). Channel names C1..C148 are generic in the source; no electrode mapping is given. See README.")
    if j.get("RecordingNotes") != note:
        j["RecordingNotes"] = note; wtext(jp, json.dumps(j, indent=2, ensure_ascii=False) + "\n")

# ---- README ----
rp = os.path.join(ROOT, "README.md"); r = open(rp, encoding="utf-8").read()
MARK = "## Sleep scores and file times (Oct 2026)"
if MARK not in r:
    lines = []
    for pid, tmin, tmax, n, near in ev:
        lines.append(f"- UMHS{pid}: {n} scores, time {tmin:.2f}-{tmax:.2f}; first score at the start of `{near[1]}` "
                     f"(axis {near[0]:.2f}, difference {60 * (tmin - near[0]):.0f} s)" if near else f"- UMHS{pid}: {n} scores")
    mlines = []
    for pid, (fn, vals) in sorted(mfs.items()):
        mlines.append(f"- UMHS{pid} `{fn}`: " + ", ".join(f"{x:g}" for x in vals))
    add = f"""

{MARK}
The source sleep scores (`sourcedata/sub-*/pennsieve-*/files/UMHS-xxxx-sleep-scores.mat`, fields `time`, `stage`,
`stageCode`) do not state the origin of `time`. On NEMAR the recording dates keep year and month and have the day set to 01;
the monitoring day is in `scans.tsv` (`monitoring_day`) and the time of day in `acq_time`. With minutes counted as
monitoring_day x 1440 + time of day, the first sleep score of every patient falls on a file start to the second:
{chr(10).join(lines)}
So `time` is consistent with minutes from 00:00 of the day before monitoring day 1. The new `scans.tsv` column
`sleep_score_axis_start_min` gives every file's start on this axis; a score at `time` t lies at t - sleep_score_axis_start_min
minutes into that file (if within its duration). This mapping is inferred from the matches above, not stated by the source.
UMHS0028 has no sleep-score file.

The source also gives `MinutesFromStart*.mat` (readme: "the duration (minutes) from the first EEG sample of the patient to the
first EEG sample taken in each session"), one value per file in file order, from the first file of the list:
{chr(10).join(mlines)}
They agree with the `acq_time` differences between the files to within about 20 min (UMHS0019 is offset by 19.2 min
throughout; UMHS0022 covers days 4-6 and UMHS0023 files 2b-8 only, as their names say). UMHS-0023-0003.day-07.dat (no `.lay`,
see sourcedata above) is the 7th entry of MinutesFromStartFiles2b-8.mat: it starts 6522.63 min after UMHS-0023-0002.day-02,
24 min before UMHS-0023-0004.day-07.
"""
    wtext("README.md", r.rstrip("\n") + add); r = open(rp, encoding="utf-8").read()
MARK2 = "## sub-UMHS0023 ses-0005 day08 (Oct 2026)"
if d8txt and MARK2 not in r:
    if True:
        dd = json.loads(d8txt)
        add = f"""
{MARK2}
This file names its 148 signal channels C1..C148 (plus `Event`); the source gives no mapping to electrodes, so they stay MISC.
Measured in 10-s windows over the whole file ({dd['dur_s'] / 3600:.1f} h, Voyager Job, `code/jfb1030_day08_nm000444.py`): the
channels carry physiological signal only in {", ".join(f"{a:.0f}-{b:.0f} s" for a, b in dd['phys'])} (10-s windows in which the
channels are not dominated by one common signal, median |r| over C1..C90 below 0.8, and the 90th-percentile channel SD is below
2000). After that come large transients up to about 1700 s and then, for the rest of the file, one common-mode signal on all
channels (median |r| 0.95): no physiological signal, as from a disconnected amplifier. The Persyst comments of this file mark
"Breakout box disconnected." and "Breakout box reconnected." at 1498.7 s, next to a 424.8-s recording discontinuity. `events.tsv` now marks the rest as `no_physiological_signal`, and the
ieeg.json `RecordingNotes` says so. An external review found that C1..C90 follow the input order of the ses-0004 day08
montage; this is not stated by the source, so no names were changed.
"""
        wtext("README.md", r.rstrip("\n") + "\n" + add)
cp = os.path.join(ROOT, "CHANGES"); c = open(cp, encoding="utf-8").read()
B = ("  - (Oct 2026, external review by J. Gadonneix) scans.tsv sleep_score_axis_start_min and README section on the sleep-score "
     "time axis and MinutesFromStart (incl. the orphan UMHS-0023-0003.day-07.dat)" + ("; sub-UMHS0023 ses-0005 day08: stretches "
     "without physiological signal marked in events.tsv and RecordingNotes" if d8txt else "") + ". No data file changed.")
if "external review by J. Gadonneix" not in c:
    L = c.split("\n"); i = 1
    while i < len(L) and L[i].startswith(" "):
        i += 1
    L.insert(i, B); wtext("CHANGES", "\n".join(L))
print("changed:", len(ch), ch[:8], d8txt)
