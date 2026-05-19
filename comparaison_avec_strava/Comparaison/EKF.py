import pandas as pd
import numpy as np

# Constantes 
R_TERRE = 6_371_000.0  
G = 9.80665


def fusion(gnss, imu):
    df_gnss = pd.read_csv(gnss)
    df_imu = pd.read_csv(imu)
    df_gnss = df_gnss.sort_values("Timestamp").reset_index(drop=True)
    df_imu = df_imu.sort_values("Timestamp").reset_index(drop=True)
    df_gnss['_gnss_ts'] = df_gnss['Timestamp']
    fusion = pd.merge_asof(df_imu, df_gnss, on='Timestamp', direction="backward", tolerance=1.0, suffixes=("_imu", "_gnss"))
    fusion['update'] = fusion['_gnss_ts'] != fusion['_gnss_ts'].shift(1)
    fusion.loc[fusion["_gnss_ts"].isna(), "update"] = False
    fusion["dt"] = fusion["Timestamp"].diff().fillna(0.0)
    imu_cols  = ["Accel X", "Accel Y", "Accel Z", "Gyro X", "Gyro Y", "Gyro Z"]
    gnss_cols = ["Latitude", "Longitude", "Altitude"]
    df_final = fusion[["Timestamp"] + imu_cols + gnss_cols + ["update", "dt"]]
    return df_final
    


class EKF:
    def __init__(self, x0, P0, Q_diag, R_diag):
        self.x = x0.astype(float)
        self.P = P0.astype(float)
        self.Q = np.diag(Q_diag)
        self.R = np.diag(R_diag)
    def _rot_corps_nav(self, r, p, y):
        """Matrice de rotation du repère Corps (Robot) vers Navigation (Nord/Est/Bas)"""
        cr, sr = np.cos(r), np.sin(r)
        cp, sp = np.cos(p), np.sin(p)
        cy, sy = np.cos(y), np.sin(y)
        return np.array([
            [cy*cp, cy*sp*sr - sy*cr, cy*sp*cr + sy*sr],
            [sy*cp, sy*sp*sr + cy*cr, sy*sp*cr - cy*sr],
            [-sp,   cp*sr,            cp*cr]
        ])
    
    def _predict_state(self, x, acc, gyr, dt):
        """Fonction auxiliaire : prédit l'état à partir d'un état donné (utile pour la jacobienne)"""
        lat, lon, alt, vN, vE, vD, roll, pitch, yaw = x
        omega = np.radians(gyr)
        new_roll = roll + omega[0] * dt
        new_pitch = pitch + omega[1] * dt
        new_yaw = yaw + omega[2] * dt

        R_cn = self._rot_corps_nav(roll, pitch, yaw)
        acc_body = acc * G
        acc_ned = R_cn @ acc_body
        acc_ned[2] -= G
        new_vN = vN + acc_ned[0] * dt
        new_vE = vE + acc_ned[1] * dt
        new_vD = vD + acc_ned[2] * dt

        lat_rad = np.radians(lat)
        new_lat = lat + (vN * dt) / R_TERRE * (180.0 / np.pi)
        new_lon = lon + (vE * dt) / (R_TERRE * np.cos(lat_rad)) * (180.0 / np.pi)
        new_alt = alt - vD * dt

        return np.array([new_lat, new_lon, new_alt, new_vN, new_vE, new_vD,
                        new_roll, new_pitch, new_yaw])

    def predict(self, acc, gyr, dt):

        # Sauvegarde de l'état ancien
        x_old = self.x.copy()
        lat, lon, alt, vN, vE, vD, roll, pitch, yaw = x_old

        omega = np.radians(gyr)
        new_roll = roll + omega[0] * dt
        new_pitch = pitch + omega[1] * dt
        new_yaw = yaw + omega[2] * dt

        # ---- 2. Projection de l'accélération dans le repère NED ----
        R_cn = self._rot_corps_nav(roll, pitch, yaw)
        acc_body = acc * G
        acc_ned = R_cn @ acc_body
        acc_ned[2] -= G

        new_vN = vN + acc_ned[0] * dt
        new_vE = vE + acc_ned[1] * dt
        new_vD = vD + acc_ned[2] * dt

        # ---- 3. Mise à jour des positions (avec anciennes vitesses) ----
        lat_rad = np.radians(lat)
        new_lat = lat + (vN * dt) / R_TERRE * (180.0 / np.pi)
        new_lon = lon + (vE * dt) / (R_TERRE * np.cos(lat_rad)) * (180.0 / np.pi)
        new_alt = alt - vD * dt

        # Nouvel état
        self.x = np.array([new_lat, new_lon, new_alt, new_vN, new_vE, new_vD,
                        new_roll, new_pitch, new_yaw])

        # ---- 4. Calcul de la jacobienne F par différences finies ----
        eps = 1e-8
        F = np.zeros((9, 9))
        for i in range(9):
            x_pert = x_old.copy()
            x_pert[i] += eps
            x_new_pert = self._predict_state(x_pert, acc, gyr, dt)
            F[:, i] = (x_new_pert - self.x) / eps

        # ---- 5. Propagation de la covariance ----
        self.P = F @ self.P @ F.T + self.Q



    def update(self, z):
        """Etape B : Correction avec le GPS"""
        H = np.zeros((3, 9))
        H[:3, :3] = np.eye(3)
        z_pred = self.x[:3]
        y = z - z_pred
        
        S = H @ self.P @ H.T + self.R
            # ---- Test de Mahalanobis pour détecter les GPS aberrants ----
        # Distance de Mahalanobis : D² = y^T * S^{-1} * y
        # On utilise try/except au cas où S est mal conditionnée
        try:
            inv_S = np.linalg.inv(S)
            D2 = y @ inv_S @ y          # scalaire
            D = np.sqrt(D2)             # distance de Mahalanobis
            
            # Seuil choisi : 4.0 pour 3 degrés de liberté (probabilité > 99.9%)
            # Tu peux ajuster ce seuil (plus petit = plus sévère, plus grand = plus tolérant)
            MAHALANOBIS_THRESHOLD = 4.0
            if D > MAHALANOBIS_THRESHOLD:
                # Mesure aberrante : on ne fait pas la correction
                # Optionnel : imprimer un avertissement pour voir la fréquence des rejets
                print(f"GPS aberrant rejeté (D={D:.2f})")
                return
        except np.linalg.LinAlgError:
            # Si la matrice S n'est pas inversible, on ignore le test et on applique la correction
            pass
        
        K = self.P @ H.T @ np.linalg.inv(S)
        
        self.x = self.x + K @ y
        self.P = (np.eye(9) - K @ H) @ self.P


