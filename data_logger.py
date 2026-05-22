import threading
import time
import csv
from core.gnss_distance import compute_distance
from sensors.GNSS.gnss import GNSS
from config.constants import (
    GNSS_DEVICE_ADDR,
    LSM6DSO_ADDR, LIS3MDL_ADDR,
    GPS,
)


GPS_CSV_PATH = "data/GPS.csv"


class DataLogger:
    """
    Lance le thread GPS qui écrit en continu
    dans des fichiers CSV et expose la dernière valeur lue.
    """

    def __init__(self):
        """V1 Lancement du thrad GOS et suivi CSV """
        # Dernières valeurs partagées (accès thread-safe via lock)
        self._latest_gps = {"Timestamp": None,"Latitude": None, "Longitude": None, "ok": False}
        self._lock = threading.Lock()
        self._running = False
        self._gps_thread = threading.Thread(target=self._gps_loop, daemon=True)

    def start(self):
        """Démarre les deux threads d'acquisition."""
        self._running = True
        self._gps_thread.start()

    def stop(self):
        """Arrête proprement les threads."""
        self._running = False

    #Fonctions appelé par le main 
    def get_latest_gps(self) -> dict:
        """Retourne la dernière position GPS (thread-safe)."""
        with self._lock:
            return dict(self._latest_gps)


 
def _gps_loop(self):
    gnss = GNSS(1, GNSS_DEVICE_ADDR)
    gnss.initialisation(GNSS_MODE)
    with open(GPS_CSV_PATH, "w", newline="") as f:
            writer = csv.DictWriter(
                f, fieldnames=["Timestamp", "Latitude", "Longitude", "ok"]
            )
            writer.writeheader()
 
            while self._running:
                gnss.wait_for_next_scan(timeout=1.0)
 
                if not gnss.reception_ok:
                    continue
 
                lat = gnss.latitude.coordinates_DD
                lon = gnss.longitude.coordinates_DD
 
                row = {
                    "Timestamp": gnss.timestamp,
                    "Latitude":  lat,
                    "Longitude": lon,
                    "ok":        gnss.reception_ok,
                }
                last_valid_pos = (lat, lon)
 
                writer.writerow(row)
                f.flush()
 
                with self._lock:
                    self._latest_gps = row



