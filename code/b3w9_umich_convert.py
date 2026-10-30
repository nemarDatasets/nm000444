#!/usr/bin/env python3
"""c-umich Persyst (.lay/.dat) -> BIDS (BrainVision) converter. Runs inside a Voyager Job.

Lossless: a Persyst .dat with HeaderLength=0 and FileType=Interleaved is exactly a BrainVision MULTIPLEXED binary
(INT_16 for DataType 0, INT_32 for DataType 7); the .vhdr carries the .lay Calibration as the per-channel resolution
(uV), so codes x resolution = the Persyst calibrated values. The _ieeg.eeg is a hard link of the downloaded .dat
(same bytes, no 2 TB copy); b3w9_umich_roundtrip.py re-reads every sample through MNE.

Usage: b3w9_umich_convert.py <dl-root> <bids-out> <test|full> <enrich-dir> <report-dir>
  test: convert only the recordings whose .dat is already complete anywhere under dl/<pid>/ (old or new tree)
  full: every .lay/.dat pair of the S3 listing must be present at its canonical (ETag-verified) path, else exit 3
"""
import csv, hashlib, json, os, re, shutil, sys, zipfile
from collections import OrderedDict, defaultdict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import b3w9_umich_common as C

DL, OUT, MODE, ENR, REP = sys.argv[1:6]
os.makedirs(OUT, exist_ok=True); os.makedirs(REP, exist_ok=True)
LOG = open(os.path.join(REP, "convert_%s.log" % MODE), "w")


def log(*a):
    s = " ".join(str(x) for x in a); print(s, flush=True); LOG.write(s + "\n"); LOG.flush()


def wjson(p, d):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="utf-8") as f:
        json.dump(d, f, indent=2, ensure_ascii=False); f.write("\n")


def wtsv(p, header, rows):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="utf-8") as f:
        f.write("\t".join(header) + "\n")
        for r in rows:
            f.write("\t".join(clean(r.get(h, "n/a")) for h in header) + "\n")


def clean(v):
    v = "n/a" if v is None or v == "" else str(v)
    return v.replace("\t", " ").replace("\r", " ").replace("\n", " ")


def link_or_copy(src, dst):
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    if os.path.lexists(dst):
        os.remove(dst)
    try:
        os.link(src, dst); return "hardlink"
    except OSError as e:
        log("  link failed (%s), copying" % e); shutil.copyfile(src, dst); return "copy"


# ------------------------------------------------------------------ inventory
listing = {}
for pid, (sub, ver) in C.DATASETS.items():
    rows = []
    for line in open(os.path.join(DL, "pennsieve_%s_v%d_s3list.tsv" % (pid, ver))):
        p = line.rstrip("\n").split("\t")
        rows.append((p[0], int(p[1])))
    listing[pid] = rows


def locate(pid, path, size):
    canon = os.path.join(DL, pid, path)
    if os.path.isfile(canon) and os.path.getsize(canon) == size:
        return canon
    if MODE == "full":
        return None
    base = os.path.basename(path)
    for c in (os.path.join(DL, pid, "files", path), os.path.join(DL, pid, "files", "files", base), os.path.join(DL, pid, "files", base)):
        if os.path.isfile(c) and os.path.getsize(c) == size:
            return c
    return None


enr_part = {r["participant_id"]: r for r in csv.DictReader(open(os.path.join(ENR, "participants_extra.tsv")), delimiter="\t")}
regions = defaultdict(list)
for r in csv.DictReader(open(os.path.join(ENR, "regions_by_subject.tsv")), delimiter="\t"):
    regions[r["participant_id"]].append(r)

# SOZ / RV / highIIS indices (placement numbering) from clinHdr (255, 358) or readme.md (all)
clin = {}
for pid, (sub, ver) in C.DATASETS.items():
    d = {}
    rd = locate(pid, "readme.md", dict(listing[pid]).get("readme.md", -1))
    if rd:
        t = open(rd, encoding="utf-8", errors="replace").read()
        m = re.search(r"seizure onset zones are:\s*\[([^\]]*)\]", t); d["soz"] = C.parse_idx(m.group(1)) if m else None
        m = re.search(r"resected volume are:\s*\[([^\]]*)\]", t); d["rv"] = C.parse_idx(m.group(1)) if m else None
        d["readme"] = t
    for path, size in listing[pid]:
        if path.endswith(".clinHdr.txt"):
            f = locate(pid, path, size)
            if f:
                for line in open(f):
                    k = line.split(None, 1)
                    if len(k) == 2 and k[0] in ("SOZ", "RV", "highIIS"):
                        d[{"SOZ": "soz", "RV": "rv", "highIIS": "iis"}[k[0]]] = C.parse_idx(k[1])
                    if len(k) == 2 and k[0] == "ILAE_outcome":
                        d["ilae"] = k[1].strip()
    clin[sub] = d
    log("clinical indices", sub, {k: (v if k != "readme" else "...") for k, v in d.items()})

