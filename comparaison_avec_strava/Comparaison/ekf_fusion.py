"""
ekf_fusion.py  Ã¢â¬â  Fusion GPS/IMU par filtre de Kalman Ã©tendu (EKF)
==================================================================

Usage (ligne de commande)
--------------------------
    python3 ekf_fusion.py --gps data/gnss.csv --imu data/imu.csv
    python3 ekf_fusion.py --gps data/gnss.csv --imu data/imu.csv \
                         --out results/traj.csv --map results/carte.html \
                         --no-plot

Structure sougaitÃ© 
---------
    GeoUtils      - conversions lat/lon Ã¢â â coordonnÃ©es locales (m)
    EKFConfig     - dataclass regroupant tous les paramÃ¨tres (Q, R, P0Ã¢â¬Â¦)
    EKFModel      - Ã©quations d'Ã©tat et jacobiens
    EKFFilter     - moteur du filtre (predict / update / run)
    DataLoader    - chargement & prÃ©-traitement des CSV
    Plotter       - visualisations matplotlib
    MapExporter   - export carte Folium HTML
    main()        - point d'entrÃ©e CLI (argparse)
"""

from __future__ import annotations

import argparse
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

import folium
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd


# ============================================================
# GeoUtils
# ============================================================

class GeoUtils:
    """Conversions entre (latitude, longitude) et coordonnÃ©es locales (x, y) en mÃ¨tres."""

    EARTH_RADIUS = 6_378_137.0  # mÃ¨tres (WGS-84 Ã©quatorial)

    @staticmethod
    def latlon_to_xy(
        lat: np.ndarray,
        lon: np.ndarray,
        lat0: float,
        lon0: float,
    ) -> tuple[np.ndarray, np.ndarray]:
        """Projection plane locale (approximation valide sur quelques km)."""
        R = GeoUtils.EARTH_RADIUS
        lat_r  = np.deg2rad(lat)
        lon_r  = np.deg2rad(lon)
        lat0_r = np.deg2rad(lat0)
        lon0_r = np.deg2rad(lon0)
        x = (lon_r - lon0_r) * R * np.cos(lat0_r)
        y = (lat_r - lat0_r) * R
        return x, y

    @staticmethod
    def xy_to_latlon(
        x: np.ndarray,
        y: np.ndarray,
        lat0: float,
        lon0: float,
    ) -> tuple[np.ndarray, np.ndarray]:
        """Projection plane locale inverse."""
        R = GeoUtils.EARTH_RADIUS
        lat0_r = np.deg2rad(lat0)
        lat = lat0 + np.rad2deg(y / R)
        lon = lon0 + np.rad2deg(x / (R * np.cos(lat0_r)))
        return lat, lon

    @staticmethod
    def wrap_angle(a: float | np.ndarray) -> float | np.ndarray:
        """RamÃ¨ne un angle dans ]-Ãâ¬, Ãâ¬]."""
        return (a + np.pi) % (2 * np.pi) - np.pi


# ============================================================
# EKFConfig
# ============================================================

@dataclass
class EKFConfig:
    """
    Tous les hyperparamÃ¨tres du filtre EKF en un seul endroit.

    Attributs
    ---------
    Q : np.ndarray (5Ãâ5)
        Matrice de bruit de modÃ¨le [px, py, vx, vy, ÃÂ¸]. (combien le modÃ¨le se trompe Ã  pas de temps)
    R : np.ndarray (2Ãâ2)
        Matrice de bruit de mesure GPS [x, y]. (Erreurs de distance sur sa mesure // 5mÃÂ² -> millieu urbain)
    P0 : np.ndarray (5Ãâ5)
        Covariance initiale de l'Ã©tat. (Les incertitudes lors du dÃ©marage)
    dt_fallback : float
        Pas de temps utilisÃ© si dt Ã¢â°Â¤ 0 (en secondes).
    """

    Q: np.ndarray = field(default_factory=lambda: np.diag([
        0.1,
        0.1,
        1.0,
        1.0,
        np.deg2rad(5.0) ** 2,
    ]))

    R: np.ndarray = field(default_factory=lambda: np.diag([
        5.0 ** 2, #Ã  redÃ©terminer 
        5.0 ** 2,
    ]))

    P0: np.ndarray = field(default_factory=lambda: np.diag([
        0,
        0,#Les positions initiales 
        1.0,
        1.0, #Les vitesses de base (arbitraire)
        np.deg2rad(0) ** 2,#Cap initial
    ]))

    dt_fallback: float = 0.01 # Verifications de l'horodatage


