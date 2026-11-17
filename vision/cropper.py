"""Multi-Batch Region-of-Interest (ROI) Cropper.

Splits a single wide overhead camera frame into:
- Batch B1 crop (Left tray)
- Batch B2 crop (Center tray)
- Batch B3 crop (Right tray)
- Reference gray card crop (Corner)
"""

from typing import Dict, Tuple, Optional
from PIL import Image


# Default normalized bounding boxes: (xmin, ymin, xmax, ymax) as fraction of frame dimensions [0.0 to 1.0]
DEFAULT_ROI_LAYOUT = {
    "B1": (0.05, 0.20, 0.35, 0.85),
    "B2": (0.35, 0.20, 0.65, 0.85),
    "B3": (0.65, 0.20, 0.95, 0.85),
    "REF": (0.82, 0.04, 0.96, 0.18),
}


class MultiBatchCropper:
    """Segments a composite overhead shot into per-batch crops."""

    def __init__(self, roi_layout: Optional[Dict[str, Tuple[float, float, float, float]]] = None):
        self.roi_layout = roi_layout or DEFAULT_ROI_LAYOUT

    def set_roi(self, key: str, xmin: float, ymin: float, xmax: float, ymax: float):
        """Update or calibrate bounding box coordinates for a batch."""
        self.roi_layout[key] = (
            max(0.0, min(1.0, xmin)),
            max(0.0, min(1.0, ymin)),
            max(0.0, min(1.0, xmax)),
            max(0.0, min(1.0, ymax)),
        )

    def crop_frame(self, image: Image.Image) -> Dict[str, Image.Image]:
        """Crop an input frame into individual batch sub-images based on configured layout."""
        width, height = image.size
        crops: Dict[str, Image.Image] = {}

        for key, (xmin, ymin, xmax, ymax) in self.roi_layout.items():
            left = int(xmin * width)
            top = int(ymin * height)
            right = int(xmax * width)
            bottom = int(ymax * height)

            # Ensure valid bounding box
            if right > left and bottom > top:
                crops[key] = image.crop((left, top, right, bottom))

        return crops
