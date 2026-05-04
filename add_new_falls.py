import os
import glob
import cv2
import pandas as pd
import mediapipe as mp
import numpy as np

# --- CONFIGURATION ---
FOLDERS_TO_PROCESS = [
    r"C:\Users\p\Pictures\1378",
    r"C:\Users\p\Pictures\1260",
    r"C:\Users\p\Pictures\1843"
]
OUTPUT_CSV = r"C:\Users\p\Pictures\data_organised_images_224\keypoints.csv"

# Remplace ici les classes qui correspondent à une CHUTE (Fall = 1).
# Dans beaucoup de datasets public (ex: UP-Fall), les classes de chutes sont spécifiques.
# Par défaut, on va supposer que tu adapteras cette fonction.
def is_fall_class(class_id):
    # Exemple : Si les classes 1, 2, 3 sont des chutes dans ton dataset
    return 1 if int(class_id) in [1, 2, 3, 4, 5] else 0

def main():
    mp_pose = mp.solutions.pose
    pose = mp_pose.Pose(static_image_mode=False, model_complexity=1)

    all_rows = []

    for folder in FOLDERS_TO_PROCESS:
        rgb_dir = os.path.join(folder, "rgb")
        labels_file = os.path.join(folder, "labels.csv")

        if not os.path.exists(rgb_dir):
            print(f"Dossier RGB introuvable : {rgb_dir}")
            continue

        # Essayer de lire le fichier labels.csv s'il existe
        labels_dict = {}
        if os.path.exists(labels_file):
            df_labels = pd.read_csv(labels_file)
            # Supposons que les colonnes soient 'index' et 'class'
            for _, row in df_labels.iterrows():
                labels_dict[int(row['index'])] = is_fall_class(row['class'])
        else:
            print(f"Attention: Pas de labels.csv dans {folder}. Mettre 1 (chute) par défaut.")

        images = sorted(glob.glob(os.path.join(rgb_dir, "*.png")) + glob.glob(os.path.join(rgb_dir, "*.jpg")))
        
        video_id = os.path.basename(os.path.normpath(folder))
        print(f"Traitement de {video_id} ({len(images)} images)...")

        for img_path in images:
            # Extraire l'index de l'image (ex: rgb_0001.png -> 1)
            basename = os.path.basename(img_path)
            try:
                frame_idx = int(''.join(filter(str.isdigit, basename)))
            except:
                frame_idx = 0

            label = labels_dict.get(frame_idx, 1) # Fall by default si pas de label

            img = cv2.imread(img_path)
            if img is None: continue
            
            img_rgb = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
            result = pose.process(img_rgb)

            if result.pose_landmarks:
                row_data = {
                    "filename": basename,
                    "video_id": video_id,
                    "label": label
                }
                # Ajouter les 33 points (x, y, z, v)
                for j, lm in enumerate(result.pose_landmarks.landmark):
                    row_data[f"kp{j}_x"] = lm.x
                    row_data[f"kp{j}_y"] = lm.y
                    row_data[f"kp{j}_z"] = lm.z
                    row_data[f"kp{j}_v"] = getattr(lm, 'visibility', getattr(lm, 'presence', 0.0))
                all_rows.append(row_data)

    if all_rows:
        new_df = pd.DataFrame(all_rows)
        # Append au CSV existant si possible
        if os.path.exists(OUTPUT_CSV):
            print(f"Ajout de {len(new_df)} lignes au fichier existant {OUTPUT_CSV}...")
            new_df.to_csv(OUTPUT_CSV, mode='a', header=False, index=False)
        else:
            print(f"Création de {OUTPUT_CSV} avec {len(new_df)} lignes...")
            new_df.to_csv(OUTPUT_CSV, index=False)
        print("Terminé ! Pense à relancer `prepare_gcn_sequences.py` puis `train_gcn_fall_detector.py`.")
    else:
        print("Aucune donnée extraite.")

if __name__ == "__main__":
    main()
