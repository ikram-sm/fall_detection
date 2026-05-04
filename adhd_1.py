import cv2
import mediapipe as mp
import numpy as np
import time
import csv
import os
import random
import math

# ----- Configuration du Dataset (Sauvegarde CSV) -----
subject_id = input("Entrez le nom ou l'ID du sujet (ex: Sujet_01) : ")
phase_test = input("Entrez la phase (0 = AVANT TikTok, 1 = APRÈS TikTok) : ")
print("INFO : La durée recommandée est de 105 secondes (7 tests de 15s).")
duree_enregistrement = int(input("Entrez la durée de l'enregistrement en secondes (ex: 105) : "))

csv_filename = f"{subject_id}_TikTok_Impact.csv"

file_exists = os.path.isfile(csv_filename)
with open(csv_filename, mode='a', newline='') as file:
    writer = csv.writer(file)
    if not file_exists:
        writer.writerow(['Timestamp', 'Body_Score', 'Head_Score', 'Eyes_Score', 'Hands_Score', 'Blinks', 'Score_CPT', 'Score_Stroop', 'Score_Switch', 'Score_GoNoGo', 'Score_RT', 'Score_Fixation', 'Score_Pursuit', 'Phase'])

# ----- Initialisation MediaPipe -----
mp_holistic = mp.solutions.holistic
holistic = mp_holistic.Holistic(min_detection_confidence=0.5, min_tracking_confidence=0.5, refine_face_landmarks=True)
mp_drawing = mp.solutions.drawing_utils

LEFT_EYE = [33, 160, 158, 133, 153, 144]
LEFT_EYE_TOP, LEFT_EYE_BOTTOM = 159, 145

scores = {"body": 0.0, "head": 0.0, "eyes": 0.0, "hands": 0.0, "blinks": 0}
prev_positions = {"body": None, "nose": None, "eye": None, "hand": None, "ear": None}

cap = cv2.VideoCapture(0)
cv2.namedWindow("ADHD Experiment", cv2.WND_PROP_FULLSCREEN)
cv2.setWindowProperty("ADHD Experiment", cv2.WND_PROP_FULLSCREEN, cv2.WINDOW_FULLSCREEN)

