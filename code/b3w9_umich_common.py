"""c-umich shared helpers: Persyst .lay parsing, scrub rules (from the 2026-10-08 privacy scan of every .lay, docx,
readme, chanHdr/clinHdr and .mat; report work/c-umich/reports/b3w9/scan_report.txt), subject metadata.

Scrub plan (Bruno's batch-3 rule 5: names/IDs removed; dates keep year+month, day set to 01):
  .lay [Patient]: only TestDate/TestTime are filled (First/Last/ID/MedicalRecordN/BirthDate/Physician/Technician are blank
      in every file); TestDate (already shifted by the source to January 2013, day = monitoring day) -> day 01.
  .lay [Comments]: staff names / reviewer initials found in the comment vocabulary are replaced by [staff]/[initials];
      room numbers by [room]; any date by year-month-01. Times of day are kept (not identifying, needed for sleep work).
  docx (LTM, surgical, pathology, electrode-placement): shipped only as scrubbed plain text (docProps author fields
      carry staff names); clinician names, 'Referring physician', dates (day -> 01, undated m/d -> removed) scrubbed.
  ppt/pptx: NOT shipped (UMHS0019.final.pptx docProps title is a person's name, UMHS0022 .ppt holds a real
      recording date 'Sept 10, 2016'; embedded images cannot be text-scanned).
"""
import collections
import re

FS_TOL = 1e-9

# Pennsieve id -> (participant, version)
DATASETS = {"255": ("UMHS0018", 2), "358": ("UMHS0019", 1), "359": ("UMHS0022", 1), "360": ("UMHS0023", 1), "361": ("UMHS0028", 1)}
DOIS = {"255": "10.26275/pmnr-f6br", "358": "10.26275/ngob-yc3c", "359": "10.26275/73j6-8nej", "360": "10.26275/s3jn-eo59", "361": "10.26275/jkbj-f3bn"}

# Intracranial electrode prefixes per subject -> (BIDS channel type, electrode kind) from electrode-placement.docx / LTM.docx
# (batch3/enrich/c-umich/regions_by_subject.tsv). Depth -> SEEG, grid/strip -> ECOG.
ELECTRODES = {
    "UMHS0018": {"AL": ("SEEG", "depth"), "BD": ("SEEG", "depth"), "CD": ("SEEG", "depth"), "DD": ("SEEG", "depth")},
    "UMHS0019": {"PR": ("ECOG", "grid"), "PT": ("ECOG", "grid"), "LT": ("ECOG", "grid"), "BT": ("ECOG", "grid"), "AT": ("ECOG", "strip")},
    "UMHS0022": {k: ("SEEG", "depth") for k in ("LA", "LB", "LC", "LD", "LE")},
    "UMHS0023": {"LT": ("ECOG", "grid"), "LAT": ("ECOG", "grid"), "LH": ("SEEG", "depth"), "PV": ("SEEG", "depth"), "LS": ("SEEG", "depth")},
    "UMHS0028": {"AD": ("SEEG", "depth"), "FA": ("ECOG", "grid"), "FO": ("ECOG", "grid"), "AT": ("ECOG", "strip"), "AP": ("ECOG", "strip"),
                 "MT": ("ECOG", "strip"), "PT": ("ECOG", "grid"), "BT": ("ECOG", "grid")},
}
SCALP = {s.upper() for s in "Fp1 Fp2 F3 F4 C3 C4 P3 P4 O1 O2 F7 F8 T3 T4 T5 T6 Fz Cz Pz A1 A2 T7 T8 P7 P8 Oz Fpz".split()}

# ---------------------------------------------------------------- .lay parsing

def parse_lay(path):
    """Return (sections OrderedDict name -> list of lines without EOL, eol, raw text). Files mix CRLF and LF lines
    (edited .lay files), so lines are split on any EOL."""
    raw = open(path, "rb").read().decode("latin-1")
    eol = "\r\n" if "\r\n" in raw else "\n"
    secs = collections.OrderedDict(); cur = None; pre = []
    for line in raw.split("\n"):
        line = line.rstrip("\r")
        m = re.match(r"^\[(.+)\]\s*$", line)
        if m:
            cur = m.group(1); secs.setdefault(cur, []); continue
        (secs[cur] if cur is not None else pre).append(line)
    return secs, eol, raw


def kv(lines):
    d = collections.OrderedDict()
    for l in lines:
        if "=" in l:
            k, v = l.split("=", 1); d[k.strip()] = v
    return d