# ------------------------------------------------------------------ recordings
RX_STEM = re.compile(r"^files/UMHS-(\d{4})-(\d{4})\.day-(\d{2})(.*)\.lay$")
recs = []
missing = []
for pid, rows in listing.items():
    sizes = dict(rows)
    for path, size in rows:
        m = RX_STEM.match(path)
        if not m:
            continue
        sub = C.DATASETS[pid][0]; blk, day, sfx = m.group(2), m.group(3), m.group(4)
        datp = path[:-4] + ".dat"
        if datp not in sizes:
            log("NO .dat for", pid, path); missing.append(path); continue
        lay = locate(pid, path, size); dat = locate(pid, datp, sizes[datp])
        if not lay or not dat:
            (missing.append(pid + "/" + datp) if MODE == "full" else None)
            log("skip (not present complete)" if MODE == "test" else "MISSING", pid, path, "lay=%s dat=%s" % (bool(lay), bool(dat)))
            continue
        acq = "day" + day + {"": "", ".1-3am": "clip1to3am", "-scalp": "scalp"}[sfx]
        recs.append(dict(pid=pid, sub=sub, ses=blk, acq=acq, day=int(day), lay=lay, dat=dat, dat_rel=datp, lay_rel=path, dat_size=sizes[datp]))
if MODE == "full" and missing:
    log("FULL MODE: missing files:", missing); sys.exit(3)
log("recordings to convert:", len(recs))

# subject montage index -> contact name (placement numbering) from the richest intracranial montage
info_cache = {}
def info(lay):
    if lay not in info_cache:
        info_cache[lay] = C.lay_info(lay)
    return info_cache[lay]

idx2contact = {}
for pid, (sub, ver) in C.DATASETS.items():
    best = []
    for path, size in listing[pid]:
        if RX_STEM.match(path):
            lay = locate(pid, path, size)
            if not lay:
                continue
            ic = [C.contact_name(n) for n in info(lay)["names"] if n and C.channel_type(sub, C.contact_name(n), False)[0] in ("SEEG", "ECOG")]
            if len(ic) > len(best):
                best = ic
    expect = sum(int(r["n_contacts"]) for r in regions[sub])
    idx2contact[sub] = {i + 1: c for i, c in enumerate(best)}
    log("montage", sub, "intracranial contacts in richest .lay:", len(best), "placement total:", expect, "OK" if len(best) == expect else "MISMATCH")
    if len(best) != expect:
        sys.exit(4)


def norm(c):
    g, k = C.electrode_group(c)
    return "%s%d" % (g, k) if g else c.upper()


def flags(sub, contact):
    d = clin[sub]; out = {}
    for key, col in (("soz", "soz"), ("rv", "resected"), ("iis", "high_iis")):
        if d.get(key) is None:
            out[col] = "n/a"; continue
        names = {norm(idx2contact[sub][i]) for i in d[key] if i in idx2contact[sub]}
        out[col] = "true" if norm(contact) in names else "false"
    return out


def region_for(sub, contact):
    g, k = C.electrode_group(contact)
    for r in regions[sub]:
        el = r["electrode"].upper().split("+")
        if g in el:
            return r
    return None

