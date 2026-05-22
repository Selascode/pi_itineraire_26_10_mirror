import time
import numpy as np
import cv2
from picamera2 import Picamera2  # ✅ remplace VideoCapture
from config.constants import DISPLAY_SIZE, BUTTON_PIN
from utils.Button import Button

res_attendu = "https://sd.fr"

def scanner_qr_unique():
    qcd = cv2.QRCodeDetector()

    try:
        picam = Picamera2()
        config = picam.create_still_configuration(
            main={"size": DISPLAY_SIZE, "format": "RGB888"}
        )
        picam.configure(config)
        picam.start()
        time.sleep(0.5)  #Stabilisation caméra
        for _ in range(15):  # 15 tentatives max
            frame = picam.capture_array()
            frame_bgr = cv2.cvtColor(frame, cv2.COLOR_RGB2BGR)

            # Debug : sauvegarde l'image
            cv2.imwrite("img_debug.jpg", frame_bgr)

            ret_qr, decoded_info, _, _ = qcd.detectAndDecodeMulti(frame_bgr)
            if ret_qr and decoded_info[0]:
                contenu = decoded_info[0]
                print(f"QR détecté : '{contenu}'")
                return True if contenu == res_attendu else False
            time.sleep(0.05)

        print("Aucun QR code détecté")
        return None

    except Exception as e:
        print(f"Erreur caméra : {e}")
        return None

    finally:
        picam.stop() 
        picam.close()


def attendre_et_verifier_qr():
    bouton = Button(pin=BUTTON_PIN, debounce_time=0.2, pull_up=True)

    try:
        while True:
            print(f"Appuyez sur le bouton (GPIO {BUTTON_PIN}) pour scanner...")
            bouton.wait_for_press()
            print("Appui détecté")
            res = scanner_qr_unique()
            bouton.wait_for_release()

            if res is None:
                print("Rien détecté, réessayez.")
            elif res is True:
                print("QR code validé")
                return True
            else:
                print(f"Mauvais QR code. Attendu : '{res_attendu}'")

    finally:
        bouton.cleanup()

if __name__ == "__main__":
    try:
        statut_validation = attendre_et_verifier_qr()
        
        print(f"La fonction a renvoyé : {statut_validation}")
        
        if statut_validation:
            print("Action : Passage à la balise suivante.")
        else:
            print("Action : Rester sur la balise actuelle, autoriser un nouvel essai.")

    except KeyboardInterrupt:
        print("Arrêt du script.")


"""
Pour l'utiliser ça sur un autre code, le true/false viendra de la fonction attendre_et_verifier_qr()
"""