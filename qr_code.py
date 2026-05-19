import time
import cv2
from pyzbar.pyzbar import decode
import RPi.GPIO as GPIO

BOUTON_PIN = 23
QR_ATTENDU = "BALISE_01"

def initialiser_gpio():
    """Configure la broche du bouton avec une résistance de tirage vers le haut (Pull-Up)"""
    GPIO.setmode(GPIO.BCM)
    # Configuration réelle pour le Raspberry Pi
    GPIO.setup(BOUTON_PIN, GPIO.IN, pull_up_down=GPIO.PUD_UP)
    print(f"[GPIO] Bouton configuré sur le PIN {BOUTON_PIN}")

def scanner_qr_unique():
    """Allume la caméra, prend une seule photo, l'analyse et la relâche"""
    cap = cv2.VideoCapture(0)
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
    
    if not cap.isOpened():
        print("[CAM] ERREUR : Impossible d'accéder à la caméra.")
        return None

    for i in range(3):
        ret, frame = cap.read()
        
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
    
    # Boucle infinie d'attente du bouton
    while True:
        # Sur le Pi, avec PUD_UP, l'appui ferme le circuit vers le GND (donc passe à LOW)
        if GPIO.input(BOUTON_PIN) == GPIO.LOW:
            print("Appui détecté ! Photo prise")
            
            time.sleep(0.2) # Anti-rebond logiciel
            code_scanne = scanner_qr_unique()
            
            if code_scanne == QR_ATTENDU:
                print("Le QR Code est valide")
                return True
            else:
                if code_scanne is None:
                    print("Aucun QR code détecté sur l'image.")
                else:
                    print(f"Attendu: {QR_ATTENDU} | Reçu: {code_scanne}")
                return False
                
        time.sleep(0.05)


# --- EXEMPLE D'UTILISATION DANS TON AUTRE SCRIPT ---
if __name__ == "__main__":
    initialiser_gpio()
    
    try:
        # Imagine que cette fonction est appelée dans ton code de jeu :
        statut_validation = attendre_et_verifier_qr()
        
        print(f"La fonction a renvoyé : {statut_validation}")
        
        if statut_validation:
            print("Action : Passage à la balise suivante.")
        else:
            print("Action : Rester sur la balise actuelle, autoriser un nouvel essai.")

    except KeyboardInterrupt:
        print("Arrêt du script.")
    finally:
        GPIO.cleanup()



"""
Pour l'utiliser ça sur un autre code, le true/false viendra de la fonction attendre_et_verifier_qr()
"""