# ------------------------------------------------------------------ write recordings
manifest = []
scans = defaultdict(list)
for r in sorted(recs, key=lambda r: (r["sub"], r["ses"], r["day"], r["acq"])):
    I = info(r["lay"])
    sub, ses = r["sub"], r["ses"]
    assert I["hdrlen"] == 0 and I["filetype"].lower() == "interleaved", (r, I["hdrlen"], I["filetype"])
    frame = I["nch"] * I["bytes"]
    if r["dat_size"] % frame:
        log("ERROR size not multiple of frame", r, frame); sys.exit(5)
    nsamp = r["dat_size"] // frame
    names = [n if n else "unmapped%d" % (i + 1) for i, n in enumerate(I["names"])]
    contacts = [C.contact_name(n) for n in names]
    seen = defaultdict(int)
    for i, c in enumerate(contacts):
        seen[c] += 1
        if seen[c] > 1:
            contacts[i] = "%s_%d" % (c, i + 1)
    generic = sum(1 for c in contacts if re.match(r"^C\d+$", c.upper())) > 20
    types = [C.channel_type(sub, c, generic) for c in contacts]
    n_ic = sum(1 for t in types if t[0] in ("SEEG", "ECOG"))
    dtype_dir = "ieeg" if (n_ic or generic) else "eeg"
    base = "sub-%s_ses-%s_task-ltm_acq-%s" % (sub, ses, r["acq"])
    d = os.path.join(OUT, "sub-" + sub, "ses-" + ses, dtype_dir)
    os.makedirs(d, exist_ok=True)
    fmt = "INT_32" if I["bytes"] == 4 else "INT_16"
    how = link_or_copy(r["dat"], os.path.join(d, base + "_%s.eeg" % dtype_dir))
    chl = "\n".join("Ch%d=%s,,%r,\u00b5V" % (i + 1, c.replace(",", "\\1"), I["cal"]) for i, c in enumerate(contacts))
    with open(os.path.join(d, base + "_%s.vhdr" % dtype_dir), "w", encoding="utf-8") as f:
        f.write("Brain Vision Data Exchange Header File Version 1.0\n"
                "; Written by b3w9_umich_convert.py: binary = Persyst .dat bytes unchanged; resolution = .lay Calibration\n\n"
                "[Common Infos]\nCodepage=UTF-8\nDataFile=%s_%s.eeg\nMarkerFile=%s_%s.vmrk\nDataFormat=BINARY\n"
                "DataOrientation=MULTIPLEXED\nNumberOfChannels=%d\nSamplingInterval=%r\n\n[Binary Infos]\nBinaryFormat=%s\n\n"
                "[Channel Infos]\n; Each entry: Ch<Channel number>=<Name>,<Reference channel name>,<Resolution in \"Unit\">,<Unit>\n%s\n"
                % (base, dtype_dir, base, dtype_dir, len(contacts), 1e6 / I["fs"], fmt, chl))
    with open(os.path.join(d, base + "_%s.vmrk" % dtype_dir), "w", encoding="utf-8") as f:
        f.write("Brain Vision Data Exchange Marker File Version 1.0\n\n[Common Infos]\nCodepage=UTF-8\nDataFile=%s_%s.eeg\n\n"
                "[Marker Infos]\n; Each entry: Mk<Marker number>=<Type>,<Description>,<Position in data points>,<Size in data points>,"
                "<Channel number (0 = marker is related to all channels)>\nMk1=New Segment,,1,1,0\n" % (base, dtype_dir))
    # channels
    rows = []
    for i, (c, n, (t, g, desc)) in enumerate(zip(contacts, names, types)):
        row = dict(name=c, type=t, units="\u00b5V", low_cutoff="n/a", high_cutoff="n/a", sampling_frequency=repr(I["fs"]),
                   group=g, description=desc, persyst_name=n)
        row.update(flags(sub, c) if t in ("SEEG", "ECOG") else {"soz": "n/a", "resected": "n/a", "high_iis": "n/a"})
        rows.append(row)
    wtsv(os.path.join(d, base + "_channels.tsv"),
         ["name", "type", "units", "low_cutoff", "high_cutoff", "sampling_frequency", "group", "description", "persyst_name", "soz", "resected", "high_iis"], rows)
    # events: scrubbed Persyst comments + discontinuities from [SampleTimes]
    ev = []
    for (t0, dur, f3, f4, txt) in I["comments"]:
        s = C.scrub_comment(txt).strip()
        ev.append(dict(onset="%.6f" % t0, duration="%.6f" % dur, sample=int(round(t0 * I["fs"])), trial_type=s if s else "n/a", event_source="persyst_comment"))
    st = I["sampletimes"]; gaps = 0
    for (s1, t1), (s2, t2) in zip(st, st[1:]):
        exp = (s2 - s1) / I["fs"]; act = (t2 - t1) % 86400.0
        if act - exp > 1.0:
            gaps += 1
            ev.append(dict(onset="%.6f" % (s2 / I["fs"]), duration="0", sample=s2,
                           trial_type="recording_discontinuity: %.3f s of wall-clock time not recorded before this sample" % (act - exp), event_source="persyst_sampletimes"))
    ev.sort(key=lambda e: float(e["onset"]))
    wtsv(os.path.join(d, base + "_events.tsv"), ["onset", "duration", "sample", "trial_type", "event_source"], ev)
    wjson(os.path.join(d, base + "_events.json"), {
        "onset": {"Description": "Persyst comment time (seconds from the first sample of this file; .lay [Comments] field 1), or the sample of a recording discontinuity", "Units": "s"},
        "duration": {"Description": "Persyst comment duration (.lay [Comments] field 2)", "Units": "s"},
        "sample": {"Description": "onset x SamplingFrequency, rounded (0-based sample index)"},
        "trial_type": {"Description": "Verbatim Persyst comment text (clinical/technician annotations and automatic detector labels such as XLSpike, XLEvent, @SeizureDetected(Persyst), sleep-stage tags W/1/2/3/REM), scrubbed: staff names -> [staff], reviewer initials -> [initials], room numbers -> [room], dates -> year-month-01; or a recording_discontinuity derived from the .lay [SampleTimes] wall-clock map"},
        "event_source": {"Description": "persyst_comment or persyst_sampletimes", "Levels": {"persyst_comment": ".lay [Comments] entry", "persyst_sampletimes": "gap > 1 s between consecutive .lay [SampleTimes] anchors"}}})
    cnt = defaultdict(int)
    for t in types:
        cnt[t[0]] += 1
    groups = sorted({t[1] for t in types if t[0] in ("SEEG", "ECOG")})
    side = {
        "TaskName": "ltm",
        "TaskDescription": "Clinical multi-day long-term video-EEG monitoring for pre-surgical epilepsy evaluation (no experimental task); continuous recording with clinical and automatic annotations",
        "InstitutionName": "University of Michigan",
        "SamplingFrequency": I["fs"],
        "PowerLineFrequency": int(I["mains"]) if I["mains"].isdigit() else 60,
        "SoftwareFilters": "n/a",
        "RecordingDuration": nsamp / I["fs"],
        "RecordingType": "discontinuous" if gaps else "continuous",
        "EEGChannelCount": cnt["EEG"], "ECGChannelCount": cnt["ECG"], "MiscChannelCount": cnt["MISC"],
    }
    if dtype_dir == "ieeg":
        side.update({"iEEGReference": "Referential recording: every Persyst channel is named '<contact>-Ref' (common reference); the reference electrode is not described in the source",
                     "ECOGChannelCount": cnt["ECOG"], "SEEGChannelCount": cnt["SEEG"],
                     "iEEGElectrodeGroups": "; ".join("%s: %s" % (g, (region_for(sub, g + "1") or {}).get("region_text", "n/a")) for g in groups) or "n/a",
                     "iEEGPlacementScheme": enr_part[sub]["implant_type"]})
    else:
        side.update({"EEGReference": "Referential recording ('-Ref' channel names, common reference); reference electrode not described in the source"})
    if generic:
        side["Note"] = "This file's .lay names its channels C1..C148 + Event; the source gives no mapping to contacts, so they are typed MISC"
    wjson(os.path.join(d, base + "_%s.json" % dtype_dir), side)
    ymd = C.testdate_ym(I["testdate"])
    acq_time = ("%04d-%02d-01T%s" % (ymd[0], ymd[1], I["testtime"])) if ymd and re.match(r"^\d\d:\d\d:\d\d$", I["testtime"]) else "n/a"
    scans[(sub, ses)].append(dict(filename="%s/%s_%s.vhdr" % (dtype_dir, base, dtype_dir), acq_time=acq_time, monitoring_day=r["day"],
                                  source_file=os.path.basename(r["dat_rel"])))
    manifest.append(dict(sub=sub, ses=ses, dtype=dtype_dir, vhdr=os.path.join(d, base + "_%s.vhdr" % dtype_dir), lay=r["lay"], dat=r["dat"],
                         nch=I["nch"], bytes=I["bytes"], fs=I["fs"], cal=I["cal"], nsamp=nsamp, n_comments=len(I["comments"]), n_gaps=gaps, link=how))
    log("OK %s %s %s nch=%d fs=%s %s nsamp=%d dur=%.1fh comments=%d gaps=%d types=%s %s" % (sub, ses, r["acq"], I["nch"], I["fs"], fmt, nsamp,
        nsamp / I["fs"] / 3600, len(I["comments"]), gaps, dict(cnt), how))

