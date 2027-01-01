# Lazy Dataset Generator

Start it, leave it running for days, come back to a big dataset of routing
congestion heatmaps for training a U-Net.

It runs the LibreLane Classic flow on open source Verilog designs from
[freecores](https://github.com/freecores), 4 at a time, each run with random
parameters. From every run it keeps only 4 images, 256x256 (bigger for the
big designs, see [Maps bigger than 256x256](#maps-bigger-than-256x256)):

```
dataset/<design>/run_0001/
    pin.png         pin density              (after global routing)
    placement.png   placement density        (after global routing)
    rudy.png        RUDY wire estimate       (after global routing)
    routing.png     routing congestion       (after the routing repairs, the label)
```

The heatmaps come from the two TCL scripts of
[EDABench](https://github.com/wuhanstudio/EDABench) (`librelane_plugin_ml/`,
copied unchanged). Everything else a run makes is deleted, so the disk
doesn't fill up. The parameters of each run are saved in `dataset/runs.csv`.

## Install

You only need [Nix](https://nixos.org/download/). No Docker, no pip.

```bash
# 1. Install Nix (skip if you have it)
curl -sSfL https://artifacts.nixos.org/nix-installer | sh -s -- install

# 2. Use the FOSSi binary cache so OpenROAD/Yosys are downloaded, not compiled
#    (add these lines to /etc/nix/nix.conf, then restart the nix daemon)
extra-substituters = https://nix-cache.fossi-foundation.org
extra-trusted-public-keys = nix-cache.fossi-foundation.org:3+K59iFwXqKsL7BNu6Guy0v+uTlwsxYQxjspXzqLYQs=
extra-experimental-features = nix-command flakes

# 3. Clone
git clone https://github.com/Chief375/lazy-dataset-generator.git
cd lazy-dataset-generator
```

The first `nix-shell` downloads LibreLane 3.0.9 and its tools (a few GB, once).
A warning about `nixpkgs` not being in the search path is harmless.

## Run

```bash
nix-shell --run "python3 generate.py"
```

That runs 4 jobs at a time until you press Ctrl-C. To leave it running after
you log out:

```bash
nohup nix-shell --run "python3 generate.py" > generate.log 2>&1 &
tail -f generate.log      # watch it
pkill -f generate.py      # stop it
```

Stopping and starting again carries on where it left off.

Options:

| Option | Default | |
|---|---|---|
| `--jobs N` | 4 | LibreLane runs at the same time. Each big design can use a few GB of RAM: use 2 on a 16 GB machine |
| `--runs N` | never stop | Stop when every design has N runs |
| `--designs a b c` | all | Only use these designs |
| `--split 1/2` | | For several machines, see below |
| `--timeout H` | 8 | Hours before a run is killed |

It always picks the design with the fewest runs so far, so every design gets
about the same number of samples. A failed run keeps its log and config in
`failed/<design>/run_XXXX/`; a design that fails 3 times in a row is left out
until the next restart.

## Two (or more) workstations

Each machine takes its own half of the designs (both halves have about the
same total size), so nothing is done twice:

```bash
nohup nix-shell --run "python3 generate.py --split 1/2" > generate.log 2>&1 &   # workstation 1
nohup nix-shell --run "python3 generate.py --split 2/2" > generate.log 2>&1 &   # workstation 2
```

When you're done, copy the `dataset/` folders together (e.g. `rsync -a
ws2:lazy-dataset-generator/dataset/ dataset/`) and join the two `runs.csv`
files. The design folders don't overlap so nothing clashes. `--split 1/3`,
`2/3`, `3/3` works for three machines.

## What each run varies

Same ranges as the EDABench sweep script (`sweep.py`):

| Setting | Range |
|---|---|
| `FP_CORE_UTIL` (die size, relative) | 20 – 55 % (wb_conmax 20 – 22 %, it has 2546 IO pins) |
| `CLOCK_PERIOD` | 20 – 50 ns |
| `PL_TARGET_DENSITY_PCT` | 35 – 85 %, always at least core util + 10 |
| `MAX_FANOUT_CONSTRAINT` | 4 – 16 |
| `SYNTH_STRATEGY` | AREA 0–3, DELAY 0–4 (designs with one in their config.json keep it) |
| `SYNTH_ABC_BUFFERING` | 0 or 1 |

`GRT_ALLOW_CONGESTION` is always on: congested runs are the ones the U-Net
needs most, so LibreLane doesn't stop when global routing finds congestion.
`GRT_OVERFLOW_ITERS` is 10 (LibreLane's default is 50): with congestion
allowed, global routing keeps trying to clear it, single threaded, and took
over 5 hours on the big designs. The label shows the congestion left after 10
rounds.
`RUN_ANTENNA_REPAIR` is always off: it sometimes crashes OpenROAD on congested
runs, and antennas don't matter for the heatmaps.
`RUN_POST_CTS_RESIZER_TIMING` is always off: it only adds hold buffers and
took over an hour on the big designs.

The flow stops just before detailed routing. The Routing heatmap is drawn
from the global routing data, so it is exactly the same after detailed routing
(checked byte for byte), while detailed routing of a big congested design can
take many hours. The steps after it (fill, parasitics, GDS, DRC, LVS) don't
change the heatmaps either.

## Designs

5 per freecores category, the biggest that pass LibreLane's lint and
synthesis checks, capped at about 150k cells so 4 runs fit in memory at once.
Some of the Verilog was fixed to pass LibreLane's Verilator lint and Yosys
synthesis (Xilinx primitives replaced with plain models, latches, implicit
nets, SystemVerilog keywords used as names, etc.). Each design is a
`config.json` plus its sources in `src/`.

\* = under 20k cells. bus, cpu and peripherals have no freecores design over
20k that passes, so those categories use the biggest ones that do.

| Category | Design | Top module | Cells after synthesis |
|---|---|---|---:|
| applications | sudoku | `sudoku_search` | 155,673 |
| applications | csa | `decrypt` | 47,242 |
| applications | edge | `Edge_Core` | 20,615 |
| applications | othellogame | `reversi` | 19,965 * |
| applications | pipelined_fixed_point_elementary_functions | `exp_pipelined` | 6,515 * |
| bus | wb_conmax | `wb_conmax_top` | 17,494 * |
| bus | pci | `pci_bridge32` | 10,175 * |
| bus | dma_axi | `dma_axi32` | 7,815 * |
| bus | dma_ahb | `dma_ahb32` | 7,733 * |
| bus | wb_dma | `wb_dma_top` | 1,947 * |
| codecs | nova | `nova` | 128,092 |
| codecs | viterb_encoder_and_decoder | `viterbi_tx_rx` | 101,319 |
| codecs | djpeg | `jpeg_decode` | 73,512 |
| codecs | reed_solomon_codec_generator | `RsDecodeTop` | 38,948 |
| codecs | seqalign | `sw_gen_affine` | 29,603 |
| comms | xge_mac | `xge_mac` | 67,649 |
| comms | ethmac10g | `rxReceiveEngine` | 34,439 |
| comms | ethmac | `ethmac` | 32,059 |
| comms | spimaster | `spiMaster` | 24,595 |
| comms | usbhostslave | `usbHostSlaveAvalonWrap` | 22,335 |
| cpu | mips32r1 | `Processor` | 19,427 * |
| cpu | 8051 | `oc8051_top` | 11,659 * |
| cpu | k68 | `k68_soc` | 10,206 * |
| cpu | altor32 | `altor32_lite` | 7,319 * |
| cpu | mips789 | `mips_core` | 6,976 * |
| crypto | tiny_aes | `aes_192` | 111,573 |
| crypto | aes-128_pipelined_encryption | `Top_PipelinedCipher` | 97,727 |
| crypto | cryptosorter | `aes_pipelined_cipher_top` | 60,556 |
| crypto | des | `des3` | 37,205 |
| crypto | aes_highthroughput_lowarea | `aes_top_example` | 19,099 * |
| dsp | pipelined_fft_256 | `FFT256` | 129,697 |
| dsp | pipelined_fft_128 | `FFT128` | 110,814 |
| dsp | pipelined_fft_64 | `USFFT64_2B` | 55,663 |
| dsp | ecg | `point_scalar_mult` | 42,018 |
| dsp | double_fpu | `fpu` | 38,692 |
| memory | ram_wb | `ram_wb` | 80,766 |
| memory | sd_card_controller | `sdc_controller` | 9,945 * |
| memory | sdcard_mass_storage_controller | `sdc_controller` | 8,523 * |
| memory | generic_fifos | `generic_fifo_sc_a` | 6,273 * |
| memory | mem_ctrl | `mc_top` | 4,254 * |
| peripherals | dbg_interface | `dbg_top` | 5,264 * |
| peripherals | adv_debug_sys | `adbg_top` | 3,769 * |
| peripherals | gpio | `gpio_top` | 1,632 * |
| peripherals | rtc | `rtc_top` | 1,002 * |
| peripherals | ata | `atahost_top` | 949 * |
| soc | m1_core | `spartan3esk_top` | 114,892 |
| soc | aemb | `aeMB2_edk62` | 62,710 |
| soc | turbo8051 | `turbo8051` | 19,973 * |
| soc | warp | `warp` | 14,141 * |
| uncategorized | ha1588 | `ha1588_wb` | 18,392 * |
| uncategorized | Aquarius | `cpu` | 11,115 * |
| uncategorized | sxp | `sxp` | 11,048 * |
| uncategorized | xgate | `xgate_top` | 5,285 * |
| uncategorized | systemcmd5 | `md5` | 4,837 * |
| video | opb_vga_char_display_nodac | `user_logic` | 169,910 |
| video | alternascope | `TopLevel` | 121,871 |
| video | vga_lcd | `vga_enh_top` | 46,766 |
| video | video_systems | `jpeg_encoder` | 46,548 |
| video | macroblock_motion_detection | `motion_detection_top` | 45,705 |

## Maps bigger than 256x256

A map that fits is centred on a 256x256 canvas, like EDABench. A bigger one
is saved at its full size, so these designs can give PNGs bigger than 256x256.
The routing and RUDY maps are the biggest (one pixel = one 6.9 µm routing
cell; pin and placement use 10 µm pixels), and the die grows when
`FP_CORE_UTIL` is low. The size of every run's map is in the `map_size`
column of `dataset/runs.csv`.

| Design | Category | Cell area (mm²) | Routing map size (55% → 20% util) | Bigger than 256x256 |
|---|---|---:|---|---|
| opb_vga_char_display_nodac | video | 2.26 | 357 – 589 px | always |
| sudoku | applications | 2.14 | 348 – 574 px | always |
| pipelined_fft_256 | dsp | 1.90 | 329 – 542 px | always |
| alternascope | video | 1.76 | 316 – 521 px | always |
| m1_core | soc | 1.68 | 309 – 509 px | always |
| nova | codecs | 1.62 | 304 – 500 px | always |
| pipelined_fft_128 | dsp | 1.57 | 299 – 492 px | always |
| viterb_encoder_and_decoder | codecs | 1.44 | 286 – 472 px | always |
| ram_wb | memory | 1.32 | 274 – 451 px | always |
| tiny_aes | crypto | 1.14 | 256 – 421 px | when FP_CORE_UTIL < 55% |
| aes-128_pipelined_encryption | crypto | 1.13 | 255 – 420 px | when FP_CORE_UTIL < 55% |
| djpeg | codecs | 1.05 | 245 – 403 px | when FP_CORE_UTIL < 51% |
| xge_mac | comms | 0.97 | 237 – 389 px | when FP_CORE_UTIL < 47% |
| aemb | soc | 0.90 | 228 – 375 px | when FP_CORE_UTIL < 44% |
| pipelined_fft_64 | dsp | 0.78 | 213 – 349 px | when FP_CORE_UTIL < 38% |
| vga_lcd | video | 0.72 | 204 – 334 px | when FP_CORE_UTIL < 35% |
| macroblock_motion_detection | video | 0.63 | 191 – 313 px | when FP_CORE_UTIL < 31% |
| cryptosorter | crypto | 0.59 | 185 – 304 px | when FP_CORE_UTIL < 29% |
| ethmac10g | comms | 0.54 | 177 – 290 px | when FP_CORE_UTIL < 26% |
| reed_solomon_codec_generator | codecs | 0.53 | 176 – 288 px | when FP_CORE_UTIL < 26% |
| csa | applications | 0.52 | 175 – 287 px | when FP_CORE_UTIL < 26% |
| video_systems | video | 0.50 | 172 – 282 px | when FP_CORE_UTIL < 25% |
| des | crypto | 0.49 | 169 – 277 px | when FP_CORE_UTIL < 24% |
| ecg | dsp | 0.48 | 168 – 275 px | when FP_CORE_UTIL < 24% |
| ethmac | comms | 0.46 | 165 – 270 px | when FP_CORE_UTIL < 23% |
| double_fpu | dsp | 0.42 | 158 – 259 px | when FP_CORE_UTIL < 21% |

The sizes are estimates from the cell area after synthesis, checked against
the first runs (placement adds buffers, so dies are ~20% wider than the
synthesis area alone suggests). All the other designs always fit.

## Adding a design

Make `designs/<name>/config.json` (like the others: `DESIGN_NAME`,
`VERILOG_FILES` with `dir::` paths, `CLOCK_PORT`, `CLOCK_PERIOD`) and put the
sources next to it. The next start of `generate.py` picks it up.

## Files

```
shell.nix            LibreLane 3.0.9 from its Nix flake, plus numpy/pandas/matplotlib
generate.py          the runner
sweep.py             random parameters for one run
heatmap.py           .map -> PNG (from EDABench, maps bigger than 256x256 kept at full size)
librelane_plugin_ml/ the EDABench heatmap steps and TCL scripts
designs/             the Verilog designs
```
