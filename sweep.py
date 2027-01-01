"""
sweep.py - Make a random variation of a design's config.json.

Same ranges as the EDABench sweep script. Every run varies die size
(relative, via core utilisation), clock period, fanout, placement density,
synthesis strategy and buffering.
"""

import random
from pathlib import Path
from typing import Any

# Hard coded values for parameter values, same as EDABench
CLOCK_PERIOD: tuple[float, float] = (20.0, 50.0)
CORE_UTIL: tuple[float, float] = (20.0, 55.0)
DENSITY: tuple[float, float] = (35.0, 85.0)
FANOUT: tuple[int, int] = (4, 16)
# Designs with so many IO pins that a dense die is too small to fit them
MAX_CORE_UTIL: dict[str, float] = {"wb_conmax": 22.0}   # 2546 IO pins
STRATEGIES: list[str] = ["AREA 0", "AREA 1", "AREA 2", "AREA 3", "DELAY 0", "DELAY 1", "DELAY 2", "DELAY 3", "DELAY 4"]


def sweep_parameter_variations(base: dict[str, Any], design_dir: Path) -> dict[str, Any]:
    """
    Return a copy of a design's config with random parameter values.

    Args:
        base - the design's config.json, loaded
        design_dir - the design's folder, so the dir:: paths can be made absolute
                     (the run happens in a different folder)
    """
    config: dict[str, Any] = dict(base)

    # Point the source files at the design folder
    for key in ("VERILOG_FILES", "VERILOG_INCLUDE_DIRS"):
        if key in base:
            config[key] = [f.replace("dir::", f"{design_dir}/") for f in base[key]]

    # Die size: relative, so the die grows with the design
    config["FP_SIZING"] = "relative"
    config.pop("DIE_AREA", None)
    high: float = MAX_CORE_UTIL.get(design_dir.name, CORE_UTIL[1])
    config["FP_CORE_UTIL"] = round(random.uniform(CORE_UTIL[0], high), 1)

    config["CLOCK_PERIOD"] = round(random.uniform(*CLOCK_PERIOD), 1)
    config["MAX_FANOUT_CONSTRAINT"] = random.randint(*FANOUT)

    # If PL_TARGET_DENSITY is below core utilisation librelane fails, so density is always higher
    low: float = max(DENSITY[0], config["FP_CORE_UTIL"] + 10)
    config["PL_TARGET_DENSITY_PCT"] = round(random.uniform(low, DENSITY[1]), 1)

    # Some designs only synthesise with one strategy (ABC crashes on the others),
    # those have SYNTH_STRATEGY in their config.json and keep it
    if "SYNTH_STRATEGY" not in base:
        config["SYNTH_STRATEGY"] = random.choice(STRATEGIES)

    config["SYNTH_ABC_BUFFERING"] = random.choice([0, 1])

    # Congested runs are the ones the U-Net needs most, so don't let LibreLane
    # stop when global routing finds congestion
    config["GRT_ALLOW_CONGESTION"] = True
    # With congestion allowed, global routing keeps trying to clear it for up
    # to 50 rounds, single threaded: 5+ hours on the big designs. 10 rounds
    # keeps a run to a sensible time (the label then shows the congestion
    # left after 10 rounds instead of 50)
    config["GRT_OVERFLOW_ITERS"] = 10
    # Antenna repair reroutes nets after global routing and sometimes crashes
    # OpenROAD on congested runs (GRT-0183 heap underflow). Antennas don't
    # matter for the heatmaps.
    config["RUN_ANTENNA_REPAIR"] = False
    # Post-CTS timing repair only adds hold buffers, a small change to the
    # placement, and takes hours on the big designs
    config["RUN_POST_CTS_RESIZER_TIMING"] = False
    return config