for (sub, ses), rows in scans.items():
    wtsv(os.path.join(OUT, "sub-" + sub, "ses-" + ses, "sub-%s_ses-%s_scans.tsv" % (sub, ses)), ["filename", "acq_time", "monitoring_day", "source_file"], rows)
    wjson(os.path.join(OUT, "sub-" + sub, "ses-" + ses, "sub-%s_ses-%s_scans.json" % (sub, ses)), {
        "acq_time": {"Description": "Recording start: source .lay TestDate (already shifted by the source to January 2013) with the day set to 01 for de-identification (batch-3 rule), plus the .lay TestTime (time of day kept)"},
        "monitoring_day": {"Description": "Day of the long-term monitoring stay, from the source file name (UMHS-xxxx-block.day-NN)"},
        "source_file": {"Description": "Persyst .dat file name in the Pennsieve release; its bytes are the BrainVision .eeg file unchanged"}})

# electrodes.tsv + coordsystem.json per ieeg session
for (sub, ses) in scans:
    d = os.path.join(OUT, "sub-" + sub, "ses-" + ses, "ieeg")
    if not os.path.isdir(d):
        continue
    present = {}
    for f in sorted(os.listdir(d)):
        if f.endswith("_channels.tsv"):
            for row in csv.DictReader(open(os.path.join(d, f)), delimiter="\t"):
                if row["type"] in ("SEEG", "ECOG"):
                    present.setdefault(norm(row["name"]), row["name"])
    rows = []
    for i in sorted(idx2contact[sub]):
        c = present.get(norm(idx2contact[sub][i]))
        if c is None:
            continue
        reg = region_for(sub, c) or {}
        t, kind = C.ELECTRODES[sub][C.electrode_group(c)[0]]
        row = dict(name=c, x="n/a", y="n/a", z="n/a", size="n/a", type=kind, group=C.electrode_group(c)[0], hemisphere=reg.get("hemisphere", "n/a"),
                   placement_index=i, region_text=reg.get("region_text", "n/a"), region_id=reg.get("region_id", "n/a"))
        row.update(flags(sub, c))
        rows.append(row)
    wtsv(os.path.join(d, "sub-%s_ses-%s_electrodes.tsv" % (sub, ses)),
         ["name", "x", "y", "z", "size", "type", "group", "hemisphere", "placement_index", "region_text", "region_id", "soz", "resected", "high_iis"], rows)
    wjson(os.path.join(d, "sub-%s_ses-%s_electrodes.json" % (sub, ses)), {
        "placement_index": {"Description": "Contact number in the source electrode-placement.docx / clinHdr.txt / readme.md numbering"},
        "region_text": {"Description": "Verbatim placement text for the electrode group (electrode-placement.docx and LTM.docx key; batch3/enrich/c-umich/regions_by_subject.tsv)"},
        "region_id": {"Description": "Coarse region label hand-mapped from region_text by the enrichment lane (no atlas); n/a where the source states no target"},
        "hemisphere": {"Description": "L or R as stated in the source text"},
        "soz": {"Description": "Contact in the seizure onset zone per the source (clinHdr.txt SOZ or readme.md)", "Levels": {"true": "yes", "false": "no", "n/a": "not given by the source"}},
        "resected": {"Description": "Contact in the resected volume per the source (clinHdr.txt RV or readme.md)", "Levels": {"true": "yes", "false": "no", "n/a": "not given by the source"}},
        "high_iis": {"Description": "Contact listed in clinHdr.txt highIIS (locations with frequent interictal spikes)", "Levels": {"true": "yes", "false": "no", "n/a": "not given by the source"}}})
    wjson(os.path.join(d, "sub-%s_ses-%s_coordsystem.json" % (sub, ses)), {
        "iEEGCoordinateSystem": "Other", "iEEGCoordinateUnits": "n/a",
        "iEEGCoordinateSystemDescription": "No electrode coordinates are published by the source. electrodes.tsv lists contacts with n/a coordinates and the verbatim placement text (electrode-placement.docx / LTM.docx) per electrode group."})

