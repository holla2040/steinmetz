# Reproducing Fusion Electronics API problems for Autodesk

Use this when filing or answering a Fusion Insider problem report. A report should come with what
Autodesk needs to see the problem themselves: the library or design it happened in, the exact
script, and a log of what the call returned and what it changed.

## Rules

- **Test on a copy, never on a working library.** Copy the library in the hub (the Data Panel, or
  `DataFile.copy(folder)` from a script), rename the copy, and open only the copy. Close the working
  library first, so no script can reach it.
- **One call per run, from a known state.** `run_repro.py reset` closes the copy without saving and
  reopens it, so every run starts from the same saved version.
- **Report what happened, not what we remember.** If a claim doesn't reproduce, say so in the reply.
  Count the tries: "once in 16" is a finding; "it deletes the wrong item" without the count is not.
- **Save everything before a test that may crash** (REMOVE of a 3D model, large reads). If Fusion
  crashes, send the crash report with the PR number in its description.

## Files

| File | What it is |
|---|---|
| `lib_api_repro.py` | A plain Fusion script (Utilities > Scripts and Add-Ins). Set `LIB_NAME`, `TEST`, `TARGET` at the top and run. It snapshots the whole library, makes one API call, snapshots again, and writes before, call, return value, expected change and actual change to `~/fusion_lib_repro/<time>-<test>.json`. Nothing is saved. |
| `run_repro.py` | Runs the same file through steinmetz's bridge, one test at a time, and resets the copy between tests. |

Tests: `deviceset` (`DeviceSet.deleteMe()`), `device` (`Device.deleteMe()`), `package3d`
(`Package3d.deleteMe()`), `rect` (`Rectangle.deleteMe()` on a footprint rectangle), `pins`
(`Device.contactsOfPin()` over the whole library, timed, with a progress file written after every
device so a freeze shows where it stopped).

```
python scripts/insider_repro/run_repro.py --lib COPY --file-id URN reset
python scripts/insider_repro/run_repro.py --lib COPY deviceset CONN-ZIERICK1286
python scripts/insider_repro/run_repro.py --lib COPY device C -0201
python scripts/insider_repro/run_repro.py --lib COPY pins 0
```

## What to attach to the report

1. The library: the copy, exported from Fusion, or shared from the hub.
2. `lib_api_repro.py` and the JSON logs of every run, failed and correct ones.
3. A short results table: claim, tries, outcome, log file.
4. Fusion's diagnostic logs from the session (Help > Support and Diagnostics > Diagnostic Log Files).
5. For a crash: the crash report sent from Autodesk's own dialog, with the PR number in it.
