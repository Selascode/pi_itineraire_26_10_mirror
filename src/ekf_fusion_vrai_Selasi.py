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
