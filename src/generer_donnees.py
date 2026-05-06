import pandas as pd
import numpy as np

# --- CONFIGURATION ---
duration = 15.0       # Durée totale en secondes
freq_imu = 100        # 100 Hz (très précis)
freq_gps = 1          # 1 Hz (lent)
start_gps_at = 2.0    # Le GPS ne commence qu'après 2 secondes

t_imu = np.arange(0, duration, 1/freq_imu)
t_gps = np.arange(start_gps_at, duration, 1/freq_gps)

# --- 1. GÉNÉRATION DU MOUVEMENT (Simulation d'un "S") ---
# On simule une accélération constante et un virage qui change
accel = 0.5 * np.ones_like(t_imu) 
gyro = 0.5 * np.sin(t_imu * 0.5) # Le véhicule tourne à gauche puis à droite

df_imu = pd.DataFrame({
    'timestamp': t_imu,
    'accel': accel + np.random.normal(0, 0.05, len(t_imu)),
    'gyro': gyro + np.random.normal(0, 0.01, len(t_imu))
})

# --- 2. GÉNÉRATION DU GPS (Trajectoire de référence + Bruit) ---
# Coordonnées de départ (Paris)
lat0, lon0 = 48.8584, 2.2945

# Calcul d'une trajectoire courbe pour le GPS
lats = lat0 + 0.0005 * np.sin(t_gps * 0.4) + np.random.normal(0, 0.00002, len(t_gps))
lons = lon0 + 0.0002 * t_gps + np.random.normal(0, 0.00002, len(t_gps))

df_gps = pd.DataFrame({
    'timestamp': t_gps,
    'lat': lats,
    'lon': lons
})

# --- 3. SAUVEGARDE ---
df_imu.to_csv('imu.csv', index=False)
df_gps.to_csv('gps.csv', index=False)

print(f"Fichiers créés !")
print(f"L'IMU commence à t=0s")
print(f"Le GPS commence à t={start_gps_at}s (Le code doit ignorer les 2 premières secondes)")