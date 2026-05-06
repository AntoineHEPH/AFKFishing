# color_picker.py
import cv2
import numpy as np

img = cv2.imread("assets/anchor.png")  # un screenshot où l'ancre est visible
hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)

def on_click(event, x, y, flags, param):
    if event == cv2.EVENT_LBUTTONDOWN:
        h, s, v = hsv[y, x]
        print(f"Pixel ({x},{y}): HSV = ({h}, {s}, {v})")

cv2.namedWindow("pick")
cv2.setMouseCallback("pick", on_click)
cv2.imshow("pick", img)
cv2.waitKey(0)