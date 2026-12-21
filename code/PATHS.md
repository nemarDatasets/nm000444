# Paths in `code/`

The conversion scripts were run on Voyager (SDSC) inside Kubernetes Jobs. The machine-specific absolute paths in them were
replaced by placeholders on 2026-12-21 (NEMAR admin edit; earlier, on 2026-11-26, the tool directory was written as
`$HOME/bin`). To re-run a script, replace each placeholder with the location named in the last column.

| file | line | path as written | what it is / what to use |
|---|---|---|---|
| `code/jfb1030_day08_nm000444.sh` | 5 | `<WORK_ROOT>` | campaign root on Voyager (`$R`); replace with your own working directory |
| `code/jfb1030_day08_nm000444.sh` | 5 | `<JOB_DIR>` | job output directory (`$G`); any working directory works |
| `code/jfb1030_day08_nm000444.sh` | 7 | `$HOME/bin` | tool install directory on Voyager (binaries such as deno/bids-validator); use your own installation |
| `code/jfb1030_day08_nm000444.sh` | 7 | `$HOME/bin/bun/bin` | tool install directory on Voyager (binaries such as deno/bids-validator); use your own installation |
| `code/jfb1030_day08_nm000444.sh` | 8 | `<CLONE_DIR>` | scratch directory inside the Kubernetes Job (emptyDir) for the dataset clone; any temporary directory works |
