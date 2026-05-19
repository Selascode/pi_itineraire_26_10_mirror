import pandas as pd
import numpy as np


# =========================
# Constantes
# =========================
R_TERRE = 6_371_000.0
G = 9.80665


# =========================
# Fusion IMU + GNSS
# =========================
def fusion(gnss, imu):

    df_gnss = pd.read_csv(gnss)
    df_imu = pd.read_csv(imu)

    df_gnss = df_gnss.sort_values("Timestamp").reset_index(drop=True)
    df_imu = df_imu.sort_values("Timestamp").reset_index(drop=True)

    # Sauvegarde timestamp GPS réel
    df_gnss["_gnss_ts"] = df_gnss["Timestamp"]

    # Associe à chaque IMU le dernier GPS connu
    fusion = pd.merge_asof(
        df_imu,
        df_gnss,
        on="Timestamp",
        direction="backward",
        tolerance=1.0,
        suffixes=("_imu", "_gnss")
    )

    # Nouveau GPS disponible ?
    fusion["update"] = fusion["_gnss_ts"] != fusion["_gnss_ts"].shift(1)

    fusion.loc[fusion["_gnss_ts"].isna(), "update"] = False

    # Delta temps
    fusion["dt"] = fusion["Timestamp"].diff().fillna(0.0)

    imu_cols = [
        "Accel X",
        "Accel Y",
        "Accel Z",
        "Gyro X",
        "Gyro Y",
        "Gyro Z"
    ]

    gnss_cols = [
        "Latitude",
        "Longitude",
        "Altitude"
    ]

    df_final = fusion[
        ["Timestamp"] +
        imu_cols +
        gnss_cols +
        ["update", "dt"]
    ]

    return df_final


# =========================
# EKF
# =========================
class EKF:

    def __init__(self, x0, P0, Q_diag, R_diag):

        self.x = x0.astype(float)

        self.P = P0.astype(float)

        self.Q = np.diag(Q_diag)

        self.R = np.diag(R_diag)

    # -------------------------
    # Rotation Corps -> NED
    # -------------------------
    def _rot_corps_nav(self, r, p, y):

        cr, sr = np.cos(r), np.sin(r)
        cp, sp = np.cos(p), np.sin(p)
        cy, sy = np.cos(y), np.sin(y)

        return np.array([
            [cy * cp,
             cy * sp * sr - sy * cr,
             cy * sp * cr + sy * sr],

            [sy * cp,
             sy * sp * sr + cy * cr,
             sy * sp * cr - cy * sr],

            [-sp,
             cp * sr,
             cp * cr]
        ])

    # -------------------------
    # Fonction auxiliaire
    # -------------------------
    def _predict_state(self, x, acc, gyr, dt):

        lat, lon, alt, vN, vE, vD, roll, pitch, yaw = x

        omega = np.radians(gyr)

        new_roll = roll + omega[0] * dt
        new_pitch = pitch + omega[1] * dt
        new_yaw = yaw + omega[2] * dt

        # Projection accélération
        R_cn = self._rot_corps_nav(roll, pitch, yaw)

        acc_body = acc * G

        acc_ned = R_cn @ acc_body

        acc_ned[2] -= G

        # Vitesses
        new_vN = vN + acc_ned[0] * dt
        new_vE = vE + acc_ned[1] * dt
        new_vD = vD + acc_ned[2] * dt

        # Position
        lat_rad = np.radians(lat)

        new_lat = lat + (
            (vN * dt) / R_TERRE
        ) * (180.0 / np.pi)

        new_lon = lon + (
            (vE * dt) /
            (R_TERRE * np.cos(lat_rad))
        ) * (180.0 / np.pi)

        new_alt = alt - vD * dt

        return np.array([
            new_lat,
            new_lon,
            new_alt,
            new_vN,
            new_vE,
            new_vD,
            new_roll,
            new_pitch,
            new_yaw
        ])

    # -------------------------
    # Prediction EKF
    # -------------------------
    def predict(self, acc, gyr, dt):

        # Protection
        if dt <= 0:
            return

        # Sauvegarde état précédent
        x_old = self.x.copy()

        lat, lon, alt, vN, vE, vD, roll, pitch, yaw = x_old

        # Gyroscope
        omega = np.radians(gyr)

        new_roll = roll + omega[0] * dt
        new_pitch = pitch + omega[1] * dt
        new_yaw = yaw + omega[2] * dt

        # Projection accélération
        R_cn = self._rot_corps_nav(roll, pitch, yaw)

        acc_body = acc * G

        acc_ned = R_cn @ acc_body

        # Retrait gravité
        acc_ned[2] -= G

        # Intégration vitesse
        new_vN = vN + acc_ned[0] * dt
        new_vE = vE + acc_ned[1] * dt
        new_vD = vD + acc_ned[2] * dt

        # Intégration position
        lat_rad = np.radians(lat)

        new_lat = lat + (
            (vN * dt) / R_TERRE
        ) * (180.0 / np.pi)

        new_lon = lon + (
            (vE * dt) /
            (R_TERRE * np.cos(lat_rad))
        ) * (180.0 / np.pi)

        new_alt = alt - vD * dt

        # Nouvel état
        self.x = np.array([
            new_lat,
            new_lon,
            new_alt,
            new_vN,
            new_vE,
            new_vD,
            new_roll,
            new_pitch,
            new_yaw
        ])

        # Jacobienne numérique
        eps = 1e-8

        F = np.zeros((9, 9))

        for i in range(9):

            x_pert = x_old.copy()

            x_pert[i] += eps

            x_new_pert = self._predict_state(
                x_pert,
                acc,
                gyr,
                dt
            )

            F[:, i] = (
                x_new_pert - self.x
            ) / eps

        # Propagation covariance
        self.P = F @ self.P @ F.T + self.Q

    # -------------------------
    # Correction GPS
    # -------------------------
    def update(self, z):

        H = np.zeros((3, 9))

        H[:3, :3] = np.eye(3)

        z_pred = self.x[:3]

        y = z - z_pred

        S = H @ self.P @ H.T + self.R

        # -------------------------
        # Rejet Mahalanobis
        # -------------------------
        try:
            #//TODO
            inv_S = np.linalg.inv(S)

            D2 = y @ inv_S @ y

            D = np.sqrt(D2)

            MAHALANOBIS_THRESHOLD = 4.0

            if D > MAHALANOBIS_THRESHOLD:

                print(f"GPS aberrant rejeté (D={D:.2f})")

                return False

        except np.linalg.LinAlgError:

            pass

        # Gain de Kalman
        K = self.P @ H.T @ np.linalg.inv(S)

        # Correction état
        self.x = self.x + K @ y

        # Correction covariance
        self.P = (
            np.eye(9) - K @ H
        ) @ self.P

        return True