def lay_info(path):
    secs, _, _ = parse_lay(path)
    fi, pa = kv(secs.get("FileInfo", [])), kv(secs.get("Patient", []))
    nch = int(fi["WaveformCount"])
    names = [None] * nch
    for l in secs.get("ChannelMap", []):
        if "=" in l:
            n, i = l.rsplit("=", 1)
            i = int(i)
            if 1 <= i <= nch:
                names[i - 1] = n
    st = []
    for l in secs.get("SampleTimes", []):
        if "=" in l:
            a, b = l.split("=", 1); st.append((int(a), float(b)))
    comments = []
    for l in secs.get("Comments", []):
        if not l.strip():
            continue
        p = l.split(",", 4)
        if len(p) < 5:
            continue
        comments.append((float(p[0]), float(p[1]), p[2], p[3], p[4]))
    dt = fi.get("DataType", "0").strip()
    return {"fs": float(fi["SamplingRate"]), "cal": float(fi["Calibration"]), "dtype": "<i4" if dt == "7" else "<i2",
            "bytes": 4 if dt == "7" else 2, "nch": nch, "names": names, "hdrlen": int(fi.get("HeaderLength", "0") or 0),
            "filetype": fi.get("FileType", "").strip(), "mains": fi.get("MainsFrequency", "").strip(), "file": fi.get("File", "").strip(),
            "testdate": pa.get("TestDate", "").strip(), "testtime": pa.get("TestTime", "").strip(), "patient": pa,
            "sampletimes": st, "comments": comments, "sections": list(secs.keys())}

# ---------------------------------------------------------------- scrub rules
# Staff first names / surnames seen in the source (comments, LTM.docx, docProps). Matched as whole words.
NAMES_CI = ["ramesh", "sree", "selwa", "khandker", "glynn", "vargas", "lilian", "colleen", "meghan", "neuronwangyu", "sijin"]
NAMES_CS = ["Ward", "Hall", "Simon", "Linda", "Nabil", "Ashley", "Shi Bei", "Tan"]
# Reviewer / technician initials seen in .lay comments ("r - DN", "r- NAK WS", "mw r", "rnz", "lyw LT4", "SZ TL", ...)
INITIALS = ["sre", "DN", "NAK", "WS", "ws", "nz", "rnz", "mw", "MW", "yw", "YW", "ywr", "lyw", "rjb", "ML", "rET", "nm", "nmr", "TL", "rlms", "RB"]
MONTHS = "jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec|january|february|march|april|june|july|august|september|october|november|december"
MNUM = {m: i for i, ms in enumerate([["jan", "january"], ["feb", "february"], ["mar", "march"], ["apr", "april"], ["may"], ["jun", "june"],
                                       ["jul", "july"], ["aug", "august"], ["sep", "sept", "september"], ["oct", "october"], ["nov", "november"],
                                       ["dec", "december"]], 1) for m in ms}


def _w(tok):
    return r"(?<![A-Za-z0-9])" + re.escape(tok) + r"(?![A-Za-z0-9])"

RX_NAMES_CI = re.compile("|".join(_w(t) for t in NAMES_CI), re.I)
RX_NAMES_CS = re.compile("|".join(_w(t) for t in NAMES_CS))
RX_INIT = re.compile("|".join(_w(t) for t in sorted(INITIALS, key=len, reverse=True)))
RX_ROOM = re.compile(r"(?i)\b(to|in|room)\s+(4A|4104)\b")
# 4-digit year only: 'AT 4/5/6'-style contact lists must not be read as dates (2-digit years only occur in .lay TestDate)
RX_MDY = re.compile(r"(?<![\w/.-])(\d{1,2})/(\d{1,2})/((?:19|20)\d{2})(?![\w/])")
RX_YMD_DOT = re.compile(r"(?<![\w.])(\d{4})\.(\d{2})\.(\d{2})(?![\w.])")
RX_ISO = re.compile(r"(?<![\w-])((?:19|20)\d{2})-(\d{2})-(\d{2})(?![\w-])")
RX_MONTHDAY = re.compile(r"(?i)\b(" + MONTHS + r")\.?\s+(\d{1,2})(?:st|nd|rd|th)?(?:,?\s+((?:19|20)\d{2}))?\b")
RX_ON_MD = re.compile(r"(?i)\b(on|of|dated?|since|from|until|before|after)\s+(\d{1,2})/(\d{1,2})(?![\w/>])")
RX_DR = re.compile(r"\b(Dr\.?|Doctor)\s+[A-Z][A-Za-z'\-]+(\s+[A-Z][A-Za-z'\-]+)?")
RX_CRED = re.compile(r"\b[A-Z][A-Za-z'\-]+(?:,?\s+[A-Z][A-Za-z'\-]*\.?){0,3},?\s+(MD|M\.D\.|NP|RN|PA-C|DO|Ph\.?D\.?)\b")
RX_REFPHYS = re.compile(r"(?i)(referring physician|attending|resident|fellow|technologist|technician|dictated by|signed by|electronically signed)\s*:\s*[^\n]*")
RX_EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+")
RX_PHONE = re.compile(r"\(?\b\d{3}\)?[-. ]\d{3}[-. ]\d{4}\b")
RX_MRN = re.compile(r"(?i)\b(MRN|medical record (number|no)|DOB|date of birth|SSN|patient name)\b")


def _y4(y):
    y = int(y)
    return y + 2000 if y < 100 else y


