# evalrun-cli

Run prompt cases from an ini file against a local stub model and score the
replies with an exact-match scorer. Every run is stored in sqlite so scores
stay comparable across days.

```sh
python -m evalrun.cli cases.ini --scorer exact --db evalruns.sqlite3
```

Each section of `cases.ini` is one case with `prompt` and `expected` keys;
an optional `stub` key pins the reply the local stub returns.

Exit code is 0 when every case passes, 1 when at least one fails, and 2
when the case file cannot be read.
