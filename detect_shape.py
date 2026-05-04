# -*- coding: utf-8 -*-
"""detect_shape.py

Détection simple de formes (triangle, carré/rectangle, cercle, étoile) via contours OpenCV.
Quitter avec la touche 'q'.
"""

from __future__ import annotations

import math
import cv2
import numpy as np


def _find_contours(binary_img):
    """Compat OpenCV 3/4/5: renvoie (contours, hierarchy)."""
    result = cv2.findContours(binary_img, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    if len(result) == 2:
        contours, hierarchy = result
    else:
        _img, contours, hierarchy = result
    return contours, hierarchy


def detect_shape(contour) -> str:
    """Retourne le nom de la forme la plus probable pour un contour."""
    peri = cv2.arcLength(contour, True)
    if peri <= 0:
        return "Inconnu"

    approx = cv2.approxPolyDP(contour, 0.04 * peri, True)
    vertices = len(approx)

    # Triangle
    if vertices == 3:
        return "Triangle"

    # Carré / Rectangle
    if vertices == 4:
        x, y, w, h = cv2.boundingRect(approx)
        if h == 0:
            return "Rectangle"
        ratio = w / float(h)
        return "Carre" if 0.95 <= ratio <= 1.05 else "Rectangle"

    # Polygones simples
    if vertices == 5:
        return "Pentagone"
    if vertices == 6:
        return "Hexagone"

    # ⭐ Détection d'une étoile
    if vertices >= 8:
        m = cv2.moments(contour)
        if m["m00"] != 0:
            cx = int(m["m10"] / m["m00"])
            cy = int(m["m01"] / m["m00"])

            distances = []
            for point in approx:
                px, py = point[0]
                dist = math.hypot(px - cx, py - cy)
                distances.append(dist)

            if len(distances) > 0:
                d_min = min(distances)
                d_max = max(distances)

                # Une étoile a des pointes + creux → grande variation
                if d_max / (d_min + 1e-5) > 1.5:
                    return "Etoile"

    # Cercle via circularité
    area = cv2.contourArea(contour)
    if area <= 0:
        return "Inconnu"

    circularity = (4.0 * math.pi * area) / (peri * peri)
    if circularity >= 0.80:
        return "Cercle"

    if vertices > 6:
        return "Polygone"

    return "Inconnu"


def main(camera_index: int = 0) -> int:
    cap = cv2.VideoCapture(camera_index)
    if not cap.isOpened():
        print(f"Erreur: impossible d'ouvrir la caméra (index={camera_index}).")
        return 1

    print("Caméra ouverte. (quitter avec 'q')")
    cv2.namedWindow("Detection de formes", cv2.WINDOW_NORMAL)
    cv2.namedWindow("Masque contours", cv2.WINDOW_NORMAL)

    try:
        while True:
            ret, frame = cap.read()
            if not ret or frame is None:
                print("Erreur: lecture caméra impossible.")
                break

            frame = cv2.resize(frame, (640, 480))
            gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            blurred = cv2.GaussianBlur(gray, (5, 5), 0)

            edges = cv2.Canny(blurred, 50, 150)
            contours, _ = _find_contours(edges)

            contour_mask = np.zeros(gray.shape, dtype=np.uint8)

            for contour in contours:
                area = cv2.contourArea(contour)
                if area < 500:
                    continue

                shape = detect_shape(contour)

                # Dessin du contour
                cv2.drawContours(contour_mask, [contour], -1, 255, 2)
                cv2.drawContours(frame, [contour], -1, (0, 255, 0), 2)

                # Centre + texte
                m = cv2.moments(contour)
                if m["m00"] != 0:
                    cx = int(m["m10"] / m["m00"])
                    cy = int(m["m01"] / m["m00"])

                    cv2.putText(
                        frame,
                        shape,
                        (cx - 20, cy),
                        cv2.FONT_HERSHEY_SIMPLEX,
                        0.6,
                        (255, 0, 0),
                        2,
                        cv2.LINE_AA,
                    )

            try:
                cv2.imshow("Detection de formes", frame)
                cv2.imshow("Masque contours", contour_mask)
            except cv2.error as e:
                print("Erreur OpenCV: affichage impossible.")
                print("Détails:", e)
                break

            if (cv2.waitKey(1) & 0xFF) == ord("q"):
                break

    finally:
        cap.release()import cv2
import numpy as np

# Charger la vidéo
cap = cv2.VideoCapture("vtest.avi")

# Vérification
if not cap.isOpened():
    print("Erreur: impossible d'ouvrir la vidéo")
    exit()

# Background Subtractor MOG2
fgbg = cv2.createBackgroundSubtractorMOG2(
    history=500,
    varThreshold=50,
    detectShadows=True
)

kernel = np.ones((5,5), np.uint8)

while True:
    ret, frame = cap.read()
    if not ret:
        print("Fin de la vidéo")
        break

    # Appliquer MOG
    fgmask = fgbg.apply(frame)

    # Nettoyage du bruit
    fgmask = cv2.morphologyEx(fgmask, cv2.MORPH_OPEN, kernel)
    fgmask = cv2.morphologyEx(fgmask, cv2.MORPH_DILATE, kernel)

    # Supprimer les ombres (optionnel)
    _, fgmask_bin = cv2.threshold(fgmask, 250, 255, cv2.THRESH_BINARY)

    # Affichage
    cv2.imshow("Video originale", frame)
    cv2.imshow("MOG Mask", fgmask)
    cv2.imshow("Objet detecte", fgmask_bin)

    # Quitter avec q
    if cv2.waitKey(30) & 0xFF == ord('q'):
        break

cap.release()
cv2.destroyAllWindows()
        cv2.destroyAllWindows()

    return 0


if __name__ == "__main__":
    raise SystemExit(main())