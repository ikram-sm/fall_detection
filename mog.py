import cv2
import numpy as np

# Ouvrir la caméra
cap = cv2.VideoCapture(0)

# MOG2
fgbg = cv2.createBackgroundSubtractorMOG2(
    history=500,
    varThreshold=50,
    detectShadows=True
)

kernel = np.ones((5,5), np.uint8)

while True:
    ret, frame = cap.read()
    if not ret:
        break

    # Appliquer MOG
    fgmask = fgbg.apply(frame)

    # Nettoyage du bruit
    fgmask = cv2.morphologyEx(fgmask, cv2.MORPH_OPEN, kernel)
    fgmask = cv2.morphologyEx(fgmask, cv2.MORPH_DILATE, kernel)

    # Binarisation (supprimer ombres)
    _, fgmask_bin = cv2.threshold(fgmask, 250, 255, cv2.THRESH_BINARY)

    # Détection des contours
    contours, _ = cv2.findContours(fgmask_bin, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

    for cnt in contours:
        # Filtrer petits objets
        if cv2.contourArea(cnt) < 500:
            continue

        # Rectangle englobant
        x, y, w, h = cv2.boundingRect(cnt)

        # Dessiner rectangle
        cv2.rectangle(frame, (x, y), (x + w, y + h), (0, 255, 0), 2)

        # Optionnel : centre
        cx = x + w // 2
        cy = y + h // 2
        cv2.circle(frame, (cx, cy), 3, (0, 0, 255), -1)

    # Affichage
    cv2.imshow("Frame", frame)
    cv2.imshow("Mask", fgmask_bin)

    if cv2.waitKey(30) & 0xFF == 27:
        break

cap.release()
cv2.destroyAllWindows()