import argparse

from sensors.LIDAR.lidar import LIDAR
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
        return

    valid_points = [
        p for p in scan
        if p[0] >= QUALITY_THRESHOLD and MIN_DETECTION_RANGE <= p[2] <= MAX_DETECTION_RANGE
    ]

    if not valid_points:
        print(f"{timestamp:.3f} - Aucun point valide dans la plage de détection")
        return

    closest_point = min(valid_points, key=lambda p: p[2])
    quality, angle, distance = closest_point
    zone = angle_to_zone(angle, zones=zones)

    print(
        f"{timestamp:.3f} - Zone {zone}/{zones} - Cible détectée : angle {angle:.1f}°, distance {distance} mm, qualité {quality}"
    )


def main(save_path=None, zones=20):
    print("Connexion au LiDAR...")
    lidar = LIDAR(
        PORT_LIDAR,
        quality_threshold=QUALITY_THRESHOLD,
        min_range=MIN_DETECTION_RANGE,
        max_range=MAX_DETECTION_RANGE,
        min_angle=MIN_DETECTION_ANGLE,
        max_angle=MAX_DETECTION_ANGLE,
    )

    try:
        print("Démarrage du LiDAR...")
        lidar.start()
        lidar.warmup(n_scans=2)

        scan_iterator = lidar.iter_scans()
        if save_path:
            scan_iterator = scan_stream_with_binary(scan_iterator, save_path, lidar)

        print("Scan en temps réel autour du LiDAR (mode cible) :")
        print(f"360° découpés en {zones} zones. Zone 1 = [0°, {360/zones}°[.")

        for timestamp, scan, points in scan_iterator:
            print_target_scan_summary(timestamp, scan, zones=zones)

    except KeyboardInterrupt:
        print("\nStreaming interrompu par l'utilisateur.")

    finally:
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
    args = parser.parse_args()

    main(args.save_path, zones=args.zones)
