import numpy as np
import pandas as pd
from filterpy.kalman import UnscentedKalmanFilter, MerweScaledSigmaPoints
from pyproj import Transformer

# ==========================================
# 1. CONFIGURATION DES COORDONNÉES
# ==========================================
to_meters = Transformer.from_crs("epsg:4326", "epsg:32631", always_xy=True)
to_degrees = Transformer.from_crs("epsg:32631", "epsg:4326", always_xy=True)

def wrap_angle(a):
    return (a + np.pi) % (2 * np.pi) - np.pi

# ==========================================
# 2. MODÈLES MATHÉMATIQUES UKF
# ==========================================
def fx_ukf(x, dt, u):
    px, py, v, th = x
    a, w = u
    new_v = max(0, v + a * dt)
    return np.array([
        px + v * dt * np.cos(th),
        py + v * dt * np.sin(th),
        new_v,
        wrap_angle(th + w * dt)
    ])

def hx_ukf(x):
    return np.array([x[0], x[1]])

# ==========================================
# 3. CHARGEMENT ET PRÉPARATION
# ==========================================
df_gps = pd.read_csv('gps.csv')
df_imu = pd.read_csv('imu.csv')

x_m, y_m = to_meters.transform(df_gps['lon'].values, df_gps['lat'].values)
df_gps['x_int'], df_gps['y_int'] = x_m, y_m

df_gps['source'] = 'GPS'
df_imu['source'] = 'IMU'

df_fusion = pd.concat([df_gps, df_imu]).sort_values('timestamp').reset_index(drop=True)

# ==========================================
# 4. CONFIGURATION DU FILTRE
# ==========================================
points = MerweScaledSigmaPoints(n=4, alpha=0.1, beta=2., kappa=0)
ukf = UnscentedKalmanFilter(dim_x=4, dim_z=2, dt=0.1, fx=fx_ukf, hx=hx_ukf, points=points)

ukf.R = np.diag([100.0, 100.0]) 
ukf.Q = np.diag([0.0001, 0.0001, 0.01, 0.0001])

# --- INITIALISATION ---
ukf.x = np.array([df_gps['x_int'].iloc[0], df_gps['y_int'].iloc[0], 0.0, 0.0])
ukf.P *= 0.1

# On définit le temps de départ officiel comme celui du premier GPS
first_gps_time = df_gps['timestamp'].iloc[0]

# ==========================================
# 5. BOUCLE DE FUSION
# ==========================================
results = []
last_t = first_gps_time # On initialise le temps sur le 1er GPS

for i in range(len(df_fusion)):
    row = df_fusion.iloc[i]
    
    # --- AJOUT : SÉCURITÉ DE DÉMARRAGE ---
    # Si la donnée arrive avant le premier point GPS, on l'ignore.
    if row['timestamp'] < first_gps_time:
        continue
    
    dt = max(1e-6, row['timestamp'] - last_t)
    last_t = row['timestamp']
    
    if row['source'] == 'IMU':
        ukf.predict(dt=dt, u=np.array([row['accel'], row['gyro']]))
    else:
        ukf.update(np.array([row['x_int'], row['y_int']]))
    
    lon_out, lat_out = to_degrees.transform(ukf.x[0], ukf.x[1])
    
    results.append({
        'timestamp': row['timestamp'],
        'latitude': lat_out,
        'longitude': lon_out,
        'vitesse_ms': ukf.x[2]
    })

# ==========================================
# 6. EXPORTATION
# ==========================================
pd.DataFrame(results).to_csv('resultat_final_gps.csv', index=False)
print("Fichier généré. Données pré-GPS ignorées avec succès.")