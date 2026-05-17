# ROS2 4-Wheel Autonomous Robot - Fall Detection & Navigation System

**Branch:** `ros_fall` - LiDAR sensor optimization, map publishing, and unified simulation launch

## 📋 Project Overview

Ce projet implémente un robot autonome à 4 roues avec:
- **Gazebo Simulation**: Environnement 3D avec world Gazebo
- **RViz Visualization**: Affichage temps-réel du robot, capteurs, et carte
- **LiDAR Sensor**: Portée optimisée (0.01-5.5m) pour détection d'obstacles proches
- **Navigation Stack (Nav2)**: Planification trajectoire et localisation AMCL
- **SLAM Toolbox**: Cartographie avec slam_toolbox
- **Static Map**: Pré-generée et publiée par map_server

---

## 🗂️ Structure des Fichiers

### **src/robot_description/** - Description du robot et simulation

#### **models/myCar/**
- **BMW.urdf** - Fichier URDF généré du modèle robot
  - Contient: définition des liens (links), joints, capteurs (LiDAR, caméra)
  - Paramètres LiDAR: min_range=0.01m, max_range=5.5m, 360 samples
  - Utilisé par gazebo.launch.py pour spawner le robot

- **BMW.urdf.xacro** - Fichier source XACRO (généré en URDF)
  - Utilise macros pour modularité
  - Ne pas modifier manuellement (généré automatiquement)

- **BMW_core.xacro** - Squelette principal du robot
  - Définition du châssis, roues, dimensions
  - Appelle les autres xacro files (lidar, caméra, contrôleurs)

- **lidar.xacro** - Configuration LiDAR
  - Plugin Gazebo: `libgazebo_ros_ray_sensor.so`
  - Topic de sortie: `/scan` (remapped via `~/out:=scan`)
  - Paramètres: 360 samples, min=0.01m, max=5.5m, fréquence 10Hz
  - **IMPORTANT**: Synchronisé avec BMW.urdf pour cohérence

- **camera.xacro** - Configuration caméra RGB
  - Plugin: `libgazebo_ros_camera.so`
  - Topic: `/camera1/image_raw`
  - Résolution: 800x800, format BGR8

- **gazebo_control.xacro** - Contrôleurs Gazebo
  - Skid-steer drive plugin pour direction à 4 roues
  - Topic d'entrée: `/cmd_vel`

- **ros2_control.xacro** - Configuration ros2_control framework
  - Interface de contrôle pour interface de commande

- **inertial_macros.xacro** - Macros pour propriétés inertielles
  - Calcul masse/inertie pour simulation physique réaliste

#### **models/myWorld/**
- **boxes_world.sdf** - Environnement Gazebo
  - Contient: sol, murs (z=0 au z=3m pour LiDAR), objets (boîtes furniture)
  - **CRITIQUE**: Murs positionnés à z=0 pour collision avec LiDAR min_range
  - Utilisé par gazebo.launch.py

#### **launch/**
- **gazebo.launch.py** - Lance Gazebo avec robot
  - Démarre gzserver + gzclient
  - Charge BMW.urdf et boxes_world.sdf
  - Lance robot_state_publisher
  - Spawn du robot avec spawn_entity.py
  - **Paramètre clé**: `urdf_file` = BMW.urdf (pas .xacro)

- **launch_sim.launch.py** - Lance simulation complète
  - Appelle gazebo.launch.py
  - Lance RViz avec sim_map.config.rviz
  - Lance tf2 broadcaster pour tree transforms

- **launch_sim_ros_control.launch.py** - Alternative avec ros2_control
  - Variante avec contrôle ros2_control (non utilisée actuellement)

- **rviz.launch.py** - Lance RViz seul
  - Point d'entrée pour démarrer visualisation

- **robot.launch.py** - Combine robot + simulation
  - Démarre state publisher et Gazebo

- **world_launch.py** - Lance monde Gazebo uniquement