# ------------------------------------------------------------------ sourcedata (scrubbed)
SD = os.path.join(OUT, "sourcedata")
srcman = []
excluded = []


def docx_text(p):
    z = zipfile.ZipFile(p); parts = []
    for n in z.namelist():
        if re.match(r"word/(document|header\d*|footer\d*|footnotes|endnotes|comments)\.xml$", n):
            x = z.read(n).decode("utf-8", "replace")
            x = re.sub(r"</w:p>", "\n", x); x = re.sub(r"<w:tab/>|</w:tc>", "\t", x); x = re.sub(r"<w:br/>", "\n", x)
            x = re.sub(r"<[^>]+>", "", x)
            x = x.replace("&amp;", "&").replace("&lt;", "<").replace("&gt;", ">").replace("&quot;", '"').replace("&apos;", "'")
            parts.append(x)
    return "\n".join(parts)

for pid, rows in listing.items():
    sub = C.DATASETS[pid][0]
    sdir = os.path.join(SD, "sub-%s" % sub, "pennsieve-%s" % pid)
    for path, size in rows:
        low = path.lower(); dst = os.path.join(sdir, path)
        src = locate(pid, path, size)
        if low.endswith((".ppt", ".pptx", ".jpg", ".ds_store")) or os.path.basename(low) == ".ds_store":
            excluded.append((pid, path, "excluded: " + ("presentation (person name in metadata / real dates / images not text-scannable)" if "ppt" in low else "not data")))
            continue
        if low.endswith(".dat"):
            if RX_STEM.match(path[:-4] + ".lay") and (path[:-4] + ".lay") in dict(rows):
                continue  # converted: bytes live in the BIDS .eeg
            if src is None:
                (excluded.append((pid, path, "MISSING")) if MODE == "full" else None); continue
            how = link_or_copy(src, dst)
            srcman.append((pid, path, size, "orphan .dat without .lay in the source: not converted, kept as published (%s)" % how)); continue
        if src is None:
            log("sourcedata: missing", pid, path); (sys.exit(6) if MODE == "full" else None); continue
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        if low.endswith(".lay"):
            txt, nchg = C.scrub_lay_text(src)
            open(dst, "wb").write(txt.encode("latin-1"))
            srcman.append((pid, path, size, "scrubbed .lay (TestDate day -> 01; %d comments scrubbed)" % nchg))
        elif low.endswith(".docx"):
            t = C.scrub_names(C.scrub_dates(docx_text(src)))
            dst = dst[:-5] + ".scrubbed.txt"
            open(dst, "w", encoding="utf-8").write(t)
            srcman.append((pid, path, size, "docx -> scrubbed plain text %s (names, dates; docx metadata dropped)" % os.path.basename(dst)))
        else:
            shutil.copyfile(src, dst)
            srcman.append((pid, path, size, "copied unchanged"))
