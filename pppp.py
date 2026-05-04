# -*- coding: utf-8 -*-
"""
Created on Fri Apr  3 11:48:02 2026

@author: user
"""

import numpy as np
import cv2


def get_limits(color):
    c = np.uint8([[color]])  # BGR values
    hsvC = cv2.cvtColor(c, cv2.COLOR_BGR2HSV)

    hue = hsvC[0][0][0]  # Get the hue value

    # Handle red hue wrap-around
    if hue >= 165:  # Upper limit for divided red hue
        lowerLimit = np.array([hue - 10, 50, 50], dtype=np.uint8)
        upperLimit = np.array([180, 255, 255], dtype=np.uint8)
    elif hue <= 15:  # Lower limit for divided red hue
        lowerLimit = np.array([0, 50, 50], dtype=np.uint8)
        upperLimit = np.array([hue + 10, 255, 255], dtype=np.uint8)
    else:
        # Élargir la tolérance de la couleur (de 10 à 15 pour le "Hue", et de 100 à 60 pour lumière/saturation)
        lowerLimit = np.array([hue - 15, 60, 60], dtype=np.uint8)
        upperLimit = np.array([hue + 15, 255, 255], dtype=np.uint8)

    return lowerLimit, upperLimit

# ----- AJOUT DE LA BOUCLE VIDÉO POUR QUE LE CODE FONCTIONNE -----
green = [0, 255, 0] # BGR pour le vert

# Utilisation de cv2.CAP_DSHOW (DirectShow)
cap = cv2.VideoCapture(0, cv2.CAP_DSHOW)

if not cap.isOpened():
    print("ERREUR : La caméra n'a pas pu s'ouvrir ! Elle est peut-être utilisée par une autre application.")

while True:
    ret, frame = cap.read()
    if not ret:
        break

    # Convertir en HSV
    hsvImage = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
    
    # Obtenir les limites pour la couleur verte
    lowerLimit, upperLimit = get_limits(color=green)
    
    # Créer le masque
    mask = cv2.inRange(hsvImage, lowerLimit, upperLimit)
    
    # Trouver les contours pour dessiner un rectangle autour de l'objet
    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    
    for contour in contours:
        # On ignore les petits bruits
        if cv2.contourArea(contour) > 500:
            x, y, w, h = cv2.boundingRect(contour)
            cv2.rectangle(frame, (x, y), (x + w, y + h), (0, 255, 0), 5)
            cv2.putText(frame, "Cible", (x, y - 10), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (0, 255, 0), 2)

    # Afficher la vidéo ET le masque pour comprendre ce que voit l'ordi
    cv2.imshow('frame', frame)
    cv2.imshow('mask (noir et blanc)', mask)
    
    # Appuie sur Échap (ESC) pour quitter
    if cv2.waitKey(1) & 0xFF == 27:
        break

cap.release()
cv2.destroyAllWindows()
