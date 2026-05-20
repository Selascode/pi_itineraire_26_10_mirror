import time
import cv2
from pyzbar.pyzbar import decode
from pi_itineraire_26_10.config.constants import DISPLAY_SIZE, BOUTON_PIN
from pi_itineraire_26_10.utils.Button import Button

def scanner_qr_unique():
    """Allume la caméra, prend une seule photo, l'analyse et la relâche"""
    cap = cv2.VideoCapture(0)
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, DISPLAY_SIZE[0])
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, DISPLAY_SIZE[1])

    if not cap.isOpened(): #Dans le cas où la caméra ne marche pas. Renvoie True/False. Évite des problèmes potentiels dans cap.read()
        print("ERREUR : Impossible d'accéder à la caméra.")
        return None

    
    ret, frame = cap.read() #retourne = True/False -> si une photo a été prise
        
    cap.release() # On libère la caméra immédiatement

    if not ret:
        print("Il n y a pas eu de photos")
        return None

    barcodes = decode(frame) # Elle analyse l'image et cherche s'il y a un QR code

    if not barcodes:
        return None
    #Rq. barcodes est une liste

    # Renvoie le texte du premier QR code trouvé
    return barcodes[0].data.decode('utf-8') # Lit les données sous forme d'octet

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