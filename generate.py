"""
generate.py - Keep LibreLane busy making U-Net training data until you stop it.

Each run takes a design from designs/, gives it random parameters (sweep.py),
runs the LibreLane Classic flow up to detailed routing with the two EDABench
heatmap steps added, and keeps only 4 PNGs:

    dataset/<design>/run_XXXX/  pin.png  placement.png  rudy.png  routing.png

Maps bigger than 256x256 are saved at full size (map_size in runs.csv).
pin, placement and rudy come from right after global routing (the inputs),
routing is the routing congestion just before detailed routing (the label,
identical to the one after it).
Everything else is deleted. The parameters of every run go in dataset/runs.csv.

It always picks the design with the fewest runs, so the dataset stays
balanced. A failed run keeps its log and config in failed/<design>/run_XXXX/.
Stop it with Ctrl-C; running it again carries on where it left off.

Usage (inside nix-shell):
    python3 generate.py                      # 4 runs at a time, forever
    python3 generate.py --jobs 2             # 2 at a time
    python3 generate.py --runs 500           # stop when every design has 500
    python3 generate.py --designs aemb ecg   # only these designs
    python3 generate.py --split 1/2          # first machine (2/2 on the second)
"""

import argparse
import csv
import json
import os
import random
import shutil
import signal
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

from heatmap import save_png
from sweep import sweep_parameter_variations

REPO: Path = Path(__file__).resolve().parent
DESIGNS: Path = REPO / "designs"
DATASET: Path = REPO / "dataset"
FAILED: Path = REPO / "failed"
WORK: Path = REPO / "work"

# The two EDABench steps: the inputs right after global routing, the label
# after the post-global-routing repairs, just before detailed routing.
# The Routing heatmap is drawn from the global routing data, so it comes out
# exactly the same after detailed routing (checked, byte for byte), and
# detailed routing of a big congested design can take many hours. The flow
# stops at the label.
META: dict[str, Any] = {
    "flow": "Classic",
    "substituting_steps": {
        "+OpenROAD.GlobalRouting": "OpenROAD.ExportCongestionMap",
        "-OpenROAD.DetailedRouting": "OpenROAD.ExportGroundTruth",
    },
}
LAST_STEP: str = "OpenROAD.ExportGroundTruth"

# .map file written by the TCL scripts -> PNG we keep
MAPS: dict[str, str] = {
    "pin.map": "pin.png",
    "placement.map": "placement.png",
    "rudy.map": "rudy.png",
    "routing_gt.map": "routing.png",
}
CSV_COLUMNS: list[str] = ["design", "run", "CLOCK_PERIOD", "FP_CORE_UTIL", "PL_TARGET_DENSITY_PCT",
                          "MAX_FANOUT_CONSTRAINT", "SYNTH_STRATEGY", "SYNTH_ABC_BUFFERING", "map_size", "minutes"]

# A design that fails this many runs in a row is left out until the next restart
MAX_FAILS_IN_A_ROW: int = 3


class Job:
    """One LibreLane run in progress."""

    def __init__(self, design: str, run: str, config: dict[str, Any], timeout_hours: float):
        self.design = design
        self.run = run
        self.config = config
        self.work = WORK / f"{design}__{run}"
        self.start = time.time()
        self.deadline = self.start + timeout_hours * 3600

        shutil.rmtree(self.work, ignore_errors=True)
        self.work.mkdir(parents=True)
        (self.work / "config.json").write_text(json.dumps(config, indent=2))

        # Run from the job's own folder so the .map files of parallel runs
        # don't mix. PYTHONPATH lets LibreLane find the plugin.
        env = dict(os.environ)
        env["PYTHONPATH"] = str(REPO) + os.pathsep + env.get("PYTHONPATH", "")
        env["QT_QPA_PLATFORM"] = "offscreen"   # the heatmap dump uses the OpenROAD GUI
        cmd = [sys.executable, "-m", "librelane", "--run-tag", "run", "--to", LAST_STEP, "config.json"]
        self.log = open(self.work / "librelane.log", "w")
        self.proc = subprocess.Popen(cmd, cwd=self.work, env=env, stdout=self.log,
                                     stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                                     start_new_session=True)

    def kill(self) -> None:
        try:
            os.killpg(self.proc.pid, signal.SIGKILL)   # LibreLane and its OpenROAD/Yosys children
        except ProcessLookupError:
            pass
        self.proc.wait()
        self.log.close()

    def finish(self) -> bool:
        """Save the PNGs (or the log if it failed) and delete the run folder."""
        self.log.close()
        ok = self.proc.returncode == 0 and all((self.work / m).exists() for m in MAPS)
        out = DATASET / self.design / self.run
        if ok:
            try:
                out.mkdir(parents=True, exist_ok=True)
                for m, png in MAPS.items():
                    width, height = save_png(self.work / m, out / png)
                self.map_size = f"{width}x{height}"
            except Exception as e:
                print(f"  {self.design}/{self.run}: could not make PNGs: {e}", flush=True)
                shutil.rmtree(out, ignore_errors=True)
                ok = False

        if ok:
            write_csv_row(self)
        else:
            keep = FAILED / self.design / self.run
            keep.mkdir(parents=True, exist_ok=True)
            for name in ("config.json", "librelane.log"):
                if (self.work / name).exists():
                    shutil.copy(self.work / name, keep / name)
        shutil.rmtree(self.work, ignore_errors=True)
        return ok