shutil.copyfile(os.path.join(ENR, "regions_by_subject.tsv"), os.path.join(SD, "enrichment_regions_by_subject.tsv"))
with open(os.path.join(SD, "SOURCE_FILES.tsv"), "w") as f:
    f.write("pennsieve_id\tpath\tsize\thandling\n")
    for r in srcman + excluded:
        f.write("\t".join(map(str, r if len(r) == 4 else (r[0], r[1], "", r[2]))) + "\n")
    for m in manifest:
        f.write("%s\t%s\t%d\tconverted: bytes unchanged in %s\n" % ([k for k, v in C.DATASETS.items() if v[0] == m["sub"]][0], os.path.relpath(m["dat"], DL), os.path.getsize(m["dat"]), os.path.relpath(m["vhdr"], OUT)[:-5] + ".eeg"))

# ------------------------------------------------------------------ top-level files
README_TMPL = """# Michigan High Res EEG (UMHS0018, UMHS0019, UMHS0022, UMHS0023, UMHS0028)

Multi-day clinical long-term video-EEG monitoring of five patients with drug-resistant epilepsy evaluated for surgery at the
University of Michigan, with intracranial electrodes (stereo-EEG depths and/or subdural ECoG grids and strips) and, in most
recordings, simultaneous scalp EEG (10-20) and EKG. Redistribution in BIDS of five Pennsieve Discover datasets of the
"Michigan High Res EEG database" (William Stacey, Stephen Gliske; Stacey Lab):

| participant | Pennsieve | DOI |
|---|---|---|
| sub-UMHS0018 | 255 (version 2) | https://doi.org/10.26275/pmnr-f6br |
| sub-UMHS0019 | 358 (version 1) | https://doi.org/10.26275/ngob-yc3c |
| sub-UMHS0022 | 359 (version 1) | https://doi.org/10.26275/73j6-8nej |
| sub-UMHS0023 | 360 (version 1) | https://doi.org/10.26275/s3jn-eo59 |
| sub-UMHS0028 | 361 (version 1) | https://doi.org/10.26275/jkbj-f3bn |

Licence: CC BY-NC-SA 4.0, as on all five source datasets (Pennsieve licence field "Creative Commons Attribution -
NonCommercial-ShareAlike").

## Organisation

- `ses-<block>`: the source's recording block number (UMHS-xxxx-**block**.day-NN; a new block starts when the montage or
  the recording system changed). `acq-dayNN`: monitoring day from the source file name; `acq-dayNNclip1to3am` is the
  source's separate 1-3 am clip; `acq-day06scalp` (sub-UMHS0023) is a scalp-only file and is stored under `eeg/`.
- `task-ltm`: clinical long-term monitoring, no experimental task.
- Data: BrainVision. The `.eeg` binary is the Persyst `.dat` file byte for byte (interleaved int16, or int32 where the
  .lay has DataType=7); the `.vhdr` resolution is the `.lay` Calibration (0.2 uV per bit), so the values are exactly the
  Persyst calibrated values. Every sample was re-read through MNE-Python and compared with the original `.dat`
  (round-trip report in the conversion logs).
- Channel names: the Persyst names without the common `-Ref` suffix (original name in `channels.tsv` column
  `persyst_name`). Types: depth contacts SEEG, grid/strip contacts ECOG (electrode groups from electrode-placement.docx /
  LTM.docx), 10-20 scalp channels EEG, EKG ECG, the Persyst `Event` channel and channels the source does not describe MISC.
  One file (sub-UMHS0023 ses-0005) names its channels C1..C148 with no mapping in the source; they are MISC.
- `channels.tsv` / `electrodes.tsv` columns `soz`, `resected`, `high_iis`: seizure-onset-zone, resected-volume and
  frequent-interictal-spike contacts as listed by the source (clinHdr.txt SOZ/RV/highIIS, readme.md); `n/a` where the
  source gives no list (e.g. no SOZ indices for UMHS0022, no resection for UMHS0023).
- `electrodes.tsv`: no coordinates are published (x/y/z = n/a, coordsystem `Other`); each contact carries the verbatim
  placement text of its electrode group (`region_text`) and a coarse hand-mapped `region_id`.
- `events.tsv`: every Persyst comment (onset in seconds from the file start, duration, text) - clinician and technician
  notes, seizure marks, electrical stimulation mapping notes, sleep-stage tags and Persyst detector labels (XLSpike,
  XLEvent, @SeizureDetected) - plus `recording_discontinuity` rows where the .lay [SampleTimes] wall-clock map shows a
  gap of more than 1 s (those recordings have RecordingType `discontinuous`).
- `scans.tsv`: `acq_time` and `monitoring_day`.

## De-identification (privacy review 2026-10-08)

- The .lay [Patient] sections hold no name, patient or record identifier, birth date, physician or technician (blank in the source); the
  recording dates were already shifted by the source to January 2013 (day = monitoring day). Following the NEMAR batch
  rule, every date keeps year and month and has the day set to 01 (acq_time, .lay TestDate, report text); times of day
  are kept.
- Persyst comments: staff names -> `[staff]`, reviewer/technician initials -> `[initials]`, room numbers -> `[room]`.
- Clinical documents (LTM report, electrode placement, pathology, surgical report) are included only as scrubbed plain
  text (`sourcedata/.../*.scrubbed.txt`): clinician names and dates removed, Word document metadata dropped.
- Not included: the PowerPoint files (UMHS0018 images_corrected_RV.pptx, UMHS0019 final.pptx, UMHS0022
  final-discussion.ppt, UMHS0023 final-discussion.pptx, UMHS0028 discussion.ppt) - their metadata/text contain a
  person's name and a real calendar date, and their images cannot be checked automatically; banner.jpg and .DS_Store.

## sourcedata

`sourcedata/sub-<id>/pennsieve-<id>/` mirrors the Pennsieve release: scrubbed `.lay` headers (including the
`Original_Lay_Files` of UMHS0028 and the `hfoMarkedLayFiles` of UMHS0023), chanHdr/clinHdr.txt, sleep scores
(`*-sleep-scores.mat`: time, stage, stageCode, nonREMsleep), MinutesFromStart*.mat, the source MATLAB readers
(lay_hdr_read.m, lay_data_read.m, inifile.m), readme.md, manifest.json and metadata/. The converted `.dat` files are not
duplicated there: each is byte-identical to its BIDS `.eeg` (rename it back and pair it with the `.lay` to recover the
Persyst pair); `sourcedata/SOURCE_FILES.tsv` maps every source file to its handling. UMHS-0023-0003.day-07.dat has no
`.lay` in the source and is kept as published, not converted. `enrichment_regions_by_subject.tsv` is the electrode-group
table used for `electrodes.tsv`.

## Details from the source documents

@EXTRA@
"""
P = []
for pid, (sub, ver) in C.DATASETS.items():
    e = enr_part[sub]; cd = clin[sub]
    age = re.match(r"\s*(\d+)", e["age"]).group(1)
    P.append(dict(participant_id="sub-" + sub, age=age, age_as_reported=e["age"], sex=e["sex"], handedness="n/a", diagnosis=e["diagnosis"],
                  implant_type=e["implant_type"], implanted_hemisphere=e["implanted_hemisphere"], n_intracranial_contacts=e["n_contacts"],
                  surgery_pathology_outcome=e["pathology"], ilae_outcome=cd.get("ilae", "n/a"), soz_or_focus=e["soz_or_focus"],
                  pennsieve_dataset="https://discover.pennsieve.io/datasets/%s (version %d)" % (pid, ver), source_doi="doi:" + C.DOIS[pid]))
