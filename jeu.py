from utils.qr_code import decoded_info #decoded_info = valeur scannée par le qr_code
from utils.qr_code import attendre_et_verifier_qr

def jeu(balises : dict, etape : int) -> bool:
    """Vérifie que valeur scannée == balises[etape] et qu'on a scannée un qr_code"""
    """"""
    return attendre_et_verifier_qr and (decoded_info == balises[etape])