def write_csv_row(job: Job) -> None:
    csv_file = DATASET / "runs.csv"
    new = not csv_file.exists()
    with open(csv_file, "a", newline="") as f:
        writer = csv.writer(f)
        if new:
            writer.writerow(CSV_COLUMNS)
        row = [job.design, job.run] + [job.config.get(c) for c in CSV_COLUMNS[2:-2]] + [job.map_size]
        writer.writerow(row + [round((time.time() - job.start) / 60, 1)])


def run_numbers(folder: Path) -> list[int]:
    if not folder.exists():
        return []
    return [int(p.name[4:]) for p in folder.glob("run_*") if p.name[4:].isdigit()]


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate U-Net training heatmaps with LibreLane.")
    parser.add_argument("--jobs", type=int, default=4, help="LibreLane runs at the same time (default 4)")
    parser.add_argument("--runs", type=int, default=0, help="stop when every design has this many runs (default: never stop)")
    parser.add_argument("--designs", nargs="*", help="only use these designs (default: all in designs/)")
    parser.add_argument("--split", default="1/1",
                        help="for several machines: 1/2 on one machine and 2/2 on the other, each does its own half of the designs")
    parser.add_argument("--timeout", type=float, default=8, help="hours before a run is killed (default 8)")
    args = parser.parse_args()

    # `kill` / `pkill -f generate.py` stops it the same way Ctrl-C does
    signal.signal(signal.SIGTERM, signal.default_int_handler)

    designs: list[str] = args.designs or sorted(p.parent.name for p in DESIGNS.glob("*/config.json"))
    # --split 1/2 takes designs 1, 3, 5, ... and 2/2 takes 2, 4, 6, ...
    part, parts = (int(n) for n in args.split.split("/"))
    designs = designs[part - 1::parts]
    done: dict[str, int] = {d: len(run_numbers(DATASET / d)) for d in designs}
    next_run: dict[str, int] = {d: max(run_numbers(DATASET / d) + run_numbers(FAILED / d), default=0) + 1
                                for d in designs}
    fails_in_a_row: dict[str, int] = {d: 0 for d in designs}
    jobs: list[Job] = []

    # Leftovers from a run that was killed
    shutil.rmtree(WORK, ignore_errors=True)
    print(f"{len(designs)} designs, {sum(done.values())} runs already in dataset/, "
          f"{args.jobs} at a time. Ctrl-C to stop.", flush=True)

    try:
        while True:
            # Check on the running jobs
            for job in list(jobs):
                if job.proc.poll() is None and time.time() > job.deadline:
                    job.kill()
                    print(f"  {job.design}/{job.run}: timed out", flush=True)
                if job.proc.poll() is None:
                    continue
                jobs.remove(job)
                minutes = (time.time() - job.start) / 60
                if job.finish():
                    done[job.design] += 1
                    fails_in_a_row[job.design] = 0
                    print(f"{job.design}/{job.run}: done in {minutes:.0f} min "
                          f"({sum(done.values())} in dataset)", flush=True)
                else:
                    fails_in_a_row[job.design] += 1
                    print(f"{job.design}/{job.run}: FAILED after {minutes:.0f} min, "
                          f"see failed/{job.design}/{job.run}/librelane.log", flush=True)
                    if fails_in_a_row[job.design] == MAX_FAILS_IN_A_ROW:
                        print(f"  {job.design} failed {MAX_FAILS_IN_A_ROW} times in a row, "
                              f"leaving it out until the next restart", flush=True)

            # Start new jobs: the design with the fewest runs (counting running ones) goes first
            running = [j.design for j in jobs]
            usable = [d for d in designs if fails_in_a_row[d] < MAX_FAILS_IN_A_ROW
                      and (args.runs == 0 or done[d] + running.count(d) < args.runs)]
            while len(jobs) < args.jobs and usable:
                fewest = min(done[d] + running.count(d) for d in usable)
                design = random.choice([d for d in usable if done[d] + running.count(d) == fewest])
                run = f"run_{next_run[design]:04d}"
                next_run[design] += 1
                base = json.loads((DESIGNS / design / "config.json").read_text())
                config = sweep_parameter_variations(base, DESIGNS / design)
                config["meta"] = META
                jobs.append(Job(design, run, config, args.timeout))
                running.append(design)
                print(f"started {design}/{run}", flush=True)
                if args.runs and done[design] + running.count(design) >= args.runs:
                    usable.remove(design)

            if not jobs:
                print(f"Finished: {sum(done.values())} runs in dataset/", flush=True)
                break
            time.sleep(10)

    except KeyboardInterrupt:
        print("\nStopping, killing the running jobs...", flush=True)
        for job in jobs:
            job.kill()
        shutil.rmtree(WORK, ignore_errors=True)
        print(f"Stopped. {sum(done.values())} runs in dataset/. Run it again to carry on.")


if __name__ == "__main__":
    main()