- **complete_sim_with_map.launch.py** - **ANCIEN** Simulation + map_server
  - Remplacé par restart_sim_with_map.launch.py

- **complete_sim_with_nav.launch.py** - **ANCIEN** Simulation + navigation stack
  - Remplacé par restart_sim_with_map.launch.py

#### **rviz/**
- **sim_map.config.rviz** - **CONFIGURATION RViz PRINCIPALE** ⭐
  - Fixed Frame: `map` (crucial pour affichage carte statique)
  - Displays activés:
    - **Grid**: Grille XY (référence visuelle)
    - **RobotModel**: Modèle 3D du robot `/robot_description`
    - **TF**: Arborescence frames (map→odom→dummy_link→...)
    - **LaserScan**: Points rouges du `/scan`, FlatColor, Best Effort QoS, Filter size=100
    - **Image**: Feed caméra `/camera1/image_raw`, Best Effort QoS
    - **Map**: Carte statique `/map`, Reliable QoS, Filter size=100
  - **IMPORTANT**: QoS Best Effort pour capteurs Gazebo, Reliable pour map_server

- **sim.config.rviz** - Ancienne config RViz
- **nav.config.rviz** - Config RViz pour navigation avancée
- **map_laser_camera.rviz** - Config alternative map+laser+camera

#### **src/world.sdf**
- Fichier monde SDF backup/exemple

---

### **src/robot_nav/** - Navigation et launch principal

#### **launch/**
- **restart_sim_with_map.launch.py** - **🚀 LAUNCH FILE À UTILISER** ⭐⭐⭐
  - **BUT**: Redémarrage propre complet (kill anciennes sessions, relancer fresh)
  - Processus:
    1. Cleanup: `pkill` gzserver, gzclient, rviz2, map_server, amcl, lifecycle_manager
    2. Wait 2s
    3. Launch simulation (gazebo + rviz) - délai 2s
    4. Launch map_server + AMCL - délai 12s
  - Paramètres:
    - `use_localization` (default=true): Active map_server + AMCL si true
  - **Avantages**: Pas de sessions dupliquées, clean state
  
- **navigation_launch.py** - Alternative navigation simple
- **autonomous_mapping.launch.py** - SLAM + cartographie

#### **CMakeLists.txt** & **package.xml**
- Configuration de build pour robot_nav package
- Dépendances: robot_description, robot_slam, launch, nav2

#### **scripts/**
- Scripts utilitaires (à explorer selon contenu)

---

### **src/robot_slam/** - SLAM et cartographie

#### **launch/**
- **amcl.launch.py** - Adaptive Monte Carlo Localization
  - Lance: map_server, amcl, lifecycle_manager
  - Charge carte: `sdf_generated_map.yaml` (800x800 @ 0.02m/cell)
  - Frame output: `map`
  - Utilisé par restart_sim_with_map.launch.py

- **mapping.launch.py** - Cartographie SLAM
  - Lance slam_toolbox_node
  - Crée carte en temps-réel à partir du `/scan`

#### **config/**
- **amcl.config.yaml** - Paramètres AMCL (particule filter, motion model)
- **slam_toolbox_params.yaml** - Paramètres slam_toolbox (solver, scan matching)

#### **maps/**
- **sdf_generated_map.yaml** - Métadonnées carte
  - Résolution: 0.02 m/cell
  - Origine: [-8, -8, 0] (coin SO en mètres)
  - Pointeur image: sdf_generated_map.pgm
  
- **sdf_generated_map.pgm** - Image carte PNG en niveaux de gris
  - 800x800 pixels
  - Blanc=libre, noir=occupé
  
- **sdf_generated_map.png** - Copie PNG de la carte

- **new_boxes_map.yaml, new_boxes_map.pgm** - Carte alternative
- **boxes_map_serial.posegraph, new_boxes_map_serialize.posegraph** - Poses SLAM sérialisées

