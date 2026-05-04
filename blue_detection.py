import cv2
import numpy as np
import time
# import serial  # Décommenter quand branché sur le Raspberry Pi avec l'Arduino

# --- CONFIGURATION ---
# Plage HSV pour la couleur bleue de ton objet
BLUE_LOWER = np.array([100, 100, 50])
BLUE_UPPER = np.array([130, 255, 255])

MIN_AREA = 150          # Aire minimale (pixels) pour ignorer le bruit (ligne fine -> valeur plus petite)
MIN_LENGTH_PX = 80      # Longueur minimale (pixels) du contour (approche sans cm)
RATIO_MIN = 8.0         # Ratio longueur/épaisseur minimal pour considérer une "ligne"
CENTER_MARGIN = 25      # Marge (pixels) avant de tourner

# Zone d'intérêt: suivre la ligne surtout devant (bas de l'image)
ROI_Y_START_RATIO = 0.55  # 0.55 => on garde ~45% du bas

ANGLE_DEBUG = False

# --- INITIALISATION SERIE ARDUINO (Exemple via USB) ---
# try:
#     # '/dev/ttyACM0' ou '/dev/ttyUSB0' sur Raspberry Pi, 'COM3' sur Windows
#     arduino = serial.Serial('COM3', 9600, timeout=1) 
#     time.sleep(2) # Attendre que l'Arduino redémarre
# except Exception as e:
#     print(f"Erreur connexion Arduino: {e}")
#     arduino = None

def send_command(action):
    """Envoie la commande à l'Arduino via le port série USB."""
    # if arduino:
    #     command = f"{action}\n"
    #     arduino.write(command.encode('utf-8'))
    pass  # Pour l'instant on ne fait rien, on simule juste l'action

def main():
    cap = cv2.VideoCapture(0)
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)

    print("Appuyez sur 'q' pour quitter.")

    while True:
        ret, frame = cap.read()
        if not ret:
            print("Erreur: Impossible de lire la caméra.")
            break

        h, w = frame.shape[:2]
        center_x, center_y = w // 2, h // 2

        # ROI (bas de l'image) pour suivre une ligne devant le robot
        roi_y0 = int(h * ROI_Y_START_RATIO)
        roi = frame[roi_y0:h, 0:w]

        # Flou pour réduire le bruit et la sensibilité aux textures
        blurred = cv2.GaussianBlur(roi, (11, 11), 0)
        hsv = cv2.cvtColor(blurred, cv2.COLOR_BGR2HSV)

        # Filtre couleur
        mask = cv2.inRange(hsv, BLUE_LOWER, BLUE_UPPER)
        
        # Nettoyage du masque (ouvrir + fermer)
        kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (5, 5))
        mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, kernel, iterations=1)
        mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, kernel, iterations=1)

        contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

        action = "STOP"
        
        if contours:
            # Garder seulement des contours qui ressemblent à une ligne
            valid_contours = []
            for c in contours:
                area = cv2.contourArea(c)
                if area <= MIN_AREA:
                    continue

                x, y, bw, bh = cv2.boundingRect(c)
                longueur = max(bw, bh)
                epaisseur = max(1, min(bw, bh))
                ratio = float(longueur) / float(epaisseur)

                if longueur >= MIN_LENGTH_PX and ratio >= RATIO_MIN:
                    valid_contours.append((c, area, x, y, bw, bh, ratio))

            if valid_contours:
                # Prendre la "meilleure" ligne: plutôt grande aire
                c, area, x, y, bw, bh, ratio = max(valid_contours, key=lambda t: t[1])

                # Calculer une ligne directionnelle stable avec fitLine
                pts = c.reshape(-1, 2).astype(np.float32)
                vx, vy, x0, y0 = cv2.fitLine(pts, cv2.DIST_L2, 0, 0.01, 0.01)
                vx, vy, x0, y0 = float(vx.item()), float(vy.item()), float(x0.item()), float(y0.item())

                roi_h, roi_w = mask.shape[:2]
                y_bottom = float(roi_h - 1)
                if abs(vy) < 1e-6:
                    # Ligne quasi horizontale: utiliser le centre du rectangle
                    x_bottom = float(x + bw / 2)
                else:
                    x_bottom = x0 + (y_bottom - y0) * (vx / vy)

                # Erreur en X (dans le référentiel de l'image)
                error_x = int(x_bottom - center_x)

                # Commande: suivre la ligne quelle que soit son orientation
                if error_x < -CENTER_MARGIN:
                    action = "LEFT"
                elif error_x > CENTER_MARGIN:
                    action = "RIGHT"
                else:
                    action = "FORWARD"

                # Dessins (coordonnées ROI -> frame)
                cv2.rectangle(frame, (x, roi_y0 + y), (x + bw, roi_y0 + y + bh), (0, 255, 0), 2)
                cv2.circle(frame, (int(x_bottom), roi_y0 + int(y_bottom)), 6, (0, 0, 255), -1)
                cv2.arrowedLine(
                    frame,
                    (center_x, roi_y0 + int(y_bottom)),
                    (int(x_bottom), roi_y0 + int(y_bottom)),
                    (0, 255, 255),
                    2,
                    tipLength=0.2,
                )
                cv2.putText(frame, f"Area: {int(area)}  ratio: {ratio:.1f}", (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 100, 100), 2)
                cv2.putText(frame, f"Err X(bottom): {int(error_x)}px", (10, 60), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 100, 100), 2)

        # Envoi de la commande moteur
        send_command(action)

        # Dessin repères: centre et ROI
        cv2.drawMarker(frame, (center_x, center_y), (255, 255, 0), cv2.MARKER_CROSS, 20, 2)
        cv2.line(frame, (0, roi_y0), (w, roi_y0), (255, 255, 0), 1)
        
        # Affichage action en bas de l'écran
        color_action = (0, 255, 0) if action in ["FORWARD", "STOP"] else (0, 0, 255)
        cv2.putText(frame, f"CMD: {action}", (20, h - 30), cv2.FONT_HERSHEY_DUPLEX, 1, color_action, 2)

        cv2.imshow("Blue Object Tracking", frame)
        cv2.imshow("Mask", mask)

        if cv2.waitKey(1) & 0xFF == ord('q'):
            break

    cap.release()
    cv2.destroyAllWindows()

if __name__ == '__main__':
    main()
