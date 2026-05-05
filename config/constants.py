#====================================
# Constantes Lidar
#====================================

# Ports GPIO
PORT_LIDAR = "/dev/ttyUSB0"      # Port USB connecté au LiDAR

# Constantes de configuration du LiDAR
LIDAR_MIN_RANGE = 150                  # Portée minimale du LiDAR en mm
LIDAR_MAX_RANGE = 12000                # Portée maximale du LiDAR en mm

ACQUISITION_ROOT = 'data/'

DISPLAY_SIZE = (640, 480) # Taille d'affichage par défaut de la fenêtre

# Constantes de calibration
DIM_GRID = (6,7) # Dimension de la grille d'échecs (nombre de coins intérieurs par ligne et par colonne)
SQUARE_SIZE = 20 # Taille du carré en mm

#====================================
# Constantes IMU
#====================================

# Adresses I2C et USB des composants
LSM6DSO_ADDR = ...               # Adresse I2C du capteur LSM6DSO (Accéléromètre/Gyroscope)
LIS3MDL_ADDR = ...               # Adresse I2C du capteur LIS3MDL (Magnétomètre)

# Constantes des registres de configuration de l'IMU
CTRL1_XL = ...                   # Registre de configuration de l'accéléromètre
CTRL2_G = ...                    # Registre de configuration du gyroscope
OUTX_L_A = ...                   # Registre de lecture de l'accéléromètre
OUTX_L_G = ...                   # Registre de lecture du gyroscope

# Mappages des fréquences (Hz) pour l'accéléromètre
CONFIG_XL_FREQ = ...

# Mappages des plages (full-scale range) pour l'accéléromètre
CONFIG_XL_RANGE = ...

# Sensibilités des capteurs pour conversion des données brutes en unités physiques
CONFIG_XL_SENSITIVITY = ...

# Mappages des fréquences (Hz) pour le gyroscope
CONFIG_G_FREQ = ...

# Mappages des plages (full-scale range) pour le gyroscope
CONFIG_G_RANGE = ...

# Sensibilités des capteurs pour conversion des données brutes en unités physiques
CONFIG_G_SENSITIVITY = ...