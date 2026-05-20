import threading
import time
import csv
from core.gnss_distance import compute_distance
from sensors.GNSS.gnss import GNSS
from sensors.IMU import initialize_sensors, read_IMU
from config.constants import (
    GNSS_DEVICE_ADDR,
    LSM6DSO_ADDR, LIS3MDL_ADDR,
    GPS,
)
from config.parameters import (
    ACCEL_RANGE, ACCEL_FREQ,
    GYRO_RANGE,  GYRO_FREQ,
    MAGNETO_RANGE, MAGNETO_FREQ,
)

GPS_CSV_PATH = "data/GPS.csv"
IMU_CSV_PATH = "data/IMU.csv"


class DataLogger:
    """
    Lance deux threads (GPS et IMU) qui écrivent en continu
    dans des fichiers CSV et exposent la dernière valeur lue.
    """

    def __init__(self):
        # Dernières valeurs partagées (accès thread-safe via lock)
        self._latest_gps = {"Timestamp": None,"Latitude": None, "Longitude": None, "ok": False}
        self._latest_imu = {"Timestamp": None,"Accel_X": None, "Accel_Y": None, "Accel_Z": None, "Gyro_X": None, "Gyro_Y": None, "Gyro_Z": None}
        self._lock = threading.Lock()
        self._running = False
        self._gps_thread = threading.Thread(target=self._gps_loop, daemon=True)
        self._imu_thread = threading.Thread(target=self._imu_loop, daemon=True)

    def start(self):
        """Démarre les deux threads d'acquisition."""
        self._running = True
        self._gps_thread.start()
        self._imu_thread.start()

    def stop(self):
        """Arrête proprement les threads."""
        self._running = False

    #Fonctions appelé par le main 
    def get_latest_gps(self) -> dict:
        """Retourne la dernière position GPS (thread-safe)."""
        with self._lock:
            return dict(self._latest_gps)

    def get_latest_imu(self) -> dict:
        """Retourne la dernière mesure IMU (thread-safe)."""
        with self._lock:
            return dict(self._latest_imu)

 
    def _gps_loop(self):
        """Thread GPS : lit le capteur et écrit dans GPS.csv."""
        last_valid_pos = None
        gnss = GNSS(1, GNSS_DEVICE_ADDR)
        gnss.initialisation(GPS)

        with open(GPS_CSV_PATH, "w", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=["Timestamp", "Latitude", "Longitude", "ok"])
            writer.writeheader()

            while self._running:
                gnss.update()

            if not gnss.reception_ok:
                time.sleep(1)
                continue

            if last_valid_pos is not None:
                dist = compute_distance((gnss.latitude.coordinates_DD, gnss.longitude.coordinates_DD),last_valid_pos)
                if dist > 5 * 1.0:
                    time.sleep(1)
                    continue

            row = {
                "Timestamp": gnss.timestamp,
                "Latitude":  gnss.latitude.coordinates_DD,
                "Longitude": gnss.longitude.coordinates_DD,
                "ok":        gnss.reception_ok
            }

            last_valid_pos = (row["Latitude"], row["Longitude"])  # ← mémoriser

            with self._lock:
                self._latest_gps = row

                writer.writerow(row)
                f.flush()
                time.sleep(1)

    def _imu_loop(self):
        """Thread IMU : lit le capteur et écrit dans IMU.csv."""
        pass

