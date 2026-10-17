# Michigan High Res EEG (UMHS0018, UMHS0019, UMHS0022, UMHS0023, UMHS0028)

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

**Task / paradigm.** Multi-day clinical long-term video-EEG monitoring (scalp + intracranial) for pre-surgical evaluation, with sleep staging (UMHS-xxxx-sleep-scores.mat) (readme.md Overview of each dataset; LTM.docx reports). UMHS0018: 4 days sEEG (readme) / 8-day report; UMHS0019: 7 days scalp + 8 days intracranial; UMHS0022: 8 days scalp + sEEG; UMHS0023: 8 days; UMHS0028: 5 days (readme) / 9-day report.

**Recording system.** Persyst .lay/.dat files (readme.md "LAY files ... Persyst EEG data"); sampling rate 4096 Hz in every file except the scalp-only UMHS0023 day-06 file (292.571 Hz), from the .lay headers.

**Reference scheme.** Not stated (n/a).

**Electrode types.** UMHS0018 four 10-contact depths (A-D); UMHS0019 subdural grids PR 5x7, PT 2x5, LT 5x7, BT 4x5 and AT 1x6 strip; UMHS0022 five depths (LA/LB/LC hippocampal head/body/tail, LD frontal, LE parietal); UMHS0023 LT and LAT grids, LH, PV, LS depths; UMHS0028 grids FO/FA, PT, BT (2x5), strips AT, AP, MT (1x6), depth AD (1-6) (LTM.docx and electrode-placement.docx).

**Localisation method.** Text descriptions only (LTM.docx electrode keys, electrode-placement.docx channel ranges; a UMHS0028 placement drawing "not anatomically precise"); images_corrected_RV.pptx (UMHS0018) (imaging with the resected volume) is not redistributed (see De-identification). SOZ and resected-volume channel indices are given per patient in readme.md / clinHdr.txt.

## Ethics

Human intracranial + scalp EEG (epilepsy surgery monitoring, University of Michigan). Ethics approval (verbatim from Gliske et al. 2018 Nature Communications doi:10.1038/s41467-018-04549-2, Methods): "All data were acquired with approval of local IRB and all patients consented/assented to share their deidentified data."

## Events after the end of the data (fixed 17 Oct 2026)

Some Persyst comment lists run past the end of the signal file. For sub-UMHS0023 ses-0001 day02 the source `.dat` on Pennsieve holds 22,662.0 s of data (17,079,533,568 B = 92 channels x 2 B x 4096 Hz x 22,662 s) while its `.lay` comments run to 39,158.956 s ('Stop Recording'), so the rest of that day's recording is not in the source. Events that start after the end of the data were removed from events.tsv (they cannot be placed in the signal); the complete comment lists stay in `sourcedata/` (`.lay`).

- `sub-UMHS0023_ses-0001_task-ltm_acq-day02_events.tsv`: 452 events removed (onsets up to 39158.956 s; data end 22662.0 s), 0 durations trimmed
