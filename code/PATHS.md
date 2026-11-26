# Absolute paths in `code/` (close-out, 3 Nov 2026)

The conversion scripts were run on Voyager (SDSC) inside Kubernetes Jobs and keep the paths of that environment. They are listed here instead of being edited, so the scripts stay exactly as run (one exception, 2026-11-26: the tool directory, previously a personal home path on Voyager, is now written as `$HOME/bin` in the script and in this table). To re-run a script, replace each path with the location named in the last column.

| file | line | path as written | what it is / what to use |
|---|---|---|---|
| `code/jfb1030_day08_nm000444.sh` | 5 | `/voyager/ceph/groups/sdp190/bpinto/ieeg-nemar-20261005` | campaign root on Voyager (`$R`/`W`); replace with your own working directory |
| `code/jfb1030_day08_nm000444.sh` | 5 | `/work/jfb1030/S5/work/G1/nm000444` | scratch directory inside the Kubernetes Job (emptyDir); any temporary directory works |
| `code/jfb1030_day08_nm000444.sh` | 7 | `$HOME/bin` | tool install directory on Voyager (binaries such as deno/bids-validator); use your own installation |
| `code/jfb1030_day08_nm000444.sh` | 7 | `$HOME/bin/bun/bin` | tool install directory on Voyager (binaries such as deno/bids-validator); use your own installation |
| `code/jfb1030_day08_nm000444.sh` | 8 | `/work/c` | scratch directory inside the Kubernetes Job (emptyDir); any temporary directory works |
