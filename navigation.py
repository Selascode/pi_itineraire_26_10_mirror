import time
import math

from core.gnss_distance import compute_distance
from utils.Buzzer import Buzzer

ZONE_RADIUS_M = 10   # seuil en mètres pour considérer qu'on est dans la zone
FREQ_MIN      = 200  # fréquence buzzer loin
FREQ_MAX      = 2000 # fréquence buzzer proche


class Navigation:
    """
    Calcule si on est dans la zone cible et pilote
    le buzzer de proximité à fréquence variable.
    """

    def __init__(self, target: tuple, buzzer: Buzzer):
        """
        Arguments:
        - target : (latitude, longitude) de la cible en degrés décimaux
        - buzzer : instance de Buzzer déjà initialisée
        """
        self.target = target
        self.buzzer = buzzer
        self._last_bip_time = 0

    def update(self, gps: dict) -> bool:
        """
        Met à jour la logique de navigation à partir de la position GPS courante.

        Arguments:
        - gps : dict {"Timestamp": float,"Latitude": float, "Longitude": float, "ok": bool}

        Retourne:
        - in_zone (bool) : True si distance à la cible < ZONE_RADIUS_M
        """
        if not gps["ok"]:
            self.buzzer.stop()
            return False

        distance = compute_distance(
            (gps["Latitude"], gps["Longitude"]),
            self.target
        )

        in_zone = distance < ZONE_RADIUS_M

        if not in_zone:
            self._play_proximity_bip(distance)
        else:
            self.buzzer.stop()  # buzzer géré par qr_code.py une fois en zone

        return in_zone

    def _play_proximity_bip(self, distance: float):
        """
        Joue un bip dont la fréquence et le rythme augmentent
        à mesure qu'on se rapproche de la cible.
        """
        pass #Ne pas oublier self.buzzer.play(freq)