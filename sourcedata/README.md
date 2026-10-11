# sourcedata

Original release files of the source dataset, as far as they can be redistributed.

## Release files stored under their release names (added 2026-10-11)

45 release files of Pennsieve datasets 255, 358, 359, 360 and 361 (University of Michigan) (https://discover.pennsieve.io/datasets/255) are listed under `sourcedata/sub-*/pennsieve-*/files/` with their release paths.
They take no extra storage: each is a git-annex pointer to the same content as the BIDS file named in
`sourcedata/SOURCEDATA_POINTERS.tsv`.

All 45 are byte for byte the released files. The Persyst `.dat` signal files are byte-identical to the BIDS `*_ieeg.eeg` files; only the name differs (the annex key keeps the `.eeg` extension).