print("\n[ATTENTE] Appuyez sur la touche ESPACE pour démarrer l'enregistrement.")
screen_h, screen_w = 1080, 1920
while True:
    waiting_screen = np.zeros((screen_h, screen_w, 3), dtype=np.uint8)
    cv2.putText(waiting_screen, "Appuyez sur ESPACE pour commencer", ((screen_w - 900) // 2, screen_h // 2), cv2.FONT_HERSHEY_SIMPLEX, 1.5, (255, 255, 255), 3)
    cv2.imshow("ADHD Experiment", waiting_screen)
    key = cv2.waitKey(1) & 0xFF
    if key == 32: break
    elif key == 27: cap.release(); cv2.destroyAllWindows(); exit()

print("\n[CALIBRATION] Regardez la croix au centre de l'écran...")
calibration_end_time = time.time() + 3
baseline_eye_points = []
while time.time() < calibration_end_time:
    ret, frame = cap.read()
    if not ret: break
    frame = cv2.flip(frame, 1)
    results = holistic.process(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
    if results.face_landmarks:
        h, w, _ = frame.shape
        left_eye_points = np.array([[results.face_landmarks.landmark[i].x * w, results.face_landmarks.landmark[i].y * h] for i in LEFT_EYE])
        baseline_eye_points.append(np.mean(left_eye_points, axis=0))
    calib_screen = np.zeros((screen_h, screen_w, 3), dtype=np.uint8)
    cx, cy = screen_w // 2, screen_h // 2
    cv2.line(calib_screen, (cx - 20, cy), (cx + 20, cy), (0, 255, 0), 3)
    cv2.line(calib_screen, (cx, cy - 20), (cx, cy + 20), (0, 255, 0), 3)
    cv2.imshow("ADHD Experiment", calib_screen)
    cv2.waitKey(1)

if baseline_eye_points: prev_positions["eye"] = np.mean(baseline_eye_points, axis=0)

start_time = time.time()
last_save_time = time.time()

# ================= VARIABLES DES 7 TESTS =================
scores_tests = {"CPT": 0, "Stroop": 0, "Switch": 0, "GoNoGo": 0, "RT": 0.0, "Fixation": 0.0, "Pursuit": 0.0}
dernier_changement_stimulus = time.time()

lettres_cpt, stimulus_cpt = ['A', 'X', 'B', 'C', 'X', 'O', 'P', 'X', 'T'], 'A'
mots_stroop, couleurs_bgr = ['ROUGE', 'BLEU', 'VERT', 'JAUNE'], [(0, 0, 255), (255, 0, 0), (0, 255, 0), (0, 255, 255)]
mot_str, coul_str, stroop_match = 'ROUGE', (0, 0, 255), True
stim_switch, key_switch = 'A', ord('q')
gonogo_color, is_go = (0, 255, 0), True
rt_waiting, rt_start_time, rt_color = True, 0, (0, 0, 255)

def generer_stimulus(test_id):
    global stimulus_cpt, mot_str, coul_str, stroop_match, stim_switch, key_switch, gonogo_color, is_go, rt_waiting, rt_start_time, rt_color, dernier_changement_stimulus
    dernier_changement_stimulus = time.time()
    if test_id == 0: stimulus_cpt = random.choice(lettres_cpt)
    elif test_id == 1:
        idx_mot = random.randint(0, 3)
        mot_str = mots_stroop[idx_mot]
        stroop_match = random.random() > 0.5
        coul_str = couleurs_bgr[idx_mot] if stroop_match else couleurs_bgr[random.choice([i for i in range(4) if i != idx_mot])]
    elif test_id == 2:
        is_p = random.choice([True, False])
        if random.choice([True, False]): stim_switch, key_switch = (random.choice(['2', '4', '6', '8']), ord('q')) if is_p else (random.choice(['1', '3', '5', '7']), ord('d'))
        else: stim_switch, key_switch = (random.choice(['A', 'E', 'O', 'U']), ord('q')) if is_p else (random.choice(['B', 'C', 'D', 'F']), ord('d'))
    elif test_id == 3:
        is_go = random.random() > 0.3
        gonogo_color = (0, 255, 0) if is_go else (0, 0, 255)
    elif test_id == 4:
        rt_waiting, rt_color, rt_start_time = True, (0, 0, 255), time.time() + random.uniform(1.0, 3.5)

current_test_id = -1
consigne_texte = ""

while True:
    ret, frame = cap.read()
    if not ret: break
    frame = cv2.flip(frame, 1)
    rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
    h, w, _ = frame.shape
    results = holistic.process(rgb_frame)

    curr_eye = None
    if results.pose_landmarks:
        chest = np.array([((results.pose_landmarks.landmark[11].x + results.pose_landmarks.landmark[12].x)/2)*w, ((results.pose_landmarks.landmark[11].y + results.pose_landmarks.landmark[12].y)/2)*h])
        if prev_positions["body"] is not None and np.linalg.norm(chest - prev_positions["body"]) > 2.0: scores["body"] += np.linalg.norm(chest - prev_positions["body"])
        prev_positions["body"] = chest

    if results.face_landmarks:
        curr_nose = np.array([results.face_landmarks.landmark[1].x * w, results.face_landmarks.landmark[1].y * h])
        eye_h = np.linalg.norm(np.array([results.face_landmarks.landmark[LEFT_EYE_TOP].x*w, results.face_landmarks.landmark[LEFT_EYE_TOP].y*h]) - np.array([results.face_landmarks.landmark[LEFT_EYE_BOTTOM].x*w, results.face_landmarks.landmark[LEFT_EYE_BOTTOM].y*h]))
        if prev_positions["ear"] is not None and eye_h < 3.0 and prev_positions["ear"] >= 3.0: scores["blinks"] += 1
        prev_positions["ear"] = eye_h

        curr_eye = np.mean([[results.face_landmarks.landmark[i].x * w, results.face_landmarks.landmark[i].y * h] for i in LEFT_EYE], axis=0)
        if prev_positions["nose"] is not None and np.linalg.norm(curr_nose - prev_positions["nose"]) > 1.5: scores["head"] += np.linalg.norm(curr_nose - prev_positions["nose"])
        if prev_positions["eye"] is not None and prev_positions["nose"] is not None:
            eye_diff = np.linalg.norm((curr_eye - prev_positions["eye"]) - (curr_nose - prev_positions["nose"]))
            if eye_diff > 0.5: 
                scores["eyes"] += eye_diff
                # Pénalités directes pour les tests visuels si le regard saute
                if current_test_id == 5: scores_tests["Fixation"] += eye_diff
                if current_test_id == 6: scores_tests["Pursuit"] += eye_diff

        prev_positions["nose"], prev_positions["eye"] = curr_nose, curr_eye

    current_time = time.time()
    elapsed_time = current_time - start_time
    
    if current_time - last_save_time >= 0.5:
        with open(csv_filename, mode='a', newline='') as file:
            csv.writer(file).writerow([round(elapsed_time, 2), round(scores['body'], 2), round(scores['head'], 2), round(scores['eyes'], 2), round(scores['hands'], 2), scores["blinks"], scores_tests["CPT"], scores_tests["Stroop"], scores_tests["Switch"], scores_tests["GoNoGo"], round(scores_tests["RT"], 3), round(scores_tests["Fixation"], 2), round(scores_tests["Pursuit"], 2), phase_test])
        last_save_time = current_time

    test_screen = np.zeros((screen_h, screen_w, 3), dtype=np.uint8)
    nouveau_test_id = int((elapsed_time % 105) // 15)
    
    if nouveau_test_id != current_test_id:
        current_test_id = nouveau_test_id
        generer_stimulus(current_test_id)

    key = cv2.waitKey(1) & 0xFF
    reponse_donnee = False

    if current_test_id < 4 and time.time() - dernier_changement_stimulus > 2.0:
        if current_test_id == 0 and stimulus_cpt == 'X': scores_tests["CPT"] -= 1
        elif current_test_id == 3 and is_go: scores_tests["GoNoGo"] -= 1
        generer_stimulus(current_test_id)

    if current_test_id == 0: 
        consigne_texte = "TEST 1/7 (CPT) : ESPACE si 'X'"
        cv2.putText(test_screen, stimulus_cpt, (screen_w//2 - 50, screen_h//2 + 50), cv2.FONT_HERSHEY_SIMPLEX, 6, (255, 255, 255), 6)
        if key == 32: scores_tests["CPT"] += 1 if stimulus_cpt == 'X' else -1; reponse_donnee = True

    elif current_test_id == 1: 
        consigne_texte = "TEST 2/7 (Stroop) : Q (Couleur=Mot) | D (Couleur!=Mot)"
        cv2.putText(test_screen, mot_str, (screen_w//2 - 200, screen_h//2 + 50), cv2.FONT_HERSHEY_SIMPLEX, 5, coul_str, 8)
        if key == ord('q'): scores_tests["Stroop"] += 1 if stroop_match else -1; reponse_donnee = True
        elif key == ord('d'): scores_tests["Stroop"] += 1 if not stroop_match else -1; reponse_donnee = True

    elif current_test_id == 2: 
        consigne_texte = "TEST 3/7 (Switch) : Q (Pair/Voyelle) | D (Impair/Consonne)"
        cv2.putText(test_screen, stim_switch, (screen_w//2 - 50, screen_h//2 + 50), cv2.FONT_HERSHEY_SIMPLEX, 6, (255, 255, 255), 6)
        if key in [ord('q'), ord('d')]: scores_tests["Switch"] += 1 if key == key_switch else -1; reponse_donnee = True

    elif current_test_id == 3: 
        consigne_texte = "TEST 4/7 (Go-NoGo) : ESPACE si VERT | RIEN si ROUGE"
        cv2.circle(test_screen, (screen_w // 2, screen_h // 2), 150, gonogo_color, -1)
        if key == 32: scores_tests["GoNoGo"] += 1 if is_go else -1; reponse_donnee = True
            
    elif current_test_id == 4:
        consigne_texte = "TEST 5/7 (RT) : ESPACE VITE AU VERT"
        if rt_waiting and time.time() >= rt_start_time: rt_waiting, rt_color, rt_start_time = False, (0, 255, 0), time.time()
        test_screen[:] = rt_color
        if key == 32:
            if not rt_waiting: r = time.time() - rt_start_time; scores_tests["RT"] = r if scores_tests["RT"] == 0 else (scores_tests["RT"] + r) / 2
            else: scores_tests["RT"] += 1.0 
            reponse_donnee = True

    # NOUVEAU : TEST 6 - FIXATION VISUELLE
    elif current_test_id == 5:
        consigne_texte = "TEST 6/7 (Fixation) : FIXEZ LA CROIX CENTRALE SANS CLIGNER"
        cx, cy = screen_w // 2, screen_h // 2
        cv2.line(test_screen, (cx - 30, cy), (cx + 30, cy), (255, 255, 255), 5)
        cv2.line(test_screen, (cx, cy - 30), (cx, cy + 30), (255, 255, 255), 5)
        # Des distracteurs apparaissent sur les côtés pour tenter le regard
        if int(time.time() * 2) % 2 == 0:
            cv2.circle(test_screen, (random.randint(50, 300), random.randint(50, screen_h-50)), 40, (0, 0, 255), -1)
            cv2.circle(test_screen, (random.randint(screen_w-300, screen_w-50), random.randint(50, screen_h-50)), 40, (0, 0, 255), -1)

    # NOUVEAU : TEST 7 - EYE TRACKING (SMOOTH PURSUIT)
    elif current_test_id == 6:
        consigne_texte = "TEST 7/7 (Pursuit) : SUIVEZ LE POINT VERT DES YEUX"
        # Le point bouge en forme de 8 (Lissajous)
        t = time.time() * 1.5
        px = int(screen_w // 2 + (screen_w // 3) * math.sin(t))
        py = int(screen_h // 2 + (screen_h // 3) * math.sin(t * 2) / 2)
        cv2.circle(test_screen, (px, py), 30, (0, 255, 0), -1)

    if reponse_donnee and current_test_id < 4: generer_stimulus(current_test_id)

    txt_color = (0,0,0) if current_test_id == 4 else (200, 200, 200)
    c_size = cv2.getTextSize(consigne_texte, cv2.FONT_HERSHEY_SIMPLEX, 1.2, 3)[0]
    cv2.putText(test_screen, consigne_texte, ((screen_w - c_size[0]) // 2, 100), cv2.FONT_HERSHEY_SIMPLEX, 1.2, txt_color, 3)

    temps_restant = max(0, int(duree_enregistrement - elapsed_time))
    scores_str = f"CPT:{scores_tests['CPT']} | Str:{scores_tests['Stroop']} | Sw:{scores_tests['Switch']} | GNG:{scores_tests['GoNoGo']} | RT:{scores_tests['RT']:.2f} | FixErr:{int(scores_tests['Fixation'])} | PursErr:{int(scores_tests['Pursuit'])}"
    
    cv2.putText(test_screen, f"Temps: {temps_restant}s | Instabilite: {int(scores['eyes'])} | UI: [{scores_str}]", 
                (20, screen_h - 30), cv2.FONT_HERSHEY_SIMPLEX, 0.7, txt_color, 2)

    cv2.imshow("ADHD Experiment", test_screen)

    if elapsed_time >= duree_enregistrement:
        print(f"\n✅ Temps écoulé ! Enregistrement terminé.")
        print(f"🎯 SCORES  -> CPT: {scores_tests['CPT']} | Stroop: {scores_tests['Stroop']} | RT: {scores_tests['RT']:.2f}s")
        print(f"👁️ REGARD -> Err Fixation: {int(scores_tests['Fixation'])} | Err Poursuite: {int(scores_tests['Pursuit'])}")
        break
        
    if key == 27: break

cap.release()
cv2.destroyAllWindows()