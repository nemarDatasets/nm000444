# sourcedata

Source documents of the five Pennsieve Discover datasets (University of Michigan) that this deposit was converted from:
datasets 255 (version 2), 358, 359, 360 and 361 (version 1), cited with their DOIs in the root README and in
`dataset_description.json` (SourceDatasets).

## What is included

`sourcedata/sub-<id>/pennsieve-<id>/` holds the scrubbed plain-text clinical documents, `chanHdr.txt` / `clinHdr.txt`, the sleep scores
(`*-sleep-scores.mat`: time, stage, stageCode, nonREMsleep), `MinutesFromStart*.mat`, the source MATLAB readers (`lay_hdr_read.m`,
`lay_data_read.m`, `inifile.m`), `readme.md`, `manifest.json` and `metadata/` of the release.
`enrichment_regions_by_subject.tsv` is the electrode-group table used for `electrodes.tsv`.

## What is not included

The native Persyst recordings of the release (the `.lay` header files, including the `Original_Lay_Files` of UMHS0028 and the `hfoMarkedLayFiles`
of UMHS0023, and the `.dat` signal files) are not part of this release (removed in version 1.0.7). Every converted `.dat` is byte-identical
to the BIDS `*_ieeg.eeg` / `*_eeg.eeg` file of the same recording; the `.lay` content that the BIDS files need (channel map, calibration, comments,
sample-time anchors) is carried by the `.vhdr`, `channels.tsv`, `events.tsv` and `scans.tsv` files. One source `.dat` (UMHS-0023-0003.day-07) has no
`.lay` in the source and was never converted; it is not included either. The exact source files remain available from the cited Pennsieve DOIs.
`sourcedata/SOURCE_FILES.tsv` lists the source files that are included and how each was handled; `sourcedata/SOURCEDATA_POINTERS.tsv` was
removed together with the `.dat` copies it described.

## Source files not included in this release

The original upstream files that the BIDS conversion was made from (1 x .csv) are not part of this release; only the converted BIDS data are. The exact upstream source is cited in SourceDatasets and in the Source section above.
