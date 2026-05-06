# detection.py
import cv2
import numpy as np

GREEN_LOWER = np.array([35, 80, 80])
GREEN_UPPER = np.array([85, 255, 255])

GOLD_LOWER = np.array([0, 130, 130])
GOLD_UPPER = np.array([20, 200, 230])


def find_green_zones(img_bgr, min_gap=8, min_width=3):
    """
    Retourne une LISTE de (x_min, x_max) pour chaque zone verte distincte.

    min_gap: nb de colonnes non-vertes consécutives pour considérer
             qu'on est passé à une nouvelle zone
    min_width: largeur minimale d'une zone pour la garder (filtre le bruit)
    """
    hsv = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2HSV)
    mask = cv2.inRange(hsv, GREEN_LOWER, GREEN_UPPER)
    col_sums = mask.sum(axis=0)
    threshold = mask.shape[0] * 255 * 0.3

    is_green = col_sums > threshold  # array de booléens

    zones = []
    in_zone = False
    zone_start = 0
    gap_count = 0

    for x in range(len(is_green)):
        if is_green[x]:
            if not in_zone:
                zone_start = x
                in_zone = True
            gap_count = 0
        else:
            if in_zone:
                gap_count += 1
                if gap_count >= min_gap:
                    # Fin d'une zone
                    zone_end = x - gap_count
                    if zone_end - zone_start >= min_width:
                        zones.append((zone_start, zone_end))
                    in_zone = False

    # Si on termine encore dans une zone
    if in_zone:
        zone_end = len(is_green) - 1
        if zone_end - zone_start >= min_width:
            zones.append((zone_start, zone_end))

    return zones if zones else None


def find_anchor_by_gold(img_bgr):
    h, w = img_bgr.shape[:2]
    margin = int(h * 0.25)
    inner = img_bgr[margin:h - margin, :]

    hsv = cv2.cvtColor(inner, cv2.COLOR_BGR2HSV)
    gold_mask = cv2.inRange(hsv, GOLD_LOWER, GOLD_UPPER)

    col_sums = gold_mask.sum(axis=0)
    threshold = inner.shape[0] * 255 * 0.2
    gold_cols = np.where(col_sums > threshold)[0]

    if gold_cols.size == 0:
        return None
    return int(np.median(gold_cols))


class AnchorTracker:
    """
    Suit l'ancre dans le temps. Quand elle disparaît (= sur le vert),
    on retourne sa dernière position connue extrapolée.
    """

    def __init__(self):
        self.history = []  # liste de (timestamp, x)
        self.max_history = 5
        self.max_age = 0.6  # secondes avant d'oublier

    def update(self, anchor_x, timestamp):
        if anchor_x is not None:
            self.history.append((timestamp, anchor_x))
            if len(self.history) > self.max_history:
                self.history.pop(0)

    def predict(self, timestamp):
        """Estime la position actuelle même si l'ancre est invisible."""
        # Nettoie l'historique trop vieux
        self.history = [(t, x) for t, x in self.history
                        if timestamp - t < self.max_age]

        if len(self.history) == 0:
            return None
        if len(self.history) == 1:
            return self.history[0][1]

        # Calcule la vélocité depuis les 2 derniers points
        t1, x1 = self.history[-2]
        t2, x2 = self.history[-1]
        dt = t2 - t1
        if dt < 0.001:
            return x2
        velocity = (x2 - x1) / dt

        # Extrapole jusqu'à maintenant
        elapsed = timestamp - t2
        return int(x2 + velocity * elapsed)

    def is_visible(self):
        """L'ancre était-elle visible à la dernière frame ?"""
        return len(self.history) > 0 and self.history[-1][1] is not None