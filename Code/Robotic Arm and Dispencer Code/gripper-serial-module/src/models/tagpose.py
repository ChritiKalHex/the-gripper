"""AprilTag (tag36h11) detection and pose with plain OpenCV. No Viam imports: unit-testable.

OpenCV is used instead of pupil-apriltags because it has ready-made Raspberry Pi (aarch64) wheels.
Camera axes everywhere: x = right in the image, y = DOWN in the image, z = forward.
"""

from typing import Dict

import cv2
import numpy as np

# Logitech C310 at 1280x720, from pi/calibration.py (c310_calibration.npz, reprojection error 0.74 px)
C310_K = ((1470.601, 0.0, 678.576), (0.0, 1471.284, 339.266), (0.0, 0.0, 1.0))
C310_DIST = (-0.0432827739, 1.63851070, -0.00282725945, -0.00106319709, -5.29092308)


class TagFinder:
    def __init__(self, tag_size_mm: float, k=C310_K, dist=C310_DIST):
        self.k = np.array(k, dtype=float)
        self.dist = np.array(dist, dtype=float)
        params = cv2.aruco.DetectorParameters()
        params.cornerRefinementMethod = cv2.aruco.CORNER_REFINE_SUBPIX
        family = cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_APRILTAG_36h11)
        self._detector = cv2.aruco.ArucoDetector(family, params)
        h = tag_size_mm / 2
        # OpenCV's corner order, written in the same tag frame that pupil-apriltags uses
        self._square = np.array([[h, h, 0], [-h, h, 0], [-h, -h, 0], [h, -h, 0]], dtype=float)

    def find(self, frame) -> Dict[int, dict]:
        """{tag id: {"corners": 4x2 px, "rvec", "tvec": tag center in camera axes, mm}}"""
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        corners, ids, _ = self._detector.detectMarkers(gray)
        out: Dict[int, dict] = {}
        if ids is None:
            return out
        for c, tag_id in zip(corners, np.asarray(ids).flatten()):
            px = c.reshape(4, 2).astype(float)
            ok, rvec, tvec = cv2.solvePnP(
                self._square, px, self.k, self.dist, flags=cv2.SOLVEPNP_IPPE
            )
            if ok:
                out[int(tag_id)] = {"corners": px, "rvec": rvec.flatten(), "tvec": tvec.flatten()}
        return out


def draw(frame, tags: Dict[int, dict]) -> None:
    for tag_id, t in tags.items():
        px = np.round(t["corners"]).astype(np.int32)
        cv2.polylines(frame, [px.reshape(-1, 1, 2)], True, (0, 255, 0), 3)
        label = f"ID {tag_id}  {np.linalg.norm(t['tvec']):.0f} mm"
        at = (int(px[:, 0].min()), max(25, int(px[:, 1].min()) - 10))
        cv2.putText(frame, label, at, cv2.FONT_HERSHEY_SIMPLEX, 0.9, (0, 255, 255), 2)
