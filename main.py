import time
import threading

from config.constants import GNSS_DEVICE_ADDR, LSM6DSO_ADDR, LIS3MDL_ADDR,BOUTON_PIN,BUZZER_PIN
from config.parameters import ACCEL_RANGE, ACCEL_FREQ, GYRO_RANGE, GYRO_FREQ
from config_mission import demander_config
from utils.Button import Button
from utils.Buzzer import Buzzer
from data_logger import DataLogger
from navigation import Navigation
from utils.qr_code import attendre_et_verifier_qr
from jeu import jeu


in_zone      = False
qr_validated = False

navigation = Navigation()
balises = navigation.target


def main():
    global in_zone, qr_validated

    buzzer = Buzzer(BUZZER_PIN)
    logger = DataLogger()
    pt_destination,rayon,QR_attendu = demander_config()
    nav    = Navigation(target=pt_destination, buzzer=buzzer,radius=rayon)

    logger.start()   # lancement du thread

    etape = 0
    n = len(balises)

    est_dans_la_zone = False
    #à modifier, une fonction devra donner la valeur de si c'est dans la zone ou pas
    """
    try:
        while not qr_validated:
            #1 Récupérations des données gps
            gps = logger.get_latest_gps()
            if not gps["ok"]:
                print("En attente du signal GPS...")
                time.sleep(0.5)
                continue

            #2 mise à jour enfonction des coordonnérs gps
            in_zone = nav.update(gps)

            # 3 Si dans la zone attendre appui bouton : scanner QR
            if in_zone:
                buzzer.jouer_son_flechette("crazy_frog")
                print("Zone atteinte ! Appuyez sur le bouton pour scanner.")
                qr_validated = attendre_et_verifier_qr()

                if qr_validated:
                    buzzer.jouer_son_flechette("victoire")
                else:
                    buzzer.jouer_son_flechette("rate")
            time.sleep(0.1)

    except KeyboardInterrupt:
        print("Arrêt du programme")

    finally:
        logger.stop()
        buzzer.cleanup()
    """

    while etape < n:
        if est_dans_la_zone and jeu:
            etape = etape + 1
    print("Gagné")



if __name__ == "__main__":
    main()