# ============================================================
# EKFModel
# ============================================================

class EKFModel:
    """
    ModÃ¨le d'Ã©tat et jacobiens de l'EKF.

    Ãâ°tat  : x = [px, py, vx, vy, ÃÂ¸]
    EntrÃ©e: u = [ax_body, ay_body, Ãâ°z]
    Mesure: z = [px, py]  (GPS en coordonnÃ©es locales)
    """

    @staticmethod
    def f(x: np.ndarray, u: np.ndarray, dt: float) -> np.ndarray:
        """ModÃ¨le de transition non-linÃ©aire f(x, u, dt)."""
        px, py, vx, vy, th = x.flatten()
        ax_b, ay_b, wz = u

        # Rotation corps -> monde
        c, s = np.cos(th), np.sin(th)
        ax = c * ax_b - s * ay_b
        ay = s * ax_b + c * ay_b

        return np.array([
            [px + vx * dt + 0.5 * ax * dt ** 2],
            [py + vy * dt + 0.5 * ay * dt ** 2],
            [vx + ax * dt],
            [vy + ay * dt],
            [GeoUtils.wrap_angle(th + wz * dt)],
        ])

    @staticmethod
    def jacobian_F(x: np.ndarray, u: np.ndarray, dt: float) -> np.ndarray:
        """Jacobien Ã¢df/Ã¢dx (matrice 5Ãâ5)."""
        _, _, _, _, th = x.flatten()
        ax_b, ay_b, _ = u
        c, s = np.cos(th), np.sin(th)

        dax_dth = -s * ax_b - c * ay_b
        day_dth =  c * ax_b - s * ay_b

        F = np.eye(5)
        F[0, 2] = dt #Formule TD4
        F[1, 3] = dt
        F[0, 4] = 0.5 * dt ** 2 * dax_dth
        F[1, 4] = 0.5 * dt ** 2 * day_dth
        F[2, 4] = dt * dax_dth
        F[3, 4] = dt * day_dth
        return F

    @staticmethod
    def h(x: np.ndarray) -> np.ndarray:
        """ModÃ¨le de mesure GPS h(x) = [px, py]."""
        return np.array([[x[0, 0]], [x[1, 0]]])

    @staticmethod
    def jacobian_H() -> np.ndarray:
        """Jacobien Ã¢Ëâh/Ã¢Ëâx (matrice 2Ãâ5), constant ici."""
        H = np.zeros((2, 5))
        H[0, 0] = 1.0
        H[1, 1] = 1.0
        return H


# ============================================================
# EKFFilter
# ============================================================

