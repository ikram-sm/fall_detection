# Étape 1 : Importer les bibliothèques
import cv2
import numpy as np
import time

# Étape 2 : Définir les variables demandées
largura_min = 80  # largeur minimale
altura_min = 80   # hauteur minimale
offset = 6        # marge de tolérance
pos_linha = 550   # position verticale de la ligne
delay = 60        # délai de lecture

# Étape 3 : Créer une liste pour les centres et un compteur
centres_detectes = []
compteur_vehicules = 0

# Étape 4 : Fonction pour calculer le centre d'un rectangle
def calculer_centre(x, y, w, h):
    cx = x + int(w / 2)
    cy = y + int(h / 2)
    return cx, cy

# Étape 5 : Charger la vidéo (avec le chemin de ta vidéo)
chemin_video = r"c:\Users\p\Downloads\WhatsApp Video 2026-04-24 at 14.22.10.mp4"
cap = cv2.VideoCapture(chemin_video)

print("Initialisation terminée. Vidéo chargée :", cap.isOpened())

# Étape 6 : Créer le soustracteur de fond
# createBackgroundSubtractorMOG2() sépare les objets en mouvement (véhicules) de l'arrière-plan statique
# Anti-ombre : on désactive explicitement la détection d'ombres
substracteur = cv2.createBackgroundSubtractorMOG2(history=100, varThreshold=40, detectShadows=False)

# Apprentissage du fond : pendant les premières frames, on laisse MOG2 apprendre (sans compter)
warmup_frames = 200
frame_count = 0

# Lancement de la boucle vidéo
while True:
    # Lire l'image courante
    ret, frame1 = cap.read()

    # Si la vidéo est terminée, on arrête la boucle
    if not ret:
        break

    # 6.a Pré-traitement : Conversion en niveaux de gris et application d'un flou
    # Le flou (GaussianBlur) permet de réduire le "bruit" électronique de la vidéo
    grey = cv2.cvtColor(frame1, cv2.COLOR_BGR2GRAY)
    blur = cv2.GaussianBlur(grey, (3, 3), 5)

    # 6.b Appliquer le soustracteur MOG sur l'image floutée
    # Cela va créer une image binaire (noir pour le fond, blanc pour le mouvement)
    frame_count += 1
    learning_rate = 0.5 if frame_count <= warmup_frames else 0
    img_sub = substracteur.apply(blur, learningRate=learning_rate)

    # Filtrer pour ne garder que les pixels avec fort changement
    # Avec MOG2, les ombres apparaissent souvent en gris (~127). En seuillant haut, on les supprime.
    # Seuil un peu moins strict pour ne pas "perdre" des voitures faiblement détectées
    _, img_forte_motion = cv2.threshold(img_sub, 180, 255, cv2.THRESH_BINARY)

    # Pendant l'apprentissage, on affiche seulement et on ne détecte pas encore
    if frame_count <= warmup_frames:
        cv2.putText(
            frame1,
            f"APPRENTISSAGE FOND... {frame_count}/{warmup_frames}",
            (20, 40),
            cv2.FONT_HERSHEY_SIMPLEX,
            1,
            (0, 0, 255),
            2,
        )
        cv2.imshow("Vidéo Originale", frame1)
        cv2.imshow("Masque (fort changement, sans ombres)", img_forte_motion)
        if cv2.waitKey(delay) == 27:
            break
        continue

    # Nettoyage léger pour réduire le bruit et aider à séparer deux voitures proches
    kernel_small = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))
    img_forte_motion = cv2.morphologyEx(img_forte_motion, cv2.MORPH_OPEN, kernel_small, iterations=1)

    # 6.c Dilatation (Optionnel mais recommandé)
    # Permet de "boucher les trous" dans les véhicules détectés pour avoir une forme pleine
    # Noyau plus petit pour éviter de fusionner deux voitures en un seul gros contour
    dilat = cv2.dilate(img_forte_motion, kernel_small, iterations=1)

    # Étape 7 : Détection des contours et tracé des rectangles
    # cv2.findContours va chercher toutes les zones blanches (les mouvements)
    contours, hierarchy = cv2.findContours(dilat, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

    # Étape suivante : tracer la ligne de comptage
    cv2.line(frame1, (25, pos_linha), (1200, pos_linha), (255, 127, 0), 3)

    # On parcourt chaque contour détecté
    for contour in contours:
        # Récupérer les coordonnées (x, y) et les dimensions (largeur w, hauteur h)
        x, y, w, h = cv2.boundingRect(contour)

        # Filtre anti-bruit : si la zone de changement est trop petite, on ignore
        # (surface minimale équivalente à 80*80)
        if cv2.contourArea(contour) < (largura_min * altura_min):
            continue

        # Filtrer : est-ce que le contour correspond à la taille minimale d'un véhicule ?
        validar_contorno = (w >= largura_min) and (h >= altura_min)
        if not validar_contorno:
            continue  # Si c'est trop petit, on passe au contour suivant (on l'ignore)

        # Validation "vrai objet" : on vérifie qu'il y a assez de pixels blancs dans le rectangle.
        # Plus robuste que tester uniquement le pixel du centre (qui peut tomber sur un trou).
        roi = img_forte_motion[y : y + h, x : x + w]
        if roi.size == 0:
            continue
        densite_blanc = cv2.countNonZero(roi) / float(w * h)
        if densite_blanc < 0.10:
            continue

        # Si c'est assez grand, on dessine un rectangle vert sur l'image originale
        # (0, 255, 0) = couleur Verte en BGR, 2 = épaisseur du trait
        cv2.rectangle(frame1, (x, y), (x + w, y + h), (0, 255, 0), 2)

        # Calculer et afficher le centre, puis le stocker
        centre = calculer_centre(x, y, w, h)
        centres_detectes.append(centre)
        cv2.circle(frame1, centre, 4, (0, 0, 255), -1)

    # Étape suivante : compter les véhicules qui traversent la ligne
    for (x_c, y_c) in centres_detectes.copy():
        if (pos_linha - offset) < y_c < (pos_linha + offset):
            compteur_vehicules += 1
            centres_detectes.remove((x_c, y_c))
            cv2.line(frame1, (25, pos_linha), (1200, pos_linha), (0, 255, 0), 3)
            print("Véhicule détecté ! Total :", compteur_vehicules)

    # Afficher le total sur la vidéo
    cv2.putText(
        frame1,
        "VEHICULES : " + str(compteur_vehicules),
        (450, 70),
        cv2.FONT_HERSHEY_SIMPLEX,
        2,
        (0, 0, 255),
        5,
    )

    # Affichage temporaire pour bien visualiser ce qu'il se passe
    cv2.imshow("Vidéo Originale", frame1)
    cv2.imshow("Masque (fort changement, sans ombres)", img_forte_motion)

    # Attendre pour réduire la vitesse (delay) et quitter avec "Echap" (touche 27)
    if cv2.waitKey(delay) == 27:
        break

# Libérer la vidéo et fermer les fenêtres
cap.release()
cv2.destroyAllWindows()