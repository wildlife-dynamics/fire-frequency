"""Self-check for class breaks: pixi run python test_classify.py"""
import numpy as np

from fire_frequency import CLASSES, STYLES, classify

for kind, values, expected in [
    ("count", [1, 2, 3, 4, 10, 11, 30, 31, 47], [0, 1, 1, 2, 3, 4, 5, 6, 6]),
    ("years", [0.2, 1, 1.9, 2, 9.9, 15, 25.5], [0, 1, 1, 2, 3, 5, 6]),
]:
    edges, labels = CLASSES[kind]
    cmap = STYLES['light'][kind]
    assert len(labels) == len(edges) - 1
    data = np.array([values + [np.nan]], dtype=float)
    img, colors = classify(data, edges, cmap)
    px = np.array(img)[::4, ::4]  # undo the 4x upsample
    got = [colors.index("#%02x%02x%02x" % tuple(p[:3])) for p in px[0, :-1]]
    assert got == expected, (kind, got)
    assert px[0, -1, 3] == 0, "NaN must be transparent"

# 0 fires is stored in the GeoTIFF but drawn transparent, like no data
edges, _ = CLASSES["count"]
img, _ = classify(np.array([[0.0, 1.0]]), edges, STYLES["light"]["count"])
px = np.array(img)[::4, ::4]
assert px[0, 0, 3] == 0 and px[0, 1, 3] == 255, px[0, :, 3]
print("ok")