class EKFFilter:
    """
    Moteur du filtre de Kalman Ã©tendu.

    ParamÃ¨tres
    ----------
    x0 : np.ndarray (5,)
        Ãâ°tat initial.
    config : EKFConfig
        ParamÃ¨tres du filtre.
    """

    def __init__(self, x0: np.ndarray, config: EKFConfig) -> None:
        self.x = x0.reshape(5, 1).copy()
        self.P = config.P0.copy()
        self.cfg = config
        self._H = EKFModel.jacobian_H() # constant Ã¢â â calculÃ© une seule fois

    def predict(self, u: np.ndarray, dt: float) -> None:
        """Ãâ°tape de prÃ©diction (propagation IMU)."""
        if dt <= 0:
            dt = self.cfg.dt_fallback
        F = EKFModel.jacobian_F(self.x, u, dt)
        self.x = EKFModel.f(self.x, u, dt)
        self.P = F @ self.P @ F.T + self.cfg.Q

    # ----------------------------------------------------------
    def update(self, z: np.ndarray) -> None:
        """Ãâ°tape de mise Ã  jour (correction GPS)."""
        z_pred = EKFModel.h(self.x)
        y = z - z_pred # innovation
        S = self._H @ self.P @ self._H.T + self.cfg.R
        K = self.P @ self._H.T @ np.linalg.inv(S)  # gain de Kalman
        self.x = self.x + K @ y
        self.P = (np.eye(5) - K @ self._H) @ self.P

    # ----------------------------------------------------------
    def run(
        self,
        imu_times: np.ndarray,
        imu_data: np.ndarray,
        gps_times: np.ndarray,
        gps_xy: np.ndarray,
        mahal_threshold: float = 4.0,  # seuil distance de Mahalanobis (chiÂ² Ã  2 ddl, 95% â 2.45)
    ) -> np.ndarray:
        """
        Boucle GPS-driven : le GPS est la source de vÃ©ritÃ©.

        Pour chaque intervalle [gps[k-1], gps[k]] :
          1. On applique en ordre chronologique toutes les prÃ©dictions IMU
             dont le timestamp tombe dans cet intervalle.
          2. On effectue une derniÃ¨re prÃ©diction partielle jusqu'Ã  t_gps[k]
             (avec la derniÃ¨re commande IMU connue) pour aligner l'Ã©tat.
          3. On applique la mise Ã  jour GPS, sauf si la distance de
             Mahalanobis dÃ©passe le seuil (mesure aberrante rejetÃ©e).

        Retourne
        --------
        traj : (M, 5)  un point estimÃ© par mesure GPS, pas par tick IMU.
        """
        traj        = []
        nb_updates  = 0   # compte les mises Ã  jour acceptÃ©es (pour activer Mahalanobis)
        imu_ptr     = 0   # pointeur courant dans le tableau IMU
        t_last      = gps_times[0]  # temps de la derniÃ¨re prÃ©diction appliquÃ©e

        for k in range(len(gps_times)):
            t_gps = gps_times[k]

            # -------------------------------------------------------
            # Ãtape 1 : propager toutes les mesures IMU dans ]t_last, t_gps]
            # -------------------------------------------------------
            while imu_ptr < len(imu_times) and imu_times[imu_ptr] <= t_gps:
                t_imu = imu_times[imu_ptr]
                dt    = t_imu - t_last
                if dt > 0:
                    self.predict(imu_data[imu_ptr], dt)
                t_last  = t_imu
                imu_ptr += 1

            # -------------------------------------------------------
            # Ãtape 2 : prÃ©diction rÃ©siduelle jusqu'au timestamp GPS exact
            # (comble l'Ã©cart si t_gps ne coÃ¯ncide pas avec un tick IMU)
            # -------------------------------------------------------
            dt_residuel = t_gps - t_last
            if dt_residuel > 0 and imu_ptr > 0:
                # On reconduit la derniÃ¨re commande IMU connue
                self.predict(imu_data[imu_ptr - 1], dt_residuel)
            t_last = t_gps

            # -------------------------------------------------------
            # Ãtape 3 : mise Ã  jour GPS avec filtre de Mahalanobis
            # -------------------------------------------------------
            z = gps_xy[k].reshape(2, 1)

            # Filtre de Mahalanobis â actif dÃ¨s que le filtre a convergÃ©
            # (on laisse les 3 premiÃ¨res mises Ã  jour sans rejet pour
            #  permettre l'initialisation de P)
            accepter = True
            if nb_updates >= 3:
                y  = z - self._H @ self.x
                S  = self._H @ self.P @ self._H.T + self.cfg.R
                try:
                    D2 = float(y.T @ np.linalg.inv(S) @ y)
                    if D2 > mahal_threshold ** 2:
                        accepter = False
                        print(
                            f"[EKFFilter] GPS k={k} rejetÃ© "
                            f"(DÂ²={D2:.2f} > seuil={mahal_threshold**2:.2f})"
                        )
                except np.linalg.LinAlgError:
                    pass  # S singuliÃ¨re â on accepte par sÃ©curitÃ©

            if accepter:
                self.update(z)
                nb_updates += 1

            # Un seul point enregistrÃ© par mesure GPS (M points au total)
            traj.append(self.x.flatten())

        return np.array(traj)