def lancer_ekf(df):
    idx_first_gps = df[df['update'] == True].index[0]
    l0 = df.loc[idx_first_gps]
    x0 = np.array([l0['Latitude'], l0['Longitude'], l0['Altitude'], 0, 0, 0, 0, 0, 0])
    
    P0 = np.eye(9) * 0.1
    Q_diag = [1e-7, 1e-7, 1e-3, 1e-3, 1e-3, 1e-3, 1e-4, 1e-4, 1e-4]
    R_diag = [1e-6, 1e-6, 1.0] 
    
    filtre = EKF(x0, P0, Q_diag, R_diag)
    res = []
    
    for _, l in df.iterrows():
        dt = l['dt']
        if dt <= 0: continue
        
        acc = np.array([l['Accel X'], l['Accel Y'], l['Accel Z']])
        gyr = np.array([l['Gyro X'], l['Gyro Y'], l['Gyro Z']])
        
        filtre.predict(acc, gyr, dt)
        
        if l['update']:
            z = np.array([l['Latitude'], l['Longitude'], l['Altitude']])
            filtre.update(z)
            
        res.append(np.concatenate([[l['Timestamp']], filtre.x.copy()]))
        
    cols = ['Timestamp', 'Latitude', 'Longitude', 'Altitude', 'Vitesse_N', 'Vitesse_E', 'Vitesse_B', 'Roll', 'pitch', 'Yaw']
    return pd.DataFrame(res, columns=cols)[['Timestamp','Latitude','Longitude']]


if __name__ == "__main__":
    df_fusion = fusion("resultats_test/GNSS_2_104_500_104_bg.csv", "resultats_test/IMU_2_104_500_104_bg.csv")
    df_fin = lancer_ekf(df_fusion)
    df_fin.to_csv("ekf_result.csv", index=False)
    print(" ekf_result.csv généré !! ")