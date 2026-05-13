import time
import threading
from sensors.GNSS import GNSS
from config import GNSS_DEVICE_ADDR, MODE_GNSS

from core.gnss_position import gnss_position

import smbus2

def gnss_worker(state, lock, stop_event):
    """
    Simule un capteur A
    """
    gnss = GNSS(1, GNSS_DEVICE_ADDR)
    gnss.initialisation(MODE_GNSS)

    while not stop_event.is_set():
        data = time.time()

        with lock:
            state["imu"] = data

        print(f"[imu] Nouvelle donnée : {data:.3f}")
        time.sleep(0.5)


def imu_worker(state, lock, stop_event):
    """
    Simule un capteur B
    """
    while not stop_event.is_set():
        data = time.time()

        with lock:
            state["gnss"] = data

        print(f"[gnss] Nouvelle donnée : {data:.3f}")
        time.sleep(0.8)


def main():
    # État partagé entre threads
    state = {
        "imu": None,
        "gnss": None,
    }

    lock = threading.Lock()
    stop_event = threading.Event()

    # Création des threads
    thread_a = threading.Thread(
        target=imu_worker,
        args=(state, lock, stop_event),
        daemon=True
    )

    thread_b = threading.Thread(
        target=gnss_worker,
        args=(state, lock, stop_event),
        daemon=True
    )

    print("Démarrage des threads...")

    thread_a.start()
    thread_b.start()

    try:
        while True:
            with lock:
                a = state["imu"]
                b = state["gnss"]

            print(f"[MAIN] A={a} | B={b}")
            time.sleep(1)

    except KeyboardInterrupt:
        print("\nArrêt demandé")

    finally:
        stop_event.set()
        thread_a.join(timeout=1)
        thread_b.join(timeout=1)

        print("Fin du programme")


if __name__ == "__main__":
    main()