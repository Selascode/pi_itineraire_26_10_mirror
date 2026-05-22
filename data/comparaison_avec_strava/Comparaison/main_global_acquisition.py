import argparse
from postprocessing.ekf_fusion import run_pipeline, EKFConfig
from data.comparaison_avec_strava.Comparaison.conversion_gpx import convert_gpx_to_csv
from pathlib import Path


# utilisation :
#python main_global_acquisition.py \
#  --strava_gpx strava.gpx \
#  --gnss gnss.csv \
#  --imu imu.csv


def main():
    parser = argparse.ArgumentParser(description="EKF + comparaison Strava GPX")

    parser.add_argument("--strava_gpx", required=True)
    parser.add_argument("--gnss", required=True)
    parser.add_argument("--imu", required=True)

    args = parser.parse_args()

    print("Conversion GPX → CSV...\n")
    strava_csv = Path("strava_converted.csv")

    convert_gpx_to_csv(args.strava_gpx, str(strava_csv))

    print(f"Strava converti : {strava_csv}\n")

    print("Lancement EKF...\n")

    config = EKFConfig()

    traj = run_pipeline(
        gps_path=args.gnss,
        imu_path=args.imu,
        config=config,
        show_plots=False
    )

    print("EKF terminé.\n")
    print("Comparaison...\n")

    comparaison_donnees.comparaison_donnees(
        traj,
        strava_csv
    )


if __name__ == "__main__":
    main()