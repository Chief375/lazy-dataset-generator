"""
heatmap.py - Turn an OpenROAD .map file into a 256x256 PNG.

build_heatmap and infer_cell_size are copied from EDABench (utils/heatmap.py).
The only change is in save_png: a map bigger than 256x256 is saved at its
full size instead of raising an error (the big designs have big dies, see
the README for which ones).
"""

from pathlib import Path

import numpy as np
import pandas as pd
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

CANVAS_SIZE = 256


def infer_cell_size(df: pd.DataFrame) -> float:
    x_starts = np.sort(df["x0"].astype(float).unique())
    y_starts = np.sort(df["y0"].astype(float).unique())
    deltas = []

    if len(x_starts) > 1:
        deltas.extend(np.diff(x_starts))
    if len(y_starts) > 1:
        deltas.extend(np.diff(y_starts))

    positive_deltas = [delta for delta in deltas if delta > 0]
    if not positive_deltas:
        raise ValueError("Unable to infer cell size from map coordinates")

    return float(min(positive_deltas))


def build_heatmap(df: pd.DataFrame) -> np.ndarray:
    cell_size = infer_cell_size(df)

    width = int(np.ceil(df["x1"].astype(float).max() / cell_size))
    height = int(np.ceil(df["y1"].astype(float).max() / cell_size))

    heatmap = np.zeros((height, width), dtype=np.float32)

    for _, row in df.iterrows():
        x0 = int(round(float(row["x0"]) / cell_size))
        x1 = int(round(float(row["x1"]) / cell_size))
        y0 = int(round(float(row["y0"]) / cell_size))
        y1 = int(round(float(row["y1"]) / cell_size))

        heatmap[y0:y1, x0:x1] = float(row.iloc[-1])

    heatmap -= heatmap.min()
    max_value = heatmap.max()
    if max_value > 0:
        heatmap /= max_value

    return (heatmap * 255).astype(np.uint8)


def save_png(map_path: Path, png_path: Path) -> tuple[int, int]:
    """
    Centre the heatmap on a 256x256 canvas and save it with the plasma colour map.
    A map bigger than 256x256 is saved as it is. Returns the map's (width, height).
    """
    heatmap = build_heatmap(pd.read_csv(map_path))
    height, width = heatmap.shape

    if height > CANVAS_SIZE or width > CANVAS_SIZE:
        plt.imsave(png_path, heatmap, cmap="plasma", format="png")
        return width, height

    canvas = np.zeros((CANVAS_SIZE, CANVAS_SIZE), dtype=np.uint8)
    y_offset = (CANVAS_SIZE - heatmap.shape[0]) // 2
    x_offset = (CANVAS_SIZE - heatmap.shape[1]) // 2
    canvas[y_offset:y_offset + heatmap.shape[0], x_offset:x_offset + heatmap.shape[1]] = heatmap

    plt.imsave(png_path, canvas, cmap="plasma", format="png")
    return width, height