# ============================================================
# DataLoader
# ============================================================
 
class DataLoader:
    """
    Chargement et prÃ©-traitement des fichiers GPS et IMU.

    Colonnes attendues
    ------------------
    GPS : Timestamp, Latitude, Longitude
    IMU : Timestamp, Accel X, Accel Y, Gyro Z  (gyro en ÃÂ°/s)
    """

    GPS_COLS = ("Timestamp", "Latitude", "Longitude")
    IMU_COLS = ("Timestamp", "Accel X", "Accel Y", "Gyro Z")

    @classmethod
    def load(
        cls,
        gps_path: str | Path,
        imu_path: str | Path,
    ) -> tuple[pd.DataFrame, pd.DataFrame, float, float]:
        """
        Charge les CSV, normalise les timestamps et projette le GPS.

        Retourne
        --------
        gps : DataFrame avec colonnes supplÃ©mentaires x, y
        imu : DataFrame prÃ©-traitÃ©
        lat0, lon0 : origine de la projection locale
        """
        gps = pd.read_csv(gps_path)
        imu = pd.read_csv(imu_path)

        cls._check_columns(gps, cls.GPS_COLS, gps_path)
        cls._check_columns(imu, cls.IMU_COLS, imu_path)

        # Pour standiser les valeurs 
        gps["Timestamp"] = gps["Timestamp"] - gps["Timestamp"].iloc[0]
        imu["Timestamp"] = imu["Timestamp"] - imu["Timestamp"].iloc[0]

        # Projection locale
        lat0 = float(gps["Latitude"].iloc[0])
        lon0 = float(gps["Longitude"].iloc[0])
        gps["x"], gps["y"] = GeoUtils.latlon_to_xy(
            gps["Latitude"].values,
            gps["Longitude"].values,
            lat0, lon0,
        )

        # Gyro ÃÂ°/s Ã¢â â rad/s
        imu["Gyro Z"] = np.deg2rad(imu["Gyro Z"])

        return gps, imu, lat0, lon0

    @staticmethod
    def _check_columns(df: pd.DataFrame, required: tuple, path) -> None:
        missing = [c for c in required if c not in df.columns]
        if missing:
            raise ValueError(f"{path} : colonnes manquantes {missing}")


# ============================================================
# Plotter
# ============================================================

class Plotter:
    """Visualisations matplotlib des rÃ©sultats EKF."""

    @staticmethod
    def trajectory(gps: pd.DataFrame, traj: np.ndarray) -> None:
        """TracÃ© de la trajectoire GPS brute vs EKF."""
        fig, ax = plt.subplots(figsize=(8, 8))
        ax.plot(gps["x"], gps["y"], ".", alpha=0.4, label="GPS brut")
        ax.plot(traj[:, 0], traj[:, 1], linewidth=2, label="EKF")
        ax.set_xlabel("x (m)")
        ax.set_ylabel("y (m)")
        ax.set_title("Fusion GPS / IMU Ã¢â¬â EKF")
        ax.axis("equal")
        ax.grid(True)
        ax.legend()
        plt.tight_layout()

    @staticmethod
    def velocities(traj: np.ndarray) -> None:
        """TracÃ© des vitesses estimÃ©es."""
        fig, ax = plt.subplots(figsize=(10, 4))
        ax.plot(traj[:, 2], label="vx (m/s)")
        ax.plot(traj[:, 3], label="vy (m/s)")
        ax.set_title("Vitesses estimÃ©es")
        ax.grid(True)
        ax.legend()
        plt.tight_layout()

    @staticmethod
    def yaw(traj: np.ndarray) -> None:
        """TracÃ© du cap (yaw) estimÃ©."""
        fig, ax = plt.subplots(figsize=(10, 4))
        ax.plot(np.rad2deg(traj[:, 4]))
        ax.set_ylabel("Yaw (ÃÂ°)")
        ax.set_title("Orientation estimÃ©e (yaw)")
        ax.grid(True)
        plt.tight_layout()

    @staticmethod
    def show_all(gps: pd.DataFrame, traj: np.ndarray) -> None:
        """Affiche les trois graphiques."""
        Plotter.trajectory(gps, traj)
        Plotter.velocities(traj)
        Plotter.yaw(traj)
        plt.show()


