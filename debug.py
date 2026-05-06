# debug.py
import mss
import cv2
import numpy as np
import json
import time
from detection import find_green_zones, find_anchor_by_gold, AnchorTracker

with open("region.json") as f:
    region = json.load(f)

print(f"Région: {region}")
print("Q pour quitter.")

tracker = AnchorTracker()

with mss.mss() as sct:
    while True:
        now = time.time()
        img = np.array(sct.grab(region))
        img_bgr = cv2.cvtColor(img, cv2.COLOR_BGRA2BGR)

        green_zones = find_green_zones(img_bgr)
        anchor_raw = find_anchor_by_gold(img_bgr)

        # Met à jour le tracker
        tracker.update(anchor_raw, now)
        anchor_predicted = tracker.predict(now)

        # Affichage
        display = img_bgr.copy()
        h = display.shape[0]

        # Dessine chaque zone verte séparément
        if green_zones:
            for idx, green in enumerate(green_zones):
                cv2.rectangle(display, (green[0], 0), (green[1], h - 1),
                              (0, 255, 0), 2)
                # Numérote les zones pour bien voir qu'elles sont séparées
                cv2.putText(display, str(idx + 1),
                            (green[0] + 2, h - 8),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.4,
                            (0, 255, 0), 1)

        # Ligne magenta pleine = détection directe de l'ancre
        if anchor_raw is not None:
            cv2.line(display, (anchor_raw, 0), (anchor_raw, h - 1),
                     (255, 0, 255), 2)
        # Ligne cyan en pointillé = position prédite (quand l'ancre est invisible)
        elif anchor_predicted is not None:
            for y in range(0, h, 4):
                cv2.line(display, (anchor_predicted, y),
                         (anchor_predicted, y + 2), (255, 255, 0), 2)

        # Statut : hit si l'ancre est dans une des zones vertes
        anchor_x = anchor_raw if anchor_raw is not None else anchor_predicted
        in_zone = False
        hit_zone_idx = -1
        if green_zones and anchor_x is not None:
            for idx, g in enumerate(green_zones):
                if g[0] <= anchor_x <= g[1]:
                    in_zone = True
                    hit_zone_idx = idx + 1
                    break

        # Bonus : ancre disparue pendant qu'on est sur une zone verte = hit
        invisible_on_green = False
        if (anchor_raw is None and anchor_predicted is not None
                and green_zones):
            for g in green_zones:
                if g[0] <= anchor_predicted <= g[1]:
                    invisible_on_green = True
                    break

        if in_zone:
            status = f"HIT zone {hit_zone_idx}!"
        elif invisible_on_green:
            status = "HIT (invisible)!"
        else:
            status = "wait"
        color = (0, 255, 0) if (in_zone or invisible_on_green) else (0, 255, 255)
        cv2.putText(display, status, (5, 20),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.6, color, 2)

        # Infos de debug
        zones_str = str(green_zones) if green_zones else "None"
        info = f"raw={anchor_raw} pred={anchor_predicted} zones={zones_str}"
        cv2.putText(display, info, (5, h - 5),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.4, (255, 255, 255), 1)

        display = cv2.resize(display, None, fx=2, fy=2,
                             interpolation=cv2.INTER_NEAREST)
        cv2.imshow("debug", display)

        if cv2.waitKey(1) & 0xFF == ord('q'):
            break

cv2.destroyAllWindows()