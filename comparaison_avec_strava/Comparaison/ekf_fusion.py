"""
ekf_fusion.py  —  Fusion GPS/IMU par filtre de Kalman étendu (EKF)
==================================================================

Usage (ligne de commande)
--------------------------
    python ekf_fusion.py --gps data/gnss.csv --imu data/imu.csv
    python ekf_fusion.py --gps data/gnss.csv --imu data/imu.csv \
                         --out results/traj.csv --map results/carte.html \
                         --no-plot

Structure
---------
    GeoUtils      – conversions lat/lon ↔ coordonnées locales (m)
    EKFConfig     – dataclass regroupant tous les paramètres (Q, R, P0…)
    EKFModel      – équations d'état et jacobiens
    EKFFilter     – moteur du filtre (predict / update / run)
    DataLoader    – chargement & pré-traitement des CSV
    Plotter       – visualisations matplotlib
    MapExporter   – export carte Folium HTML
    main()        – point d'entrée CLI (argparse)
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
    """Conversions entre (latitude, longitude) et coordonnées locales (x, y) en mètres."""

    EARTH_RADIUS = 6_378_137.0  # mètres (WGS-84 équatorial)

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
        """Ramène un angle dans ]-π, π]."""
        return (a + np.pi) % (2 * np.pi) - np.pi


# ============================================================
# EKFConfig
# ============================================================

@dataclass
class EKFConfig:
    """
    Tous les hyperparamètres du filtre EKF en un seul endroit.

    Attributs
    ---------
    Q : np.ndarray (5×5)
        Matrice de bruit de modèle [px, py, vx, vy, θ]. (combien le modèle se trompe à pas de temps)
    R : np.ndarray (2×2)
        Matrice de bruit de mesure GPS [x, y]. (Erreurs de distance sur sa mesure // 5m² -> millieu urbain)
    P0 : np.ndarray (5×5)
        Covariance initiale de l'état. (Les incertitudes lors du démarage)
    dt_fallback : float
        Pas de temps utilisé si dt ≤ 0 (en secondes).
    """

    Q: np.ndarray = field(default_factory=lambda: np.diag([
        0.1,
        0.1,
        1.0,
        1.0,
        np.deg2rad(5.0) ** 2,
    ]))

    R: np.ndarray = field(default_factory=lambda: np.diag([
        5.0 ** 2,
        5.0 ** 2,
    ]))

    P0: np.ndarray = field(default_factory=lambda: np.diag([
        0,
        0,#Les positions initiales 
        1.0,
        1.0, #Les vitesses de base
        np.deg2rad(0) ** 2,#Cap initial
    ]))

    dt_fallback: float = 0.01 # S'assurer que l'horodatage est bon


# ============================================================
# EKFModel
# ============================================================

class EKFModel:
    """
    Modèle d'état et jacobiens de l'EKF.

    État  : x = [px, py, vx, vy, θ]
    Entrée: u = [ax_body, ay_body, ωz]
    Mesure: z = [px, py]  (GPS en coordonnées locales)
    """

    @staticmethod
    def f(x: np.ndarray, u: np.ndarray, dt: float) -> np.ndarray:
        """Modèle de transition non-linéaire f(x, u, dt)."""
        px, py, vx, vy, th = x.flatten()
        ax_b, ay_b, wz = u
        
        c, s = np.cos(th), np.sin(th) # Rotation corps → monde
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
        """Jacobien ∂f/∂x (matrice 5×5)."""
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
        """Modèle de mesure GPS h(x) = [px, py]."""
        return np.array([[x[0, 0]], [x[1, 0]]])

    @staticmethod
    def jacobian_H() -> np.ndarray:
        """Jacobien ∂h/∂x (matrice 2×5), constant ici."""
        H = np.zeros((2, 5))
        H[0, 0] = 1.0
        H[1, 1] = 1.0
        return H


# ============================================================
# EKFFilter
# ============================================================

class EKFFilter:
    """
    Moteur du filtre de Kalman étendu.

    Paramètres
    ----------
    x0 : np.ndarray (5,)
        État initial.
    config : EKFConfig
        Paramètres du filtre.
    """

    def __init__(self, x0: np.ndarray, config: EKFConfig) -> None:
        self.x = x0.reshape(5, 1).copy()
        self.P = config.P0.copy()
        self.cfg = config
        self._H = EKFModel.jacobian_H()   # constant → calculé une seule fois

    def predict(self, u: np.ndarray, dt: float) -> None:
        """Étape de prédiction (propagation IMU)."""
        if dt <= 0:
            dt = self.cfg.dt_fallback
        F = EKFModel.jacobian_F(self.x, u, dt)
        self.x = EKFModel.f(self.x, u, dt)
        self.P = F @ self.P @ F.T + self.cfg.Q

    # ----------------------------------------------------------
    def update(self, z: np.ndarray) -> None:
        """Étape de mise à jour (correction GPS)."""
        z_pred = EKFModel.h(self.x)
        y = z - z_pred                              # innovation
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
    ) -> np.ndarray:
        """
        Lance la boucle EKF complète.

        Paramètres
        ----------
        imu_times : (N,)   timestamps IMU en secondes
        imu_data  : (N, 3) colonnes [ax_body, ay_body, wz_rad_s]
        gps_times : (M,)   timestamps GPS en secondes
        gps_xy    : (M, 2) coordonnées locales [x, y] en mètres

        Retourne
        --------
        traj : (N, 5)  états estimés [px, py, vx, vy, θ]
        """
        traj = []
        last_time = imu_times[0]

        for k in range(len(imu_times)):
            dt = imu_times[k] - last_time
            last_time = imu_times[k]

            u = imu_data[k]          # [ax, ay, wz]
            self.predict(u, dt)

            # GPS le plus proche en temps
            gps_idx = int(np.argmin(np.abs(gps_times - imu_times[k])))
            z = gps_xy[gps_idx].reshape(2, 1)
            self.update(z)

            traj.append(self.x.flatten())

        return np.array(traj)


# ============================================================
# DataLoader
# ============================================================
 
class DataLoader:
    """
    Chargement et pré-traitement des fichiers GPS et IMU.

    Colonnes attendues
    ------------------
    GPS : Timestamp, Latitude, Longitude
    IMU : Timestamp, Accel X, Accel Y, Gyro Z  (gyro en °/s)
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
        ----
        gps : DataFrame avec colonnes supplémentaires x, y
        imu : DataFrame pré-traité
        lat0, lon0 : origine de la projection locale
        """
        gps = pd.read_csv(gps_path)
        imu = pd.read_csv(imu_path)

        cls._check_columns(gps, cls.GPS_COLS, gps_path)
        cls._check_columns(imu, cls.IMU_COLS, imu_path)

        # Temps relatif (origine = premier échantillon de chaque capteur)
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

        # Gyro °/s → rad/s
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
    """Visualisations matplotlib des résultats EKF."""

    @staticmethod
    def trajectory(gps: pd.DataFrame, traj: np.ndarray) -> None:
        """Tracé de la trajectoire GPS brute vs EKF."""
        fig, ax = plt.subplots(figsize=(8, 8))
        ax.plot(gps["x"], gps["y"], ".", alpha=0.4, label="GPS brut")
        ax.plot(traj[:, 0], traj[:, 1], linewidth=2, label="EKF")
        ax.set_xlabel("x (m)")
        ax.set_ylabel("y (m)")
        ax.set_title("Fusion GPS / IMU — EKF")
        ax.axis("equal")
        ax.grid(True)
        ax.legend()
        plt.tight_layout()

    @staticmethod
    def velocities(traj: np.ndarray) -> None:
        """Tracé des vitesses estimées."""
        fig, ax = plt.subplots(figsize=(10, 4))
        ax.plot(traj[:, 2], label="vx (m/s)")
        ax.plot(traj[:, 3], label="vy (m/s)")
        ax.set_title("Vitesses estimées")
        ax.grid(True)
        ax.legend()
        plt.tight_layout()

    @staticmethod
    def yaw(traj: np.ndarray) -> None:
        """Tracé du cap (yaw) estimé."""
        fig, ax = plt.subplots(figsize=(10, 4))
        ax.plot(np.rad2deg(traj[:, 4]))
        ax.set_ylabel("Yaw (°)")
        ax.set_title("Orientation estimée (yaw)")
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
        # Reconversion XY → lat/lon pour la trajectoire EKF
        lat_ekf, lon_ekf = GeoUtils.xy_to_latlon(
            traj[:, 0], traj[:, 1], lat0, lon0
        )

        m = folium.Map(location=[lat0, lon0], zoom_start=18)

        # Tracé GPS brut
        raw_points = list(zip(gps["Latitude"], gps["Longitude"]))
        folium.PolyLine(raw_points, tooltip="GPS brut", weight=3, color="red").add_to(m)

        # Tracé EKF
        ekf_points = list(zip(lat_ekf.tolist(), lon_ekf.tolist()))
        folium.PolyLine(ekf_points, tooltip="EKF", weight=4, color="blue").add_to(m)

        # Marqueurs départ / arrivée
        folium.Marker(raw_points[0],  tooltip="Départ",  icon=folium.Icon(color="green")).add_to(m)
        folium.Marker(raw_points[-1], tooltip="Arrivée", icon=folium.Icon(color="red")).add_to(m)

        output_path = Path(output_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        m.save(str(output_path))
        print(f"[MapExporter] Carte sauvegardée : {output_path}")


# ============================================================
# main — point d'entrée CLI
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
    parser.add_argument("--no-plot", action="store_true", help="Désactiver les graphiques matplotlib")

    # Bruits EKF (optionnel, surcharge les valeurs par défaut)
    parser.add_argument("--q-pos",  type=float, default=0.1,  help="Bruit modèle position (m²)")
    parser.add_argument("--q-vel",  type=float, default=1.0,  help="Bruit modèle vitesse (m²/s²)")
    parser.add_argument("--q-yaw",  type=float, default=5.0,  help="Bruit modèle yaw (°)")
    parser.add_argument("--r-gps",  type=float, default=5.0,  help="Bruit mesure GPS (m)")

    return parser.parse_args()


def build_config(args: argparse.Namespace) -> EKFConfig:
    """Construit un EKFConfig à partir des arguments CLI."""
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
    show_plots: bool = True,
) -> np.ndarray:
    """
    Pipeline complet : chargement → EKF → exports.

    Utilisable en import Python sans passer par le CLI.

    Retourne
    ---
    traj : (N, 5)  trajectoire EKF [px, py, vx, vy, θ]
    """
    # Chargement 
    print(f"[DataLoader] GPS : {gps_path}")
    print(f"[DataLoader] IMU : {imu_path}")
    gps, imu, lat0, lon0 = DataLoader.load(gps_path, imu_path)

    # Etat de base
    x0 = np.array([
        gps["x"].iloc[0],
        gps["y"].iloc[0],
        0.0,   # vx
        0.0,   # vy
        0.0,   # θ
    ])

    # Filtre EKF
    ekf = EKFFilter(x0, config)

    imu_times = imu["Timestamp"].values
    imu_data  = imu[["Accel X", "Accel Y", "Gyro Z"]].values   # (N, 3)
    gps_times = gps["Timestamp"].values
    gps_xy    = gps[["x", "y"]].values                          # (M, 2)

    print("[EKFFilter] Traitement en cours…")
    traj = ekf.run(imu_times, imu_data, gps_times, gps_xy)
    print(f"[EKFFilter] Terminé — {len(traj)} points estimés.")

    if output_csv:
        out = Path(output_csv)
        out.parent.mkdir(parents=True, exist_ok=True)

        # Conversion XY -> Latitude / Longitude
        lat_ekf, lon_ekf = GeoUtils.xy_to_latlon(
            traj[:, 0],   # px
            traj[:, 1],   # py
            lat0,
            lon0,
        )

        # Création du DataFrame exporté
        df_out = pd.DataFrame({
            "Latitude": lat_ekf,
            "Longitude": lon_ekf,
            "vx": traj[:, 2],
            "vy": traj[:, 3],
            "yaw_rad": traj[:, 4],
        })

        df_out.to_csv(out, index=False)

        print(f"[DataLoader] Trajectoire sauvegardée : {out}")
    # Choix exportation 
    if output_map:
        MapExporter.export(gps, traj, lat0, lon0, output_map)
    # Choix affichage des différents plors (IMU)
    if show_plots:
        Plotter.show_all(gps, traj)

    return traj


def main() -> None:
    args = parse_args()
    config = build_config(args)
    run_pipeline(
        gps_path   = args.gps,
        imu_path   = args.imu,
        config     = config,
        output_csv = args.out,
        output_map = args.map,
        show_plots = not args.no_plot,
    )

if __name__ == "__main__":
    main()
