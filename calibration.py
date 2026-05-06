# calibration.py
import mss
import cv2
import numpy as np
import json


def calibrate():
    """
    Affiche un crosshair sur l'écran, tu cliques sur le coin haut-gauche
    puis bas-droit de la barre de pêche.
    """
    print("Position-toi en jeu avec la barre visible, puis Alt-Tab.")
    print("Tu vas cliquer 2 fois : coin haut-gauche puis bas-droit de la barre.")
    input("Entrée pour capturer le screen complet...")

    with mss.mss() as sct:
        full = np.array(sct.grab(sct.monitors[1]))

    coords = []

    def on_click(event, x, y, flags, param):
        if event == cv2.EVENT_LBUTTONDOWN:
            coords.append((x, y))
            print(f"Point {len(coords)}: ({x}, {y})")

    cv2.namedWindow("calib", cv2.WINDOW_NORMAL)
    cv2.setMouseCallback("calib", on_click)
    cv2.imshow("calib", full)

    while len(coords) < 2:
        cv2.waitKey(50)
    cv2.destroyAllWindows()

    region = {
        "left": coords[0][0],
        "top": coords[0][1],
        "width": coords[1][0] - coords[0][0],
        "height": coords[1][1] - coords[0][1],
    }

    with open("region.json", "w") as f:
        json.dump(region, f)
    print(f"Région sauvegardée : {region}")


if __name__ == "__main__":
    calibrate()