import time
import threading

from config.constants import GNSS_DEVICE_ADDR, LSM6DSO_ADDR, LIS3MDL_ADDR,BOUTON_PIN,BUZZER_PIN
from config.parameters import ACCEL_RANGE, ACCEL_FREQ, GYRO_RANGE, GYRO_FREQ
from config_mission import charger_config
from utils.Button import Button
from utils.Buzzer import Buzzer
from data_logger import DataLogger
from navigation import Navigation
from utils.qr_code import attendre_et_verifier_qr
from scripts.lidar_scan_cible import jouer_son_flechette

in_zone      = False
qr_validated = False

def main():
    try:
        buzzer = Buzzer(BUZZER_PIN)
        targets, ZONE_RADIUS_M = charger_config()  
        nav = Navigation(targets=targets, buzzer=buzzer,rayon=ZONE_RADIUS_M)
        logger = DataLogger()

        logger.start()   # lancement du thread
        print(f"Mission : Vous devez valider {len(targets)} balises")

        while  nav.targets:# tant qu'il reste des balises
            #1 Récupérations des données gps
            gps = logger.get_latest_gps()
            

            if not gps["ok"]:
                print("En attente du signal GPS...")
                jouer_son_flechette("camion",buzzer)
                time.sleep(0.5)
                continue

            in_zone, balise_courante = nav.update(gps)

            if in_zone and balise_courante:
                print(f"Zone atteinte \n Scannez la balise: {balise_courante["qr"]}")
                jouer_son_flechette("crazy_frog",buzzer)
                valide = attendre_et_verifier_qr_attendu(balise_courante["qr"])
            if not gps["ok"]:
                print("En attente du signal GPS...")
                time.sleep(0.5)
                continue

            if valide:
                nav.valider_balise(balise_courante)
                jouer_son_flechette("victoire",buzzer)
                restantes = len(nav.targets)
                print(f"Balise validée — {restantes} restante(s)")
            else:
                jouer_son_flechette("rate",buzzer)

            time.sleep(0.1)
        jouer_son_flechette("victoire",buzzer)
        print("BRAVOOO Vous avez validé toutes les balises")
    except KeyboardInterrupt:
        print("Arrêt du programme")

    finally:
        logger.stop()
        buzzer.cleanup()

if __name__ == "__main__":
    main()