#### **CMakeLists.txt** & **package.xml**
- Configuration build robot_slam
- Dépendances: nav2_map_server, slam_toolbox, amcl

---

### **Root Level**
- **build.sh** - Script de build
- **boxes_world.sdf** - Copie du monde (à ignorer, cf src/robot_description/models/myWorld/)
- **launch_complete.sh** - Script shell ancien (remplacé par restart_sim_with_map.launch.py)

---

## 🚀 Commandes Importantes

### **1. Setup Initial (une fois)**
```bash
# Source ROS2
source /opt/ros/humble/setup.bash

# Aller au workspace
cd /home/korit/ROS2_4wheel_autonomous_robot

# Build complet
colcon build --symlink-install

# Source install
source install/setup.bash
```

### **2. Lancer Simulation Complète (COMMANDE PRINCIPALE)**
```bash
source /opt/ros/humble/setup.bash
source /home/korit/ROS2_4wheel_autonomous_robot/install/setup.bash
ros2 launch robot_nav restart_sim_with_map.launch.py
```

**Ce qui se lance:**
- Gazebo (gzserver + gzclient) avec robot BMW
- RViz avec carte + robot + LaserScan
- map_server avec sdf_generated_map.yaml
- AMCL (localization)
- lifecycle_manager

**Options:**
```bash
# Désactiver localization (map_server/AMCL)
ros2 launch robot_nav restart_sim_with_map.launch.py use_localization:=false

# Sinon, défaut est true (localization activée)
```

### **3. Lancer Simulation sans Localization (DEBUG)**
```bash
source /opt/ros/humble/setup.bash
source /home/korit/ROS2_4wheel_autonomous_robot/install/setup.bash
ros2 launch robot_description launch_sim.launch.py
```

**Ce qui se lance:**
- Gazebo + robot
- RViz

---

## 🔧 Vérification Topics & Frames

### **Vérifier topics publiés**
```bash
# Liste tous les topics
ros2 topic list

# Écouter LaserScan
ros2 topic echo /scan --once

# Écouter odométrie
ros2 topic echo /odom --once

# Écouter camera
ros2 topic echo /camera1/image_raw --once

# Écouter map
ros2 topic echo /map --once
```

### **Vérifier TF frames**
```bash
# Visualiser arborescence
ros2 run tf2_tools view_frames.py

# Écouter transformations
ros2 topic echo /tf

# Checker frame map→odom
ros2 run tf2_ros tf2_echo map odom
```

### **Diagnostic**
```bash
# Status noeuds
ros2 node list

# Info package
ros2 pkg list | grep robot_

# Info service localization
ros2 service list | grep amcl
```

---

## 📊 Paramètres Clés Modifiés

### **LiDAR (src/robot_description/models/myCar/)**

**lidar.xacro:**
- `min_range: 0.01m` (détecte objets très proches)
- `max_range: 5.5m` (murs à ~4m max)
- `samples: 360` (résolution 1° par sample)
- `update_rate: 10Hz` (publie 10 fois/sec)
- Topic: `/scan` via plugin `libgazebo_ros_ray_sensor.so`

**BMW.urdf:**
- Copie cohérente des paramètres LiDAR (min/max synchronisés)

### **Gazebo World (src/robot_description/models/myWorld/boxes_world.sdf)**
- Murs: z∈[0, 3m] (z=0 crucial pour LiDAR minimum range)
- Sol: ground_plane à z=0
- Furniture: boîtes de test

### **RViz Config (src/robot_description/rviz/sim_map.config.rviz)**
- `Fixed Frame: map` (carte statique affichée)
- LaserScan QoS: `Best Effort` (match Gazebo publisher)
- Map QoS: `Reliable` (map_server publie en Reliable)
- Filter sizes: 100 (évite queue overflow)

### **Map Server (src/robot_slam/launch/amcl.launch.py)**
- Carte: `sdf_generated_map.yaml`
- Résolution: 0.02 m/cell
- Origine: [-8, -8, 0]

