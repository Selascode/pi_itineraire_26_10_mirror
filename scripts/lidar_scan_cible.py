import argparse
import time
import RPi.GPIO as GPIO

from sensors.LIDAR.lidar import LIDAR
from utils.Button import Button
from utils.Buzzer import Buzzer
from utils.LidarFileHandler import LidarBinaryWriter
from config import (
    PORT_LIDAR,
    MIN_DETECTION_ANGLE,
    MAX_DETECTION_ANGLE,
    QUALITY_THRESHOLD,
    MIN_DETECTION_RANGE,
    MAX_DETECTION_RANGE,
    BUZZER_PIN,
    BUTTON_PIN,
)

# Constantes du nombres dee zones sur la cible
ZONES = 20

def angle_to_zone(angle):
    """Retourne le numéro de zone (1..zones) pour un angle donné."""
    normalized = angle % 360.0
    zone_size = 360.0 / ZONES
    zone = int(normalized // zone_size) + 1
    return min(max(zone, 1), ZONES)


def dartboard_zone(zone):
    """Remappe les zones selon l'ordre d'une cible de fléchettes pour 20 secteurs."""
    dartboard_order = [
        1, 18, 4, 13, 6, 10, 15, 2, 17, 3,
        19, 7, 16, 8, 11, 14, 9, 12, 5, 20,
    ]
    return dartboard_order[zone - 1]


def print_dartboard():
    """Affiche une représentation simple de la cible de fléchettes dans le terminal."""
    dartboard_order = [
        1, 18, 4, 13, 6, 10, 15, 2, 17, 3,
        19, 7, 16, 8, 11, 14, 9, 12, 5, 20,
    ]

    print("Cible de fléchettes :")
    print("  " + "  ".join(f"{n:>2}" for n in dartboard_order[:10]))
    print("  " + "  ".join(f"{n:>2}" for n in dartboard_order[10:]))
    print("(Ordre des zones dans le sens horaire)")


_buzzer_instance = None


def _get_buzzer():
    global _buzzer_instance
    if _buzzer_instance is None:
        _buzzer_instance = Buzzer(BUZZER_PIN)
    return _buzzer_instance


def _cleanup_buzzer():
    global _buzzer_instance
    if _buzzer_instance is not None:
        try:
            _buzzer_instance.stop()
        except Exception:
            pass
        try:
            GPIO.cleanup(_buzzer_instance.pin)
        except Exception:
            pass
        _buzzer_instance = None


def jouer_son_flechette(type_son):
    """
    Joue un effet sonore sur le buzzer selon l'action du jeu de fléchettes.
    
    Arguments:
    - type_son (str): L'événement à jouer ("victoire", "touche", ou "rate").
    """
    # Dictionnaire contenant les mélodies : (Fréquence en Hz, Durée en secondes)
    melodies = {
        "touche": [
            (987.77, 0.08),  # Si 5
            (1318.51, 0.20)  # Mi 6 (Bref et aigu pour marquer un point)
        ],
        "rate": [
            (329.63, 0.25),  # Mi 4
            (311.13, 0.25),  # Mib 4
            (293.66, 0.25),  # Ré 4
            (277.18, 0.80)   # Do# 4 (Descente grave pour la déception)
        ],
        "victoire": [
            (523.25, 0.15),  # Do 5
            (659.25, 0.15),  # Mi 5
            (784.00, 0.15),  # Sol 5
            (1046.50, 0.60)  # Do 6 (Arpège ascendant joyeux)
        ],
        "christophe": [
            # Rythme calqué sur la voix : J'a-VOUE... c'est-pas-le-BON-heur
            (329.63, 0.15),  # Mi 4  (J'a - court)
            (440.00, 0.40),  # La 4  (VOUE - accentué et tenu)
            
            (0.1, 0.15),     # Silence (petite pause dramatique)
            
            (440.00, 0.15),  # La 4  (c'est - rapide)
            (392.00, 0.15),  # Sol 4 (pas - rapide)
            (329.63, 0.10),  # Mi 4  (le - rapide)
            
            (293.66, 0.25),  # Ré 4  (BON - marqué)
            (261.63, 0.60)   # Do 4  (heur - note finale qui redescend)
        ],
        "camion": [
            # Bip de recul de camion : son strident
            (1200.0, 0.4)
        ],
        "crazy_frog": [
            # --- Partie 1 ---
            (587.33, 0.20),  # Ré 5
            (698.46, 0.20),  # Fa 5
            (587.33, 0.10),  # Ré 5
            (587.33, 0.10),  # Ré 5
            (783.99, 0.20),  # Sol 5
            (587.33, 0.20),  # Ré 5
            (523.25, 0.20),  # Do 5
            (0.1, 0.10),     # Silence
            
            # --- Partie 2 ---
            (587.33, 0.20),  # Ré 5
            (880.00, 0.20),  # La 5
            (587.33, 0.10),  # Ré 5
            (587.33, 0.10),  # Ré 5
            (932.33, 0.20),  # Sib 5
            (880.00, 0.20),  # La 5
            (698.46, 0.20),  # Fa 5
            (0.1, 0.10),     # Silence

            # --- Partie 3 (La suite !) ---
            (587.33, 0.20),  # Ré 5
            (880.00, 0.20),  # La 5
            (1174.66, 0.20), # Ré 6 (Montée dans les aigus)
            (587.33, 0.15),  # Ré 5
            (523.25, 0.15),  # Do 5
            (523.25, 0.10),  # Do 5
            (440.00, 0.20),  # La 4
            (659.25, 0.20),  # Mi 5
            (587.33, 0.50)   # Ré 5 (Note finale tenue)
        ],
        "charge": [
            # Fanfare de stade (Charge!)
            (392.00, 0.15),  # Sol 4
            (523.25, 0.15),  # Do 5
            (659.25, 0.15),  # Mi 5
            (784.00, 0.30),  # Sol 5
            (659.25, 0.15),  # Mi 5
            (784.00, 0.60)   # Sol 5
        ],
        "star_wars": [
            # La Marche Impériale (Dark Vador)
            (392.00, 0.40),  # Sol 4
            (392.00, 0.40),  # Sol 4
            (392.00, 0.40),  # Sol 4
            (311.13, 0.30),  # Mib 4
            (466.16, 0.10),  # Sib 4
            (392.00, 0.40),  # Sol 4
            (311.13, 0.30),  # Mib 4
            (466.16, 0.10),  # Sib 4
            (392.00, 0.80)   # Sol 4
        ],
        "mario_1up": [
            # Le son du champignon 1-Up dans Mario
            (659.25, 0.10),  # Mi 5
            (784.00, 0.10),  # Sol 5
            (1318.51, 0.10), # Mi 6
            (1046.50, 0.10), # Do 6
            (1174.66, 0.10), # Ré 6
            (1567.98, 0.40)  # Sol 6
        ]
    }
    
    if type_son not in melodies:
        print(f"Erreur : L'effet sonore '{type_son}' n'existe pas.")
        return

    print(f"Lecture du son : {type_son}...")
    buzzer = _get_buzzer()
    melodie = melodies[type_son]
    
    try:
        for frequence, duree in melodie:
            buzzer.play(frequence)
            time.sleep(duree)
            buzzer.stop()
            time.sleep(0.05)
    except KeyboardInterrupt:
        pass

def scan_stream_with_binary(scan_iterator, save_path, lidar):
    with LidarBinaryWriter(save_path) as writer:
        writer.write_header(
            min_angle=lidar.min_angle,
            max_angle=lidar.max_angle,
            min_range=lidar.min_range,
            max_range=lidar.max_range,
            quality_threshold=lidar.quality_threshold,
        )

        for timestamp, scan, points in scan_iterator:
            writer.write_scan(timestamp, scan)
            yield timestamp, scan, points


def print_target_scan_summary(timestamp, scan):
    if not scan:
        print(f"{timestamp:.3f} - Aucun point reçu")
        return 0

    valid_points = [
        p for p in scan
        if p[0] >= QUALITY_THRESHOLD and MIN_DETECTION_RANGE <= p[2] <= MAX_DETECTION_RANGE
    ]

    if not valid_points:
        print(f"{timestamp:.3f} - Aucun point valide dans la plage de détection")
        return 0

    closest_point = min(valid_points, key=lambda p: p[2])
    quality, angle, distance = closest_point
    raw_zone = angle_to_zone(angle)
    zone = dartboard_zone(raw_zone)

    mid_range = MAX_DETECTION_RANGE / 2
    mid_tolerance = 25  # 2.5 cm en mm
    near_max_start = MAX_DETECTION_RANGE - 50  # 5 cm en mm

    if mid_range - mid_tolerance <= distance <= mid_range + mid_tolerance:
        points = zone * 3
    elif near_max_start <= distance <= MAX_DETECTION_RANGE:
        points = zone * 2
    else:
        points = zone

    distance_cm = distance / 10
    print(
        f"Zone {zone}/{ZONES} (ordre fléchettes), distance {distance_cm:.1f} cm, points {points}"
    )
    return points


def main(save_path=None, start_score=301):
    print("Connexion au LiDAR...")
    lidar = LIDAR(
        PORT_LIDAR,
        quality_threshold=QUALITY_THRESHOLD,
        min_range=MIN_DETECTION_RANGE,
        max_range=MAX_DETECTION_RANGE,
        min_angle=MIN_DETECTION_ANGLE,
        max_angle=MAX_DETECTION_ANGLE,
    )
    button = Button(BUTTON_PIN)
    remaining_score = start_score
    shot_count = 0

    try:
        print("Démarrage du LiDAR...")
        lidar.start()
        lidar.warmup(n_scans=2)

        scan_iterator = lidar.iter_scans()
        if save_path:
            scan_iterator = scan_stream_with_binary(scan_iterator, save_path, lidar)

        print("Partie de fléchettes démarrée !")
        print("Appuyez sur le bouton GPIO27 pour lancer un nouveau coup.")
        print("Ctrl+C pour quitter.")

        while remaining_score > 0:
            print(f"\nCoup #{shot_count + 1}")
            print("Points restants :", remaining_score)
            print_dartboard()
            print("Appuyez sur le bouton pour démarrer le compte à rebours de 5 secondes...")

            button.wait_for_press()
            button.wait_for_release()
            print("Bouton pressé, lancement du compte à rebours...")

            for remaining in range(5, 0, -1):
                print(f"Affichage dans {remaining} seconde(s)...", end="\r", flush=True)
                time.sleep(1)

            print("Affichage du résultat...                         ")
            try:
                timestamp, scan, _ = next(scan_iterator)
                points = print_target_scan_summary(timestamp, scan)
                shot_count += 1
                if points <= remaining_score and points > 0:
                    remaining_score -= points
                    print(f"Points obtenus : {points}, points restants : {remaining_score}, coups utilisés : {shot_count}")
                    jouer_son_flechette("mario_1up")
                elif points > 0:
                    print(f"Points obtenus : {points}. Trop élevé pour terminer maintenant ! Score inchangé. Coups utilisés : {shot_count}")
                    jouer_son_flechette("rate")
                if remaining_score == 0:
                    print(f"Bravo ! Vous avez terminé la partie en {shot_count} coups.")
                    jouer_son_flechette("victoire")
                    break
            except StopIteration:
                print("Aucun scan disponible après l'attente.")
                jouer_son_flechette("rate")
                break


    except KeyboardInterrupt:
        print("\nPartie interrompue par l'utilisateur.")

    finally:
        button.cleanup()
        _cleanup_buzzer()
        print("Arrêt du LiDAR...")
        lidar.stop()


if __name__ == "__main__":
    GPIO.setmode(GPIO.BCM)
    GPIO.setwarnings(False)

    parser = argparse.ArgumentParser(description="Scan cible en temps réel autour du LiDAR avec zones.")
    parser.add_argument(
        "--save-path", "-s",
        type=str,
        default=None,
        help="Chemin où sauvegarder les scans au format lscan.",
    )
    parser.add_argument(
        "--zones", "-z",
        type=int,
        default=20,
        help="Nombre de zones angulaires à afficher (par défaut 20).",
    )
    parser.add_argument(
        "--start-score", "-S",
        type=int,
        default=301,
        help="Score initial de la partie de fléchettes (par défaut 301).",
    )
    args = parser.parse_args()

    main(args.save_path, start_score=args.start_score)
