import time
import threading

from config.constants import GNSS_DEVICE_ADDR, LSM6DSO_ADDR, LIS3MDL_ADDR,BUTTON_PIN,BUZZER_PIN
from config.parameters import ACCEL_RANGE, ACCEL_FREQ, GYRO_RANGE, GYRO_FREQ
from utils.Button import Button
from utils.Buzzer import Buzzer
from data_logger import DataLogger
from navigation import Navigation
from Fonctionnalités.qr_code import attendre_et_verifier_qr

TARGET      = (49.38458, 1.06862)  # lat/lon de la cible (à voir si on fait une interface avec une carte)
QR_ATTENDU  = "BALISE_01"          # code QR attendu

in_zone      = False
qr_validated = False


def main():
    global in_zone, qr_validated

    buzzer = Buzzer(BUZZER_PIN)
    logger = DataLogger()
    nav    = Navigation(target=TARGET, buzzer=buzzer)

    logger.start()   # lancement du thread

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

            # 3 Si dans la zone → attendre appui bouton → scanner QR
            if in_zone:
                print("Zone atteinte ! Appuyez sur le bouton pour scanner.")
                qr_validated = attendre_et_verifier_qr()

                if qr_validated:
                    pass  # TODO : buzzer.jouer_son_flechette("victoire")
                else:
                    pass  # TODO : buzzer.jouer_son_flechette("rate")

            time.sleep(0.1)

    except KeyboardInterrupt:
        print("Arrêt du programme")

    finally:
        logger.stop()
        if hasattr(buzzer, 'pwm'):
            buzzer.pwm.stop()
            del buzzer.pwm  # On détruit le PWM en mémoire pour éviter l'erreur


if __name__ == "__main__":
    main()