def scrub_dates(t):
    t = RX_MDY.sub(lambda m: "%d-%02d-01" % (_y4(m.group(3)), int(m.group(1))), t)
    t = RX_YMD_DOT.sub(lambda m: "%s-%s-01" % (m.group(1), m.group(2)), t)
    t = RX_ISO.sub(lambda m: "%s-%s-01" % (m.group(1), m.group(2)), t)
    t = RX_MONTHDAY.sub(lambda m: ("%s-%02d-01" % (m.group(3), MNUM[m.group(1).lower()])) if m.group(3) else "[%s, day removed]" % m.group(1), t)
    t = RX_ON_MD.sub(lambda m: m.group(1) + " [date removed]", t)
    return t


def scrub_names(t):
    t = RX_REFPHYS.sub(lambda m: m.group(1) + ": [name removed]", t)
    t = RX_DR.sub("Dr. [name removed]", t)
    t = RX_CRED.sub(lambda m: "[name removed], " + m.group(1), t)
    t = RX_NAMES_CI.sub("[name removed]", t)
    t = RX_NAMES_CS.sub("[name removed]", t)
    t = RX_EMAIL.sub("[email removed]", t)
    t = RX_PHONE.sub("[phone removed]", t)
    return t


def scrub_comment(t):
    t = RX_NAMES_CI.sub("[staff]", t)
    t = RX_INIT.sub("[initials]", t)
    t = RX_ROOM.sub(lambda m: m.group(1) + " [room]", t)
    t = scrub_dates(t)
    t = RX_EMAIL.sub("[email removed]", t)
    t = RX_PHONE.sub("[phone removed]", t)
    return t


def scrub_testdate(d):
    d = d.strip()
    m = re.match(r"^(\d{1,2})/(\d{1,2})/(\d{2,4})$", d)
    if m:
        return "%s/01/%s" % (m.group(1).zfill(2), m.group(3))
    m = re.match(r"^(\d{4})\.(\d{2})\.(\d{2})$", d)
    if m:
        return "%s.%s.01" % (m.group(1), m.group(2))
    if not d:
        return d
    raise ValueError("unknown TestDate format: %r" % d)


def testdate_ym(d):
    d = d.strip()
    m = re.match(r"^(\d{1,2})/(\d{1,2})/(\d{2,4})$", d)
    if m:
        return _y4(m.group(3)), int(m.group(1)), int(m.group(2))
    m = re.match(r"^(\d{4})\.(\d{2})\.(\d{2})$", d)
    if m:
        return int(m.group(1)), int(m.group(2)), int(m.group(3))
    return None


def scrub_lay_text(path):
    """Scrubbed .lay text (same line endings/latin-1). Patient fields other than TestDate/TestTime must already be blank,
    else they are blanked. Returns (text, n_changed_comments)."""
    secs, eol, raw = parse_lay(path)
    out, cur, nchg = [], None, 0
    for full in [x for x in re.findall(r"[^\n]*\n|[^\n]+$", raw)]:
        line = full.rstrip("\r\n"); end = full[len(line):]
        m = re.match(r"^\[(.+)\]\s*$", line)
        if m:
            cur = m.group(1); out.append(full); continue
        if cur == "Patient" and "=" in line:
            k, v = line.split("=", 1)
            if k.strip() == "TestDate":
                line = k + "=" + scrub_testdate(v)
            elif k.strip() != "TestTime" and v.strip():
                line = k + "= "
        elif cur == "Comments" and line.count(",") >= 4:
            p = line.split(",", 4)
            s = scrub_comment(p[4])
            if s != p[4]:
                nchg += 1
            line = ",".join(p[:4] + [s])
        out.append(line + end)
    return "".join(out), nchg


def contact_name(persyst_name):
    n = persyst_name[:-4] if persyst_name.endswith("-Ref") else persyst_name
    return n


def electrode_group(contact):
    m = re.match(r"^([A-Za-z]+)-?(\d+)$", contact)
    return (m.group(1).upper(), int(m.group(2))) if m else (None, None)


def channel_type(subject, contact, generic_montage):
    """BIDS type + group. generic_montage: file whose names are C1..Cn (no mapping in the source)."""
    up = contact.upper()
    if generic_montage and re.match(r"^C\d+$", up):
        return "MISC", "n/a", "generic Persyst channel name; electrode mapping not given in the source"
    if up in SCALP:
        return "EEG", "scalp", "scalp EEG (10-20)"
    if re.match(r"^(EKG|ECG)\d*$", up):
        return "ECG", "n/a", "EKG"
    if up == "EVENT":
        return "MISC", "n/a", "Persyst Event channel"
    g, k = electrode_group(contact)
    if g and g in ELECTRODES[subject]:
        t, kind = ELECTRODES[subject][g]
        return t, g, "%s %s contact %d" % (g, kind, k)
    return "MISC", "n/a", "not described in the source"


def parse_idx(s):
    """MATLAB index list '[ 11:14 33 ]' -> sorted list of ints."""
    out = []
    for tok in s.replace("[", " ").replace("]", " ").split():
        if ":" in tok:
            a, b = tok.split(":"); out += list(range(int(a), int(b) + 1))
        elif tok.strip():
            out.append(int(tok))
    return sorted(set(out))
