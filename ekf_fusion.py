"""
Fusion GPS/IMU par Filtre EKF

Usage (ligne de commande souhaité)
--------------------------
    python3 ekf_fusion.py --gps data/gnss.csv --imu data/imu.csv
    python3 ekf_fusion.py --gps data/gnss.csv --imu data/imu.csv \
                         --out results/traj.csv --map results/carte.html \
                         --no-plot

Structure sougaité 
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

        # Rotation corps → monde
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