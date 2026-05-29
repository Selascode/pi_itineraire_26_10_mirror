# config_mission.py
import json
import sys
import os
import folium
import webbrowser

CONFIG_FILE = "mission.json"


def charger_config():
    """
    python main.py 
    python main.py mission.json
    """
    if len(sys.argv) > 1:
        fichier = sys.argv[1]
        return depuis_fichier(fichier)
    else:
        return depuis_terminal()


def depuis_fichier(path: str):
    if not os.path.exists(path):
        print(f"[ERREUR] Fichier introuvable: {path}")
        sys.exit(1)

    with open(path, "r") as f:
        data = json.load(f)

    targets = data["balises"]
    rayon = data.get("zone_radius_m", 10)

    print(f"[CONFIG] {len(targets)} balise(s) chargée(s) depuis {path}")
    generer_carte(targets, rayon)
    return targets, rayon


def depuis_terminal():
    print("=== Configuration de la mission ===")
    n     = int(input("Nombre de balises : "))
    rayon = int(input("Rayon de zone (m) [défaut 10] : ") or "10")

    targets = []
    for i in range(n):
        print(f"\n--- Balise {i+1}/{n} ---")
        Latitude = float(input("  Latitude  : "))
        Longitude = float(input("  Longitude : "))
        qr  = input("  Contenu QR : ")
        targets.append({"Latitude": Latitude, "Longitude": Longitude, "qr": qr})

    generer_carte(targets, rayon)

    print("\nVérifiez la carte ouverte dans le navigateur.")
    ok = input("Confirmer ? (o/n) : ").strip().lower()
    if ok != "o":
        print("Annulé.")
        sys.exit()

    sauver = input("Sauvegarder dans mission.json ? (o/n) : ").strip().lower()
    if sauver == "o":
        with open(CONFIG_FILE, "w") as f:
            json.dump({"zone_radius_m": rayon, "balises": targets}, f, indent=2)
        print(f"✓ Sauvegardé dans {CONFIG_FILE}")

    return targets, rayon


def generer_carte(targets, rayon):
    centre = [targets[0]["Latitude"], targets[0]["Longitude"]]
    m = folium.Map(location=centre, zoom_start=17)
    folium.LatLngPopup().add_to(m)

    colors = ["green", "blue", "red", "orange", "purple"]
    for i, t in enumerate(targets):
        color = colors[i % len(colors)]
        folium.Marker(
            location=[t["Latitude"], t["Longitude"]],
            popup=f"Balise {i+1} - Valeut QR Code : {t['qr']}",
            icon=folium.Icon(color=color, icon="flag")
        ).add_to(m)
        folium.Circle(
            location=[t["Latitude"], t["Longitude"]],
            radius=rayon, color=color,
            fill=True, fill_opacity=0.15
        ).add_to(m)

    m.save("preview_mission.html")
    webbrowser.open("file://" + os.path.abspath("preview_mission.html"))