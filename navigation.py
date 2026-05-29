import time
import numpy as np
from core.gnss_distance import compute_distance
from utils.Buzzer import Buzzer

DISTANCES_BP   = np.geomspace(5, 200, num=20)      # 5m → 200m (20 paliers log)
FREQUENCES_BP  = np.linspace(2000, 400, num=20)    # 2000 Hz près → 400 Hz loin
INTERVALLES_BP = np.linspace(0.10, 2.0, num=20)    # 0.1s près → 2.0s loin

ZONE_RADIUS_M = 10


class Navigation:

    def __init__(self, targets: list, buzzer: Buzzer, rayon: float = ZONE_RADIUS_M):
        self.targets = targets
        self.buzzer = buzzer
        self._radius = rayon
        self._last_bip_time = 0

    def update(self, gps: dict) -> tuple:
        if not gps["ok"]:
            self.buzzer.stop()
            return False, None

        balise_proche = min(
            self.targets,
            key=lambda x: compute_distance(
                (gps["Latitude"], gps["Longitude"]),
                (x["Latitude"], x["Longitude"])
            )
        )

        distance = compute_distance(
            (gps["Latitude"], gps["Longitude"]),
            (balise_proche["Latitude"], balise_proche["Longitude"])
        )

        in_zone = distance < self._radius

        if not in_zone:
            self._bip_proximite(distance)
        else:
            self.buzzer.stop()

        return in_zone, balise_proche

    def valider_balise(self, balise: dict):
        self.targets = [t for t in self.targets if t != balise]

    def _calcul_interval(self, distance: float) -> tuple:
        """
        Interpolation continue via np.interp.
        Plus de seuils fixes — transition lisse sur toute la plage.
        """
        freq = float(np.interp(distance, DISTANCES_BP, FREQUENCES_BP))
        intervalle = float(np.interp(distance, DISTANCES_BP, INTERVALLES_BP))
        return freq, intervalle

    def _bip_proximite(self, distance: float):
        freq, intervalle = self._calcul_interval(distance)

        if time.time() - self._last_bip_time > intervalle:
            self.buzzer.play(freq)
            time.sleep(0.05)
            self.buzzer.stop()
            self._last_bip_time = time.time()