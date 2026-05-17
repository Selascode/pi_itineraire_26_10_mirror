import argparse
import time

from sensors.LIDAR.lidar import LIDAR
from utils.Button import Button
from utils.LidarFileHandler import LidarBinaryWriter
from config import (
    PORT_LIDAR,
    MIN_DETECTION_ANGLE,
    MAX_DETECTION_ANGLE,
    QUALITY_THRESHOLD,
    MIN_DETECTION_RANGE,
    MAX_DETECTION_RANGE,
)


def angle_to_zone(angle, zones=20):
    """Retourne le numéro de zone (1..zones) pour un angle donné."""
    normalized = angle % 360.0
    zone_size = 360.0 / zones
    zone = int(normalized // zone_size) + 1
    return min(max(zone, 1), zones)


def dartboard_zone(zone, zones=20):
    """Remappe les zones selon l'ordre d'une cible de fléchettes pour 20 secteurs."""
    if zones != 20:
        return zone

    dartboard_order = [
        1, 18, 4, 13, 6, 10, 15, 2, 17, 3,
        19, 7, 16, 8, 11, 14, 9, 12, 5, 20,
    ]
    return dartboard_order[zone - 1]


def print_dartboard(zones=20):
    """Affiche une représentation simple de la cible de fléchettes dans le terminal."""
    if zones != 20:
        print("Affichage de la cible uniquement disponible pour 20 zones.")
        return

    dartboard_order = [
        1, 18, 4, 13, 6, 10, 15, 2, 17, 3,
        19, 7, 16, 8, 11, 14, 9, 12, 5, 20,
    ]

    print("Cible de fléchettes :")
    print("  " + "  ".join(f"{n:>2}" for n in dartboard_order[:10]))
    print("  " + "  ".join(f"{n:>2}" for n in dartboard_order[10:]))
    print("(Ordre des zones dans le sens horaire)")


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


def print_target_scan_summary(timestamp, scan, zones=20):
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
    raw_zone = angle_to_zone(angle, zones=zones)
    zone = dartboard_zone(raw_zone, zones=zones)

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
        f"Zone {zone}/{zones} (ordre fléchettes), distance {distance_cm:.1f} cm, points {points}"
    )
    return points


def main(save_path=None, zones=20, button_pin=27, start_score=301):
    print("Connexion au LiDAR...")
    lidar = LIDAR(
        PORT_LIDAR,
        quality_threshold=QUALITY_THRESHOLD,
        min_range=MIN_DETECTION_RANGE,
        max_range=MAX_DETECTION_RANGE,
        min_angle=MIN_DETECTION_ANGLE,
        max_angle=MAX_DETECTION_ANGLE,
    )
    button = Button(button_pin)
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
            print_dartboard(zones=zones)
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
                points = print_target_scan_summary(timestamp, scan, zones=zones)
                shot_count += 1
                if points <= remaining_score and points > 0:
                    remaining_score -= points
                    print(f"Points obtenus : {points}, points restants : {remaining_score}, coups utilisés : {shot_count}")
                elif points > 0:
                    print(f"Points obtenus : {points}. Trop élevé pour terminer maintenant ! Score inchangé. Coups utilisés : {shot_count}")

                if remaining_score == 0:
                    print(f"Bravo ! Vous avez terminé la partie en {shot_count} coups.")
                    break
            except StopIteration:
                print("Aucun scan disponible après l'attente.")
                break

    except KeyboardInterrupt:
        print("\nPartie interrompue par l'utilisateur.")

    finally:
        button.cleanup()
        print("Arrêt du LiDAR...")
        lidar.stop()


if __name__ == "__main__":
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

    main(args.save_path, zones=args.zones, start_score=args.start_score)
