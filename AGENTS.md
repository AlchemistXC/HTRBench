# AGENTS.md — HTRBench (MATLAB) Autonomous Coding Rules

When working in this repository, you MUST strictly follow these engineering rules:

## 1. Authoritative Specification
- Always treat `DESIGN_SPEC.md` as the single source of truth for directory structure, class names, mathematical formulas, UI layout, and acceptance criteria.
- Maintain `PROGRESS.md` in the repository root as you execute milestones (mark items `[x]` only after implementing AND verifying them).

## 2. Hard MATLAB Engineering Constraints
- **NO `.mlapp` files**: Never generate or reference App Designer binary `.mlapp` files. All UI MUST be pure programmatic `.m` code using `uifigure`, `uigridlayout`, `uitabgroup`, `uiaxes`, `uitable`, and `images.roi.*`.
- **Headless Core Separation**: Files in `+model/`, `+vision/`, `+physics/`, and `+io/` MUST NOT instantiate `uifigure`, `uialert`, or `uiprogressdlg`. They must run cleanly in headless batch MATLAB.
- **Cross-Platform Path Safety**: Always use `fullfile` for file paths. Never hardcode Windows backslashes (`\`) or macOS absolute paths.
- **MATLAB Compatibility (R2026a)**:
  - Prefer `fitgeotform2d` over deprecated `fitgeotrans` when available, with a safe fallback helper if older API is encountered.
  - Never assume optional toolboxes (`Deep Learning Toolbox`, `Signal Processing Toolbox`) are installed; guard optional calls with `exist` / `license` checks and provide clean fallbacks or informative errors.
  - Avoid shadowing MATLAB built-in names (`length`, `size`, `mean`, `table`, `graph`, `line`, `alpha`, `beta`).
  - Keep all `.m` files UTF-8 encoded without BOM. Put MATLAB code comments and error identifiers in clean English; UI display labels may use concise Chinese with standard SI engineering symbols (e.g., `P_20 (W)`, `ROI (mm)`).

## 3. Mathematical & Algorithmic Integrity
- Do NOT estimate wire length by raw skeleton pixel count (`sum(SK(:))`). Always extract ordered graph chains and compute unbiased geometric arc length via polyline simplification (`reducepoly` with a pure-MATLAB Ramer-Douglas-Peucker fallback).
- Do NOT allocate ROI power purely by length ratio when branches or temperatures differ; always use the resistance-ratio formulation from `DESIGN_SPEC.md` Section 5.4.
- Always keep `Local Generated Electrical Heat (P_ROI)` explicitly separated from `Diffused Surface Heat (P_diffused)` and `Copper Plate Absorbed Heat (Q_Cu)` in code, UI labels, and CSV headers.

## 4. Verification Loop
- After finishing each milestone, inspect if `matlab` CLI is available in the shell environment:
  - If `matlab` is available: run `matlab -batch "run('tests/run_all_tests.m')"` and fix every failure or warning until 100% pass.
  - If `matlab` is NOT available in the sandbox environment: perform a thorough static audit of all `.m` files (check classdef/function end balancing, package import paths, undefined variables, callback signatures, edge-case guards, and formula consistency against `DESIGN_SPEC.md`) and explicitly note in your final report that runtime execution awaits local MATLAB testing.
- Never silently skip a test or weaken an assertion threshold (e.g., the `< 2%` synthetic wire length error tolerance) to make tests pass.