wtsv(os.path.join(OUT, "participants.tsv"), list(P[0].keys()), P)
pj = json.load(open(os.path.join(ENR, "participants_extra.json")))
wjson(os.path.join(OUT, "participants.json"), {
    "participant_id": {"Description": "Michigan High Res EEG patient code (UMHSxxxx) used by the source; one Pennsieve dataset per participant"},
    "age": {"Description": "Age in years at monitoring as stated in readme.md (integer years)", "Units": "years"},
    "age_as_reported": {"Description": pj["age"]["Source"]},
    "sex": {"Description": "Sex as stated in the source", "Levels": {"M": "male", "F": "female"}},
    "handedness": {"Description": "not stated in the source"},
    "diagnosis": {"Description": pj["diagnosis"]["Source"]},
    "implant_type": {"Description": pj["implant_type"]["Source"]},
    "implanted_hemisphere": {"Description": pj["implanted_hemisphere"]["Source"]},
    "n_intracranial_contacts": {"Description": pj["n_contacts"]["Description"]},
    "surgery_pathology_outcome": {"Description": "surgery, pathology and outcome; " + pj["pathology"]["Source"]},
    "ilae_outcome": {"Description": "ILAE_outcome field of clinHdr.txt (n/a where the dataset has no clinHdr.txt)"},
    "soz_or_focus": {"Description": pj["soz_or_focus"]["Description"] + "; " + pj["soz_or_focus"]["Source"]},
    "pennsieve_dataset": {"Description": "Source dataset on Pennsieve Discover"},
    "source_doi": {"Description": "DOI of the source dataset"}})
