import argparse
import comparaison_donnees
from ekf_fusion import run_pipeline, EKFConfig
from conversion_gpx import convert_gpx_to_csv
import tempfile
import os


def main():
    parser = argparse.ArgumentParser(description="EKF + comparaison Strava GPX")

    parser.add_argument(
        "--strava_gpx",
        required=True,
        help="Chemin du fichier Strava .gpx"
    )

    parser.add_argument(
        "--gnss",
        required=True,
        help="Chemin du fichier GNSS brut (CSV)"
    )

    parser.add_argument(
        "--imu",
        required=True,
        help="Chemin du fichier IMU brut (CSV)"
    )

    args = parser.parse_args()

    print("Conversion GPX → CSV...\n")

    # fichier temporaire propre
    temp_csv = tempfile.NamedTemporaryFile(delete=False, suffix=".csv")
    temp_csv_path = temp_csv.name
    temp_csv.close()

    # 1. conversion GPX -> CSV
    convert_gpx_to_csv(args.strava_gpx, temp_csv_path)

    print(f"Strava converti : {temp_csv_path}\n")

    print("Lancement EKF...\n")

    # 2. EKF
    config = EKFConfig()

    traj = run_pipeline(
        gps_path=args.gnss,
        imu_path=args.imu,
        config=config,
        show_plots=False
    )

    print("EKF terminé.\n")
    print("Comparaison Strava...\n")

    # 3. comparaison
    comparaison_donnees.comparaison_donnees(
        traj,
        temp_csv_path
    )


if __name__ == "__main__":
    main()