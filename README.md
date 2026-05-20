# PI Itinéraire 


## Partie 2 

### Fonctionnalité 1
Système de navigation par itinéraire sur Raspberry Pi. Le programme guide un utilisateur vers une cible GPS, signale l'arrivée dans la zone via buzzer, puis valide la balise par scan QR code.
--- 
### Fonctionnalité 2

--- 

#### Matériel requis

- Raspberry Pi avec Raspberry Pi OS
- Capteur GNSS (GPS)
- IMU (accéléromètre, gyroscope, magnétomètre — I2C)
- LiDAR RPLidar
- Caméra Raspberry Pi
- Bouton poussoir + buzzer + LEDs 

## Dépendances Python

**Runtime (sur le Raspberry Pi) :**

| Package | Import | Usage |
|---|---|---|
| `RPi.GPIO` | `RPi.GPIO` | Bouton, buzzer, LED |
| `smbus2` | `smbus` / `smbus2` | Communication I2C (IMU, GNSS) |
| `pyserial` | `serial` | LiDAR via port série |
| `picamera2` | `picamera2` | Caméra Raspberry Pi |
| `opencv-python` | `cv2` | Vidéo, détection QR, calibration |
| `numpy` | `numpy` | Calculs vectoriels/matriciels |
| `evdev` | `evdev` | Contrôleur de jeu via IMU |
| `RPLCD` | `RPLCD` | Écran LCD I2C |

**Postprocessing / visualisation :**

| Package | Import | Usage |
|---|---|---|
| `pandas` | `pandas` | Lecture et manipulation de CSV |
| `matplotlib` | `matplotlib` | Graphiques IMU / LiDAR |
| `folium` | `folium` | Cartes interactives HTML (GNSS) |

## Installation

```bash
python3 -m venv ~/env_capteurs
source ~/env_capteurs/bin/activate
pip install -r requirements.txt
export PYTHONPATH=~/Documents/pi_itineraire_26_10/:$PYTHONPATH
```

## Utilisation

**Navigation principale** (GNSS + IMU en temps réel) :
```bash
python3 main.py
```

**Rejouer une acquisition multi-capteurs** :
```bash
python3 scripts/example_multithreading_gnss_imu.py \
    --imu-csv data/IMU_2_104_500_104_gbg.csv \
    --gnss-csv data/GNSS_2_104_500_104_gbg.csv
```

**Scan LiDAR vers une cible** :
```bash
python3 scripts/lidar_scan_cible.py
```

**Traitement EKF d'IMU et GNSS** :
```bash
python3 postprocessing/ekf_fusion.py --gps data/donnee_gnss.csv \
                         --imu data/donnee_imu.csv \
                         --out results/traj.csv --map results/carte.html \
                         --no-plot
```

## Structure

```
pi_itineraire_26_10/
├── main.py               # Point d'entrée principal
├── navigation.py         # Logique de navigation GPS
├── data_logger.py        # Acquisition multi-capteurs en thread
├── config/               # Constantes et paramètres (adresses I2C, fréquences…)
├── core/                 # Algorithmes (position GNSS, fusion IMU, détection)
├── sensors/              # Drivers capteurs (GNSS, IMU, LIDAR, CAMERA)
├── utils/                # Périphériques GPIO (bouton, buzzer, LED, LCD, QR)
├── scripts/              # Scripts d'exemple et de test par capteur
├── postprocessing/       # Visualisation et analyse des données enregistrées
├── comparaison_avec_strava/ # Comparaison des traces avec Strava
├── data/                 # Fichiers CSV et GPX d'acquisition
└── results/              # Cartes HTML générées
```

## Configuration

Les adresses I2C, pins GPIO et paramètres capteurs sont dans [config/constants.py](config/constants.py) et [config/parameters.py](config/parameters.py).

## Auteurs

Selasi Maclean

