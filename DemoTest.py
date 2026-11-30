from time import monotonic

from PyUIManager import UIManager
from Py4GWCoreLib.FrameTree import Frame

baseline = None
capture_at = 0


def visible_frames():
    frames = {}
    for frame_id in UIManager.get_frame_array():
        frame = Frame.from_id(frame_id)
        if frame.is_usable:
            frames[frame_id] = (frame.path(), frame.rect)
    return frames


def update():
    global baseline, capture_at
    if baseline is None:
        baseline = visible_frames()
        capture_at = monotonic() + 12
        print("Baseline captured. Click Enter Mission now.")
    elif capture_at and monotonic() >= capture_at:
        capture_at = 0
        current = visible_frames()
        for frame_id, details in current.items():
            if baseline.get(frame_id) != details:
                path, bounds = details
                print(f"New frame {frame_id} path={path!r} bounds={bounds}")