---

## 🐛 Débogage & Problèmes Courants

### **Problème: Map n'apparaît pas dans RViz**
**Cause:** Frame `map` n'existe pas
- Vérifier que map_server lancé: `ros2 node list | grep map_server`
- Vérifier `use_localization=true` dans restart_sim_with_map.launch.py
- RViz config: vérifier `Fixed Frame: map` dans sim_map.config.rviz

### **Problème: LaserScan not visible**
**Causes possibles:**
1. QoS RViz: doit être `Best Effort` (Gazebo publie en Best Effort)
2. Filter size: augmenter à 100 pour éviter drop
3. Topic remap: vérifier `/scan` active avec `ros2 topic echo /scan`

### **Problème: Robot n'apparaît pas**
**Causes possibles:**
1. BMW.urdf not loaded: vérifier `urdf_file` dans gazebo.launch.py
2. RobotModel display: vérifier `/robot_description` topic
3. Spawn failed: voir logs spawn_entity.py

### **Problème: Sessions dupliquées**
**Solution:** Utiliser `restart_sim_with_map.launch.py` (cleanup auto)
```bash
# Ou cleanup manuel
pkill -x gzserver
pkill -x gzclient
pkill -x rviz2
pkill -x map_server
pkill -x amcl
```

---

## 📦 Dépendances ROS2

```
robot_description:
  - geometry_msgs
  - sensor_msgs
  - tf2_ros
  - rviz2
  - gazebo_ros

robot_nav:
  - robot_description
  - robot_slam
  - launch
  - nav2_core

robot_slam:
  - nav2_map_server
  - slam_toolbox
  - nav2_amcl
```

---

## 🎯 Workflow Typique

```bash
# 1. Setup
source /opt/ros/humble/setup.bash
cd ~/ROS2_4wheel_autonomous_robot
colcon build --symlink-install
source install/setup.bash

# 2. Lancer simulation
ros2 launch robot_nav restart_sim_with_map.launch.py

# 3. Dans autre terminal: tester topics
ros2 topic list
ros2 topic echo /scan --once
ros2 topic echo /odom --once

# 4. Dans Gazebo/RViz:
#    - Robot apparaît en Gazebo
#    - Carte + robot + points laser rouges en RViz
#    - AMCL localize robot dans carte

# 5. Navigation (optionnel, futur):
# ros2 launch nav2_bringup navigation_launch.py use_sim_time:=true
```

---

## 📝 Notes pour Développement

### **À faire après cette version:**
1. Tester navigation autonome (Nav2 + goal poses)
2. Implémenter fall detection logic (capteurs supplémentaires ou ML)
3. Optimiser SLAM pour cartographie meilleure
4. Tester sur robot réel (passage sim→réel)

### **Fichiers à éviter de modifier:**
- `BMW.urdf.xacro` (généré automatiquement)
- Maps pgm (générées par SLAM)
- `build/`, `install/`, `log/` (build outputs)

### **Fichiers prioritaires à connaître:**
1. `src/robot_nav/launch/restart_sim_with_map.launch.py` - Main launch
2. `src/robot_description/rviz/sim_map.config.rviz` - RViz config
3. `src/robot_description/models/myCar/lidar.xacro` - LiDAR params
4. `src/robot_description/models/myWorld/boxes_world.sdf` - Environment

---

## 📞 Git Info

**Branche actuelle:** `ros_fall`

**Pour récupérer cette branche:**
```bash
git clone https://github.com/ikram-sm/fall_detection.git
cd fall_detection
git checkout ros_fall
```

**Pour contribuer:**
```bash
# Sur ros_fall branch
git add .
git commit -m "Feature: description"
git push origin ros_fall
```

---

**Dernière mise à jour:** 2026-05-17  
**Auteur:** ROS2 Development Team  
**Status:** ✅ Simulation fonctionnelle, LiDAR optimisé, Map publiée
