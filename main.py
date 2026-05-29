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
<<<<<<< HEAD
from jeu import jeu

=======
from scripts.lidar_scan_cible import jouer_son_flechette
>>>>>>> ce15627 (Ajout de la fonctionnalité pour plusieurs balises a testéer)

in_zone      = False
qr_validated = False

navigation = Navigation()
balises = navigation.target



def main():
    global in_zone, qr_validated

    buzzer = Buzzer(BUZZER_PIN)
    logger = DataLogger()
    targets, ZONE_RADIUS_M = charger_config()  
    nav    = Navigation(target=pt_destination, buzzer=buzzer,radius=rayon)

    logger.start()   # lancement du thread
    print(f"Mission : Vous devez valider {len(targets)} balises")

    while  nav.targets:# tant qu'il reste des balises
        #1 Récupérations des données gps
        gps = logger.get_latest_gps()
        in_zone, balise_courante = nav.update(gps)

        if in_zone and balise_courante:
            print(f"Zone atteinte \n Scannez la balise {balise_courante["qr"]}'")
            jouer_son_flechette("crazy_frog")
            validees = attendre_et_verifier_qr_attendu(balise_courante["qr"])
        if not gps["ok"]:
            print("En attente du signal GPS...")
            time.sleep(0.5)
            continue

        if validated:
            nav.valider_balise(balise_courante)
            jouer_son_flechette("victoire")
            restantes = len(nav.targets)
            print(f"Balise validée — {restantes} restante(s)")
        else:
            jouer_son_flechette("rate")

        time.sleep(0.1)
    jouer_son_flechette("victoire")
    print("BRAVOOO Vous avez validé toutes les balises")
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