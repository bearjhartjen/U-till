# Board CI

What runs automatically for this repository on every push and pull request, and how to run the same checks yourself.

## Where it runs

The KiCad work runs on `cactuslab-u-till`, the self-hosted GitHub Actions runner on this laptop (service `github-runner-u-till.service`, label `cactuslab`, starts at boot). It has to run locally because `HARDWARE/Kicadfiles/u-till/sym-lib-table` and `fp-lib-table` point into `HARDWARE/Kicadfiles/u-till/libraries`, which `.gitignore` keeps out of the repo. `actions/checkout` deletes ignored files, so the workflow links that folder back from `~/Flamingo&Cactus/U-till/HARDWARE/Kicadfiles/u-till/libraries` before running ERC, DRC or the renderer.

A fork pull request never touches the laptop. Fork PRs run only the hosted `fork-check` job, which fails when a board edit arrives without new renders.

## What the workflow does

`.github/workflows/board-checks.yml`, job `board`:

1. **ERC** — `kicad-cli sch erc --severity-all --output reports/erc.rpt`. The schematic is clean today, so the baseline is **0** and any error fails the job.
2. **DRC** — `kicad-cli pcb drc --severity-all --refill-zones --output reports/drc.rpt`. U-till is mid-layout, so the baseline is **499** `; error` lines, all of them unconnected pads. The job fails only when either count rises; `--refill-zones` stops a stale zone fill from turning one real clearance into hundreds.
3. **Schematic PDF** — re-exported to `Build/Schematic_u-till.pdf` only when a `.kicad_sch` changed or the PDF is missing.
4. **3D renders** — `python3 tools/render_3d.py`. The top-view gate always runs (a clean checkout does not prove the committed pictures are current) and writes all three views only when the top view really changed. It then renders the 24 turntable frames and assembles the light/dark rotating GIFs the README shows. Every footprint has a 3D model; any missing model stops the render.
5. **Interactive BOM** — clones InteractiveHtmlBom at a pinned commit and regenerates `HARDWARE/Kicadfiles/u-till/BOM/u-till.html` headlessly, in place.

## Push vs pull request

- **Push to `master`**: the job commits the regenerated files itself as `github-actions[bot]` with `[skip ci]`, so the artifacts in the repo always match the board. That commit step runs even when ERC or DRC fails, so a red check cannot leave the published renders stale.
- **Pull request from a branch in this repo**: the job regenerates the same files and **fails** if they differ from what was committed, telling you to run the board checks locally and commit the result.
- **Fork pull request**: hosted file check only (security: fork code must not run on the laptop).

## The baselines

The baselines are **0 ERC**, **499 DRC error lines** (all unconnected pads) and **499 unconnected pads**. They describe the board as it stands while the layout is being placed and routed, not a finished design. CI catches regressions above those counts. When the layout improves, lower `ERC_BASELINE`, `DRC_BASELINE` and `UNCONNECTED_BASELINE` in `.github/workflows/board-checks.yml` and the three matching constants in `tools/ci_gate.py` to match. `tools/ci_gate.py` holds the same three values and its workflow check fails if they drift from the workflow env. The full reports are always uploaded, so the known items stay visible.

## Run the checks yourself

From the repository root:

```sh
mkdir -p reports
kicad-cli sch erc --severity-all --output reports/erc.rpt "HARDWARE/Kicadfiles/u-till/u-till.kicad_sch"
kicad-cli pcb drc --severity-all --refill-zones --output reports/drc.rpt "HARDWARE/Kicadfiles/u-till/u-till.kicad_pcb"
python3 tools/render_3d.py            # always checks the top view; writes only if it changed
python3 tools/ci_gate.py              # ERC/DRC baselines plus workflow structure checks
```

Interactive BOM:

```sh
git init -q /tmp/ibom
git -C /tmp/ibom fetch -q --depth 1 https://github.com/openscopeproject/InteractiveHtmlBom.git 363d5df487cb7d9ed34d2e4b3288683835f00dce
git -C /tmp/ibom checkout -q FETCH_HEAD
INTERACTIVE_HTML_BOM_NO_DISPLAY=1 python3 /tmp/ibom/InteractiveHtmlBom/generate_interactive_bom.py \
  --no-browser --dest-dir BOM --name-format u-till "HARDWARE/Kicadfiles/u-till/u-till.kicad_pcb"
```

The ERC and DRC reports land in `reports/`, which is git-ignored, and CI uploads them as a `board-reports` artifact.

## If the laptop is rebuilt

Settings → Actions → Runners → New self-hosted runner on this repository gives you the token and download. Configure it unattended with `--labels cactuslab`, then start it as a systemd user service pointing at `bin/runsvc.sh`. Keep the label `cactuslab`; the workflow selects runners by label.
