[![DOI](https://img.shields.io/badge/DOI-10.82901%2Fnemar.nm000444-blue)](https://doi.org/10.82901/nemar.nm000444)

# Michigan high-resolution EEG: multi-day intracranial (sEEG/ECoG) and scalp EEG of five epilepsy surgery candidates

## What this dataset is

BIDS (raw) iEEG, EEG dataset: Michigan high-resolution EEG: multi-day intracranial (sEEG/ECoG) and scalp EEG of five epilepsy surgery candidates. This deposit contains 5 participant(s); 7 session label(s); 44 iEEG recording(s), 1 EEG recording(s); task(s): ltm. Source record: https://discover.pennsieve.io/datasets/255/version/2.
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

- The source .lay [Patient] sections (the .lay files themselves are not part of this release) held no name, patient or record identifier, birth date, physician or technician (blank in the source); the
  recording dates were already shifted by the source to January 2013 (day = monitoring day). Following the NEMAR batch
  rule, every date keeps year and month and has the day set to 01 (acq_time, the .lay TestDate of the source, report text). Times of day
  were kept at first; since version 1.0.3 every acq_time is YYYY-MM-01T00:00:00 and holds no time of day (CHANGES 1.0.3).
- Persyst comments: staff names -> `[staff]`, reviewer/technician initials -> `[initials]`, room numbers -> `[room]`.
- Clinical documents (LTM report, electrode placement, pathology, surgical report) are included only as scrubbed plain
  text (`sourcedata/.../*.scrubbed.txt`): clinician names and dates removed, Word document metadata dropped.
- Not included: the PowerPoint files (UMHS0018 images_corrected_RV.pptx, UMHS0019 final.pptx, UMHS0022
  final-discussion.ppt, UMHS0023 final-discussion.pptx, UMHS0028 discussion.ppt) - their metadata/text contain a
  person's name and a real calendar date, and their images cannot be checked automatically; banner.jpg and .DS_Store.

## sourcedata

`sourcedata/sub-<id>/pennsieve-<id>/` holds the scrubbed clinical documents, chanHdr/clinHdr.txt, sleep scores (`*-sleep-scores.mat`: time, stage, stageCode, nonREMsleep), MinutesFromStart*.mat, the source MATLAB readers (lay_hdr_read.m, lay_data_read.m, inifile.m), readme.md, manifest.json and metadata/ of the five Pennsieve releases. The native Persyst `.lay` headers and `.dat` signal files are not included in this release (each converted `.dat` is byte-identical to its BIDS `.eeg`); see sourcedata/README.md. `sourcedata/SOURCE_FILES.tsv` lists the included source files. `enrichment_regions_by_subject.tsv` is the electrode-group table used for `electrodes.tsv`.

## Details from the source documents

**Task / paradigm.** Multi-day clinical long-term video-EEG monitoring (scalp + intracranial) for pre-surgical evaluation, with sleep staging (UMHS-xxxx-sleep-scores.mat) (readme.md Overview of each dataset; LTM.docx reports). UMHS0018: 4 days sEEG (readme) / 8-day report; UMHS0019: 7 days scalp + 8 days intracranial; UMHS0022: 8 days scalp + sEEG; UMHS0023: 8 days; UMHS0028: 5 days (readme) / 9-day report.

**Recording system.** Persyst .lay/.dat files (readme.md "LAY files ... Persyst EEG data"); sampling rate 4096 Hz in every file except the scalp-only UMHS0023 day-06 file (292.571 Hz), from the .lay headers.

**Reference scheme.** Not stated (n/a).

**Electrode types.** UMHS0018 four 10-contact depths (A-D); UMHS0019 subdural grids PR 5x7, PT 2x5, LT 5x7, BT 4x5 and AT 1x6 strip; UMHS0022 five depths (LA/LB/LC hippocampal head/body/tail, LD frontal, LE parietal); UMHS0023 LT and LAT grids, LH, PV, LS depths; UMHS0028 grids FO/FA, PT, BT (2x5), strips AT, AP, MT (1x6), depth AD (1-6) (LTM.docx and electrode-placement.docx).

**Localisation method.** Text descriptions only (LTM.docx electrode keys, electrode-placement.docx channel ranges; a UMHS0028 placement drawing "not anatomically precise"); images_corrected_RV.pptx (UMHS0018) (imaging with the resected volume) is not redistributed (see De-identification). SOZ and resected-volume channel indices are given per patient in readme.md / clinHdr.txt.

## Ethics

Human intracranial + scalp EEG (epilepsy surgery monitoring, University of Michigan). Ethics approval (verbatim from Gliske et al. 2018 Nature Communications doi:10.1038/s41467-018-04549-2, Methods): "All data were acquired with approval of local IRB and all patients consented/assented to share their deidentified data."

## Events after the end of the data (fixed 17 Oct 2026)

Some Persyst comment lists run past the end of the signal file. For sub-UMHS0023 ses-0001 day02 the source `.dat` on Pennsieve holds 22,662.0 s of data (17,079,533,568 B = 92 channels x 2 B x 4096 Hz x 22,662 s) while its `.lay` comments run to 39,158.956 s ('Stop Recording'), so the rest of that day's recording is not in the source. Events that start after the end of the data were removed from events.tsv (they cannot be placed in the signal); the complete comment lists were in the source `.lay` file, which is not part of this release.

- `sub-UMHS0023_ses-0001_task-ltm_acq-day02_events.tsv`: 452 events removed (onsets up to 39158.956 s; data end 22662.0 s), 0 durations trimmed

## Sleep scores and file times (Oct 2026)
The source sleep scores (`sourcedata/sub-*/pennsieve-*/files/UMHS-xxxx-sleep-scores.mat`, fields `time`, `stage`,
`stageCode`) do not state the origin of `time`. To place a score in a recording, use the `scans.tsv` column
`sleep_score_axis_start_min`: it gives the start of each file on the time axis of the sleep scores (minutes), so a score at
`time` t lies t - sleep_score_axis_start_min minutes into that file (if within its duration). Do not derive or cross-check
this from `acq_time`: since version 1.0.3 every acq_time is YYYY-MM-01T00:00:00, without a time of day, and the private
acquisition times are not restored here.
How the column was made (Oct 2026, from the acquisition times before they were coarsened): with minutes counted as
monitoring_day x 1440 + time of day of the file start, the first sleep score of every patient falls on a file start to the second:
- UMHS0018: 424 scores, time 1970.42-6380.97; first score at the start of `UMHS-0018-0001.day-01.dat` (axis 1970.42, difference 0 s)
- UMHS0019: 1187 scores, time 3300.43-12505.21; first score at the start of `UMHS-0019-0002.day-02.dat` (axis 3300.43, difference 0 s)
- UMHS0022: 733 scores, time 1911.08-12489.72; first score at the start of `UMHS-0022-0001.day-01.dat` (axis 1911.08, difference 0 s)
- UMHS0023: 2002 scores, time 2068.73-12487.20; first score at the start of `UMHS-0023-0001.day-01.dat` (axis 2068.73, difference 0 s)
So `time` is consistent with minutes from 00:00 of the day before monitoring day 1. This mapping is inferred from the matches
above, not stated by the source; the four values above were rechecked against the current `scans.tsv` (version 1.0.4) and agree.
UMHS0028 has no sleep-score file, so its files have `sleep_score_axis_start_min` = n/a.
When to use which: `sleep_score_axis_start_min` for the sleep scores (UMHS0018, UMHS0019, UMHS0022, UMHS0023); the upstream
`MinutesFromStart*.mat` offsets below for the time between the files of one patient, including UMHS0028, which has no sleep scores.

The source also gives `MinutesFromStart*.mat` (readme: "the duration (minutes) from the first EEG sample of the patient to the
first EEG sample taken in each session"), one value per file in file order, from the first file of the list:
- UMHS0019 `MinutesFromStart.mat`: 0, 1345.57, 2785.53, 4225.55, 5665.5, 6688.13, 7105.48, 8545.55, 9985.82
- UMHS0022 `MinutesFromStartDays4-6.mat`: 0, 1440, 1656.17, 2879.98
- UMHS0023 `MinutesFromStartFiles2b-8.mat`: 0, 786.68, 2226.63, 3666.62, 4435.4, 5106.63, 6522.63, 6546.82, 7986.68
- UMHS0028 `MinutesFromStart.mat`: 0, 545.11, 1985.21, 2276.08, 3425.22, 4865.17
They agree with the differences between the file starts used for `sleep_score_axis_start_min` to within about 20 min (UMHS0019 is offset by 19.2 min
throughout; UMHS0022 covers days 4-6 and UMHS0023 files 2b-8 only, as their names say). UMHS-0023-0003.day-07.dat (no `.lay`,
not converted and not included, see sourcedata above) is the 7th entry of MinutesFromStartFiles2b-8.mat: it starts 6522.63 min after UMHS-0023-0002.day-02,
24 min before UMHS-0023-0004.day-07.

## sub-UMHS0023 ses-0005 day08 (Oct 2026)
This file names its 148 signal channels C1..C148 (plus `Event`); the source gives no mapping to electrodes, so they stay MISC.
Measured in 10-s windows over the whole file (14.7 h, Voyager Job, `code/day08_nm000444.py`): the
channels carry physiological signal only in 0-420 s (10-s windows in which the
channels are not dominated by one common signal, median |r| over C1..C90 below 0.8, and the 90th-percentile channel SD is below
2000). After that come large transients up to about 1700 s and then, for the rest of the file, one common-mode signal on all
channels (median |r| 0.95): no physiological signal, as from a disconnected amplifier. The Persyst comments of this file mark
"Breakout box disconnected." and "Breakout box reconnected." at 1498.7 s, next to a 424.8-s recording discontinuity. `events.tsv` now marks the rest as `no_physiological_signal`, and the
ieeg.json `RecordingNotes` says so. An external review found that C1..C90 follow the input order of the ses-0004 day08
montage; this is not stated by the source, so no names were changed.

## Citation and contact

William Stacey, Stephen Gliske (Stacey Lab, University of Michigan). "Michigan High Res EEG database" — five Pennsieve Discover source datasets: https://doi.org/10.26275/pmnr-f6br (255 v2), https://doi.org/10.26275/ngob-yc3c (358 v1), https://doi.org/10.26275/73j6-8nej (359 v1), https://doi.org/10.26275/s3jn-eo59 (360 v1), and https://doi.org/10.26275/jkbj-f3bn (361 v1). This deposit is a signal-identical BIDS conversion of those five releases.

## Conversion

- Converted from the five Pennsieve Discover Persyst `.lay`/`.dat` releases using `code/b3w9_umich_convert.py`: each BrainVision `.eeg` binary is byte-identical to its Persyst `.dat` file, with `.vhdr` calibration taken from `.lay` (`0.2 uV/bit`).
- De-identification and timing: all 45 `acq_time` values across 19 `scans.tsv` tables are coarsened to `YYYY-MM-01T00:00:00` (private acquisition times are not restored); sleep-score alignment uses `sleep_score_axis_start_min` in `scans.tsv` and inter-file timing uses `MinutesFromStart*.mat` (see Sleep scores and file times above).

## Licence and ethics status (2026-12-02)

- Licence recorded for this deposit: CC-BY-NC-SA-4.0, matching all five Pennsieve Discover source datasets (Creative Commons Attribution-NonCommercial-ShareAlike 4.0).
- Ethics approvals recorded in dataset_description.json: All data were acquired with approval of local IRB and all patients consented/assented to share their deidentified data.

## At a glance

- 5 participant(s); 19 session(s); 45 BrainVision recording(s) (44 iEEG, 1 scalp EEG); task(s): ltm (conversion is signal-identical; details in Conversion above).

## Source files not included in this release

The original upstream files that the BIDS conversion was made from (1 x .csv) are not part of this release; only the converted BIDS data are. The exact upstream source is cited in SourceDatasets and in the Source section above.
