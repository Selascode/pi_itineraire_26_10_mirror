import time
import cv2
<<<<<<< HEAD
from config.constants import DISPLAY_SIZE, BUTTON_PIN
from utils.Button import Button
=======
from pyzbar.pyzbar import decode
from pi_itineraire_26_10.config.constants import DISPLAY_SIZE, BOUTON_PIN
from pi_itineraire_26_10.utils.Button import Button
>>>>>>> 96080d45793da6aa55d1e8ce5922d84aa22a2738

def scanner_qr_unique():
    """Allume la caméra, prend une seule photo, l'analyse et la relâche"""
    qcd = cv2.QRCodeDetector()
    cap = cv2.VideoCapture(0)
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, DISPLAY_SIZE[0])
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, DISPLAY_SIZE[1])

    if not cap.isOpened(): #Dans le cas où la caméra ne marche pas. Renvoie True/False. Évite des problèmes potentiels dans cap.read()
        print("ERREUR : Impossible d'accéder à la caméra.")
        return None

    
    ret, frame = cap.read() #retourne = True/False -> si une photo a été prise
        
    code_trouve = None

    while True:
        ret, frame = cap.read()
        if not ret:
            break #Si on ne capte pas d'image, on break

        ret_qr, _, _, _ = qcd.detectAndDecodeMulti(frame)
        if ret_qr:
            cap.release()
            return True
        
    cap.release()
    print("Aucun QR code n'a été lu")
    return False

def attendre_et_verifier_qr():
    """
    Cette fonction bloque le programme jusqu'à ce que l'utilisateur appuie
    sur le bouton, puis elle vérifie le QR code.
    Renvoie True si le QR code est le bon, False sinon.
    """
    print(f"Appuyez sur le bouton (GPIO {BOUTON_PIN}) pour scanner le QR Code...")
    
    bouton = Button(pin=BOUTON_PIN, debounce_time=0.2, pull_up=True)

    try:
        bouton.wait_for_press()
        print("Appui détecté")
        code_scanne = scanner_qr_unique()
        bouton.wait_for_release()

        if code_scanne is not None:
            print("QR code détecté")
            return True
        else:
            print("Aucun QR code détecté")
            return False
    finally:
        bouton.cleanup()


# --- EXEMPLE D'UTILISATION DANS TON AUTRE SCRIPT ---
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