# =========================
# Lancement EKF
# =========================
def lancer_ekf(df):

    # Premier GPS valide
    idx_first_gps = df[df["update"] == True].index[0]

    l0 = df.loc[idx_first_gps]

    # Etat initial
    x0 = np.array([
        l0["Latitude"],
        l0["Longitude"],
        l0["Altitude"],
        0,
        0,
        0,
        0,
        0,
        0
    ])

    # Covariance initiale
    P0 = np.eye(9) * 0.1

    # Bruit processus
    Q_diag = [
        1e-7,
        1e-7,
        1e-3,
        1e-3,
        1e-3,
        1e-3,
        1e-4,
        1e-4,
        1e-4
    ]

    # Bruit GPS
    R_diag = [
        1e-6,
        1e-6,
        1.0
    ]

    filtre = EKF(
        x0,
        P0,
        Q_diag,
        R_diag
    )

    res = []

    last_ts = None

    # =========================
    # Boucle principale
    # =========================
    for _, l in df.iterrows():

        # On ne garde que les timestamps GPS
        if not l["update"]:
            continue

        ts = l["Timestamp"]

        # Premier point
        if last_ts is None:

            res.append([
                ts,
                filtre.x[0],
                filtre.x[1]
            ])

            last_ts = ts

            continue

        # Delta temps
        dt = ts - last_ts

        # Protection timestamps aberrants
        if dt <= 0 or dt > 5:
            continue

        # IMU
        acc = np.array([
            l["Accel X"],
            l["Accel Y"],
            l["Accel Z"]
        ])

        gyr = np.array([
            l["Gyro X"],
            l["Gyro Y"],
            l["Gyro Z"]
        ])

        # Prediction
        filtre.predict(acc, gyr, dt)

        # GPS
        z = np.array([
            l["Latitude"],
            l["Longitude"],
            l["Altitude"]
        ])

        # Correction
        filtre.update(z)

        # Sauvegarde
        res.append([
            ts,
            filtre.x[0],
            filtre.x[1]
        ])

        last_ts = ts

    cols = [
        "Timestamp",
        "Latitude",
        "Longitude"
    ]

    return pd.DataFrame(
        res,
        columns=cols
    )


# =========================
# MAIN
# =========================
if __name__ == "__main__":

    df_fusion = fusion(
        "gnss_test_balade.csv",
        "imu_test_balade.csv"
    )

    df_fin = lancer_ekf(df_fusion)

    df_fin.to_csv(
        "ekf_result.csv",
        index=False
    )

    print("ekf_result.csv généré !!")