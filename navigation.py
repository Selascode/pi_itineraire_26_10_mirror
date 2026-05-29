import time
import math
import numpy as np 
from core.gnss_distance import compute_distance
from utils.Buzzer import Buzzer
from typing import Callable 
"""
- Changer les intervalles
- Changer targets ->  en dico-> targets = [{"lat": float, "lon": float, "qr": str}, ...]
- 
"""
FREQ_MIN = 200  # fréquence buzzer loin
FREQ_MAX = 2000 # fréquence buzzer proche
DISTANCE_SEUILS = [1000, 50, 20, 10]
FREQUENCES      = [400, 800, 1500, 2000]  
INTERVALLES_BIP    = [2.0, 1.0, 0.4, 0.15] 
class Navigation:
    """
    Calcule si on est dans la zone cible et pilote
    le buzzer de proximité à fréquence variable.
    """

    def __init__(self, targets: Callable[str,tuple], buzzer: Buzzer, radius : float = 10):
        """
        Arguments:
        - targets : (latitude, longitude) de la cible en degrés décimaux
        - buzzer : instance de Buzzer déjà initialisée
        - radius : représente le rayon de recherche
        """
        self.targets = targets
        self.buzzer = buzzer
        self._radius = radius
        self._last_bip_time = 0

    def update(self, gps: dict) -> bool:
        """
        Met à jour la logique de navigation à partir de la position GPS courante.

        Arguments:
        - gps : dict {"Timestamp": float,"Latitude": float, "Longitude": float, "ok": bool}

        Retourne:
        - in_zone (bool) : True si distance à la cible la plus proche < self._radius
        """
        if not gps["ok"]:
            self.buzzer.stop()
            return False
        #On garde cette fonction et on l'applique à tous (dans min distance )
        balise_proche = min(
            self.targets,
            key=lambda x : compute_distance(
                (gps["Latitude"],gps["Longitude"]),
                (x["Latitude"],x["Longitude"])
            )
        )

        distance_plus_proche = compute_distance(
            (gps["Latitude"], gps["Longitude"]),
            (balise_proche["Latitude"], balise_proche["Longitude"])
        )
    
        in_zone = distance_plus_proche < self._radius

        if not in_zone:
            self._bip_proximite(distance_min)
        else:
            self.buzzer.stop()  
        return in_zone, plus

    def valider_balises(self, balise : dict):
        """Retire la balise validée"""
        self.targets = [t for t in self.targets if t != balise]

    def _calcul_interval(self, distance : float) -> tuple :
        """
        Retourne la fréquence et l'intervalle de son en fonction de la distance
        Objectif : Avoir des bips plus lent plus grave à distance 
                   Avoir des bips plus rapide plus aigu proche 
        """
        for i, seuil in enumerate(DISTANCE_SEUILS): 
            if distance >= seuil:
                return FREQUENCES[i], INTERVALLES_BIP[i]
        #Lorsqu'on est dans le périmètre du QR Code 
        return FREQUENCES[-1], INTERVALLES_BIP[-1]
    
    def _plus_courte_distance(targets: dict):
        """
        Prend une liste de valeurs de_calcul_interval et prend le min
        """
        pass

    def _bip_proximite(self, distance: float):
        freq, intervalle = self._calcul_interval(distance)

        if time.time() - self._last_bip_time > intervalle:
            self.buzzer.play(freq)
            time.sleep(0.05)
            self.buzzer.stop()
            self._last_bip_time = time.time()