# ============================================================
# MapExporter
# ============================================================

class MapExporter:
    """Export d'une carte Folium HTML superposant GPS brut et trajectoire EKF."""

    @staticmethod
    def export(
        gps: pd.DataFrame,
        traj: np.ndarray,
        lat0: float,
        lon0: float,
        output_path: str | Path,
    ) -> None:
        # Reconversion XY Ã  lat/lon pour la trajectoire EKF
        lat_ekf, lon_ekf = GeoUtils.xy_to_latlon(
            traj[:, 0], traj[:, 1], lat0, lon0
        )

        m = folium.Map(location=[lat0, lon0], zoom_start=18)
        
        raw_points = list(zip(gps["Latitude"], gps["Longitude"]))
        folium.PolyLine(raw_points, tooltip="GPS brut", weight=3, color="red").add_to(m)

        ekf_points = list(zip(lat_ekf.tolist(), lon_ekf.tolist()))
        folium.PolyLine(ekf_points, tooltip="EKF", weight=4, color="blue").add_to(m)

        folium.Marker(raw_points[0],  tooltip="DÃ©part",  icon=folium.Icon(color="green")).add_to(m)
        folium.Marker(raw_points[-1], tooltip="ArrivÃ©e", icon=folium.Icon(color="red")).add_to(m)

        output_path = Path(output_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        m.save(str(output_path))
        print(f"[MapExporter] Carte sauvegardÃe : {output_path}")


# ============================================================
# main point d'entrÃ©e CLI
# ============================================================

def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Fusion GPS/IMU par EKF",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    parser.add_argument("--gps",    required=True,  help="Chemin vers le CSV GPS")
    parser.add_argument("--imu",    required=True,  help="Chemin vers le CSV IMU")
    parser.add_argument("--out",    default=None,   help="Chemin de sortie CSV de la trajectoire")
    parser.add_argument("--map",    default=None,   help="Chemin de sortie HTML (carte Folium)")
    parser.add_argument("--out-latlon", default=None,   help="CSV leger [timestamp, latitude, longitude] aux instants GPS")
    parser.add_argument("--no-plot", action="store_true", help="DÃ©sactiver les graphiques matplotlib")

    parser.add_argument("--q-pos",  type=float, default=0.1,  help="Bruit modÃ¨le position (mÃÂ²)")
    parser.add_argument("--q-vel",  type=float, default=1.0,  help="Bruit modÃ¨le vitesse (mÃÂ²/sÃÂ²)")
    parser.add_argument("--q-yaw",  type=float, default=5.0,  help="Bruit modÃ¨le yaw (ÃÂ°)")
    parser.add_argument("--r-gps",  type=float, default=5.0,  help="Bruit mesure GPS (m)")

    return parser.parse_args()


def build_config(args: argparse.Namespace) -> EKFConfig:
    """Construit un EKFConfig Ã  partir des arguments CLI."""
    return EKFConfig(
        Q=np.diag([
            args.q_pos,
            args.q_pos,
            args.q_vel,
            args.q_vel,
            np.deg2rad(args.q_yaw) ** 2,
        ]),
        R=np.diag([args.r_gps ** 2, args.r_gps ** 2]),
    )


def run_pipeline(
    gps_path: str,
    imu_path: str,
    config: EKFConfig,
    output_csv: Optional[str] = None,
    output_map: Optional[str] = None,
    output_latlon: Optional[str] = None,
    show_plots: bool = True,
) -> np.ndarray:
    """
    Pipeline complet : chargement -> EKF -> exports.

    Utilisable en import Python sans passer par le CLI.

    Parametres
    ----------
    output_csv    : CSV principal [latitude, longitude, vx, vy, yaw_rad] -- M lignes GPS
    output_latlon : CSV leger    [timestamp, latitude, longitude]          -- M lignes GPS
    output_map    : carte Folium HTML

    Retourne
    --------
    traj : (M, 5)  trajectoire EKF en coordonnees locales [px, py, vx, vy, theta]
                   (M = nombre de mesures GPS, source de verite de la boucle)
    """
    # --- Chargement des donnees ------------------------------------
    print(f"[DataLoader] GPS : {gps_path}")
    print(f"[DataLoader] IMU : {imu_path}")
    gps, imu, lat0, lon0 = DataLoader.load(gps_path, imu_path)

    # --- Initialisation de l'etat sur le premier point GPS ---------
    x0 = np.array([
        gps["x"].iloc[0],
        gps["y"].iloc[0],
        0.0,  # vx
        0.0,  # vy
        0.0,  # theta
    ])

    ekf = EKFFilter(x0, config)

    imu_times = imu["Timestamp"].values
    imu_data  = imu[["Accel X", "Accel Y", "Gyro Z"]].values  # (N, 3)
    gps_times = gps["Timestamp"].values
    gps_xy    = gps[["x", "y"]].values                        # (M, 2)

    print("[EKFFilter] Traitement en cours...")
    traj = ekf.run(imu_times, imu_data, gps_times, gps_xy)
    print(f"[EKFFilter] Termine -- {len(traj)} points estimes (1 par mesure GPS).")

    # --- Conversion coordonnees locales -> lat/lon ------------------
    # L'etat interne reste en (x, y) metriques ; seule la sortie est geographique.
    lat_traj, lon_traj = GeoUtils.xy_to_latlon(
        traj[:, 0], traj[:, 1], lat0, lon0
    )

    # --- Export CSV principal : lat/lon + dynamique ----------------
    if output_csv:
        out = Path(output_csv)
        out.parent.mkdir(parents=True, exist_ok=True)
        df_out = pd.DataFrame({
            "latitude":  lat_traj,
            "longitude": lon_traj,
            "vx":        traj[:, 2],
            "vy":        traj[:, 3],
            "yaw_rad":   traj[:, 4],
        })
        df_out.to_csv(out, index=False)
        print(f"[DataLoader] Trajectoire sauvegardee : {out}")

    # --- Export CSV leger : timestamp + lat/lon seulement ----------
    if output_latlon:
        out_ll = Path(output_latlon)
        out_ll.parent.mkdir(parents=True, exist_ok=True)
        df_ll = pd.DataFrame({
            "timestamp": gps_times,   # M timestamps GPS (secondes relatives, t=0 au depart)
            "latitude":  lat_traj,
            "longitude": lon_traj,
        })
        df_ll.to_csv(out_ll, index=False)
        print(f"[DataLoader] CSV lat/lon sauvegarde : {out_ll}")

    # --- Export carte Folium ---------------------------------------
    if output_map:
        MapExporter.export(gps, traj, lat0, lon0, output_map)

    # --- Visualisations matplotlib ---------------------------------
    if show_plots:
        Plotter.show_all(gps, traj)

    return traj


def main() -> None:
    args = parse_args()
    config = build_config(args)
    run_pipeline(
        gps_path      = args.gps,
        imu_path      = args.imu,
        config        = config,
        output_csv    = args.out,
        output_map    = args.map,
        output_latlon = args.out_latlon,
        show_plots    = not args.no_plot,
    )


if __name__ == "__main__":
    main()