from sensors.LIDAR.lidar import LIDAR
from utils.LidarFileHandler import LidarBinaryWriter
from config import (
    PORT_LIDAR,
    LIDAR_MIN_RANGE,
    LIDAR_MAX_RANGE,
    MIN_DETECTION_ANGLE,
    MAX_DETECTION_ANGLE,
    QUALITY_THRESHOLD,
    MIN_DETECTION_RANGE,
    MAX_DETECTION_RANGE
)
import argparse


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


def main(save_path=None):
    print("Connexion au LiDAR...")
    lidar = LIDAR(
        PORT_LIDAR,
        quality_threshold=QUALITY_THRESHOLD,
        min_range=MIN_DETECTION_RANGE,
        max_range=MAX_DETECTION_RANGE,
        min_angle=MIN_DETECTION_ANGLE,
        max_angle=MAX_DETECTION_ANGLE,
    )

    def print_target_scan_summary(timestamp, scan):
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
        print(
            f"{timestamp:.3f} - Cible détectée : angle {angle:.1f}°, distance {distance} mm, qualité {quality}"
        )


    try:
        print("Démarrage du LiDAR...")
        lidar.start()

        scan_iterator = lidar.iter_scans()
        if save_path:
            scan_iterator = scan_stream_with_binary(scan_iterator, save_path, lidar)

        print("Scan en temps réel autour du lidar (mode cible) :")
        for timestamp, scan, points in scan_iterator:
            print_target_scan_summary(timestamp, scan)

    except KeyboardInterrupt:
        print("\nStreaming interrompu par l'utilisateur.")

    finally:
        print("Arrêt du LiDAR...")
        lidar.stop()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--save-path", "-s",
        type=str,
        default=None,
        help="Chemin où sauvegarder les scans au format lscan."
    )
    args = parser.parse_args()

    main(args.save_path)