dd = json.load(open(os.path.join(ENR, "dataset_description_extras.json")))
wjson(os.path.join(OUT, "dataset_description.json"), {
    "Name": "Michigan High Res EEG: multi-day intracranial (sEEG/ECoG) and scalp EEG of five epilepsy surgery candidates (UMHS0018, UMHS0019, UMHS0022, UMHS0023, UMHS0028)",
    "BIDSVersion": "1.10.0", "DatasetType": "raw", "License": "CC-BY-NC-SA-4.0",
    "Authors": dd["Authors"],
    "HowToAcknowledge": "Cite the five Pennsieve source datasets (Stacey W, Gliske S; Michigan High Res EEG database): " + ", ".join("https://doi.org/" + C.DOIS[p] for p in C.DATASETS),
    "ReferencesAndLinks": dd["ReferencesAndLinks"] + ["https://discover.pennsieve.io/datasets/%s" % p for p in C.DATASETS],
    "SourceDatasets": [{"URL": "https://discover.pennsieve.io/datasets/%s/version/%d" % (p, v[1]), "DOI": "doi:" + C.DOIS[p], "Version": str(v[1])} for p, v in C.DATASETS.items()],
    "GeneratedBy": [{"Name": "b3w9_umich_convert.py", "Description": "Persyst .lay/.dat to BIDS BrainVision, lossless (binary unchanged, .lay Calibration as resolution); privacy scrub of annotations, dates and clinical texts"}]})
rx = open(os.path.join(ENR, "README_extra.md"), encoding="utf-8").read().split("\n", 1)[1].strip()
rx = re.sub(r"sampling rate not stated.*?headers are read\.", "sampling rate 4096 Hz in every file except the scalp-only UMHS0023 day-06 file (292.571 Hz), from the .lay headers.", rx)
rx = rx.replace(" may show the resected volume over imaging but was not read (size)", " (imaging with the resected volume) is not redistributed (see De-identification)")
open(os.path.join(OUT, "README.md"), "w", encoding="utf-8").write(README_TMPL.replace("@EXTRA@", rx))
wjson(os.path.join(OUT, "task-ltm_channels.json"), {
    "group": {"Description": "Electrode group (electrode name prefix from electrode-placement.docx / LTM.docx); 'scalp' for 10-20 scalp channels; n/a otherwise"},
    "persyst_name": {"Description": "Channel name in the Persyst .lay [ChannelMap] (the BIDS name drops the common '-Ref' suffix)"},
    "soz": {"Description": "Contact in the seizure onset zone per the source (clinHdr.txt SOZ or readme.md)", "Levels": {"true": "yes", "false": "no", "n/a": "not given by the source or not an intracranial contact"}},
    "resected": {"Description": "Contact in the resected volume per the source (clinHdr.txt RV or readme.md)", "Levels": {"true": "yes", "false": "no", "n/a": "not given by the source or not an intracranial contact"}},
    "high_iis": {"Description": "Contact listed in clinHdr.txt highIIS (frequent interictal spikes)", "Levels": {"true": "yes", "false": "no", "n/a": "not given by the source or not an intracranial contact"}}})
open(os.path.join(OUT, "CHANGES"), "w").write("1.0.0 2026-10-08\n  - Initial BIDS conversion of Pennsieve 255 v2, 358 v1, 359 v1, 360 v1, 361 v1 (Michigan High Res EEG).\n")
open(os.path.join(REP, "convert_%s_manifest.json" % MODE), "w").write(json.dumps(manifest, indent=1))
log("recordings converted:", len(manifest), "sourcedata files:", len(srcman), "excluded:", len(excluded))
log("CONVERT_DONE", MODE)
