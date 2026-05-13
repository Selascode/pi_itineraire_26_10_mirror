import argparse
import threading
import time

from config.constants import GNSS_DEVICE_ADDR, LSM6DSO_ADDR, LIS3MDL_ADDR, GNSS_MODES
from config.parameters import ACCEL_FREQ, ACCEL_RANGE, GYRO_FREQ, GYRO_RANGE, MAGNETO_RANGE, MAGNETO_FREQ, MODE_GNSS
from sensors.GNSS.gnss import GNSS
from sensors.IMU.imu import initialize_sensors, read_IMU
from utils.CSVHandler import CSVHandler


def parse_gnss_mode(mode):
    """Convertit une option de mode GNSS en code numérique attendu par le module."""
    if isinstance(mode, str):
        if mode.isdigit():
            return int(mode)
        return GNSS_MODES.get(mode.lower(), GNSS_MODES.get(MODE_GNSS, 7))
    return mode


def create_csv_writer(path, header):
    if path is None:
        return None

    if not path.endswith('.csv'):
        path += '.csv'

    writer = CSVHandler(path)
    writer.create_csv_with_header(header)
    return writer


def imu_worker(stop_event, csv_path):
    """Thread d'acquisition IMU."""
    interval = 1.0 / min(ACCEL_FREQ, GYRO_FREQ)
    writer = create_csv_writer(csv_path, ['Timestamp', 'Accel X', 'Accel Y', 'Accel Z', 'Gyro X', 'Gyro Y', 'Gyro Z', 'Magneto X', 'Magneto Y', 'Magneto Z'])

    initialize_sensors(LSM6DSO_ADDR, LIS3MDL_ADDR, ACCEL_RANGE, ACCEL_FREQ, GYRO_RANGE, GYRO_FREQ, MAGNETO_RANGE, MAGNETO_FREQ)
    print(f"IMU démarrée, enregistrement dans {csv_path or 'aucun fichier'}")

    try:
        while not stop_event.is_set():
            start_time = time.time()
            accel_x, accel_y, accel_z, gyro_x, gyro_y, gyro_z, magneto_x, magneto_y, magneto_z = read_IMU(LSM6DSO_ADDR, LIS3MDL_ADDR, ACCEL_RANGE, GYRO_RANGE, MAGNETO_RANGE)
            timestamp = time.time()

            if writer is not None:
                writer.append_row([timestamp, accel_x, accel_y, accel_z, gyro_x, gyro_y, gyro_z, magneto_x, magneto_y, magneto_z])

            #print(f"[IMU] {timestamp:.3f} | Accel: {accel_x:.3f}, {accel_y:.3f}, {accel_z:.3f} | Gyro: {gyro_x:.3f}, {gyro_y:.3f}, {gyro_z:.3f}")

            elapsed = time.time() - start_time
            time.sleep(max(0, interval - elapsed))

    except Exception as exc:
        print(f"Erreur IMU : {exc}")

    print("Thread IMU arrêté")


def gnss_worker(stop_event, csv_path, mode):
    """Thread d'acquisition GNSS."""
    gnss = GNSS(1, GNSS_DEVICE_ADDR)
    gnss.initialisation(mode)
    writer = create_csv_writer(csv_path, ['Timestamp', 'UTC', 'Latitude', 'Longitude', 'Altitude', 'Satellites', 'COG', 'SOG'])

    print(f"GNSS démarré, enregistrement dans {csv_path or 'aucun fichier'}")

    try:
        while not stop_event.is_set():
            gnss.wait_for_next_scan(timeout=1.0)
            if stop_event.is_set():
                break

            if not gnss.reception_ok:
                print("[GNSS] signal insuffisant, réessai...")
                continue

            if writer is not None:
                writer.append_row([
                    gnss.timestamp,
                    str(gnss.utc),
                    gnss.latitude.coordinates_DD,
                    gnss.longitude.coordinates_DD,
                    gnss.altitude,
                    gnss.number_satellites,
                    gnss.COG,
                    gnss.SOG,
                ])

            #print(f"[GNSS] {gnss.utc} | lat={gnss.latitude.coordinates_DD:.6f} lon={gnss.longitude.coordinates_DD:.6f} sats={gnss.number_satellites}")

    except Exception as exc:
        print(f"Erreur GNSS : {exc}")

    print("Thread GNSS arrêté")


def main():
    parser = argparse.ArgumentParser(description="Acquisition simultanée IMU et GNSS avec deux fichiers CSV séparés.")
    parser.add_argument('--imu-csv', type=str, default='data/imu_data.csv', help='Chemin du fichier CSV IMU')
    parser.add_argument('--gnss-csv', type=str, default='data/gnss_data.csv', help='Chemin du fichier CSV GNSS')
    parser.add_argument(
        '--mode',
        type=str,
        default=MODE_GNSS,
        help='Mode GNSS à utiliser. Exemples : gps, beidou, glonass, gps_beidou, gps_glonass, beidou_glonass, gps_beidou_glonass'
    )
    args = parser.parse_args()

    stop_event = threading.Event()

    gnss_mode = parse_gnss_mode(args.mode)

    thread_imu = threading.Thread(target=imu_worker, args=(stop_event, args.imu_csv), daemon=True)
    thread_gnss = threading.Thread(target=gnss_worker, args=(stop_event, args.gnss_csv, gnss_mode), daemon=True)

    print('Démarrage des threads IMU et GNSS...')
    thread_imu.start()
    thread_gnss.start()

    try:
        while thread_imu.is_alive() and thread_gnss.is_alive():
            time.sleep(0.5)
    except KeyboardInterrupt:
        print(' \n Arrêt demandé par l utilisateur')
    finally:
        stop_event.set()
        thread_imu.join(timeout=2)
        thread_gnss.join(timeout=2)
        print('Acquisition terminée.')


if __name__ == '__main__':
    main()