import folium
"""
- Si arg mettre ArgParse pour les fichiers 
- Sinon mettre un mode intéractif 
"""
def demander_config()-> [tuple,int,str] : 
    print("==========================")
    print("Configuration de la mission")
    print("==========================")
    lat = float(input("Latitude cible  : "))
    lon = float(input("Longitude cible : "))
    rayon = int(input("Rayon de zone (m) [défaut 10] : ") or "10")
    qr = input("Contenu QR attendu : ")

    # Carte de visualisation 
    m = folium.Map(location=[lat, lon], zoom_start=18)
    folium.Marker(
        location=[lat, lon],
        popup=f"Cible : {lat}, {lon}",
        icon=folium.Icon(color="green", icon="flag")
    ).add_to(m)

    folium.Circle(
        location=[lat, lon],
        radius=rayon,
        color="green",
        fill=True,
        fill_opacity=0.2,
        popup=f"Zone : {rayon} m"
    ).add_to(m)
    m.save("preview.html")
    #Ouverture web auto
    import webbrowser, os
    webbrowser.open("file://" + os.path.abspath("preview.html"))
    #Confirmation terminale
    print(f"\nVérifie la carte ouverte dans le navigateur.")
    print(f"  TARGET        = ({lat}, {lon})")
    print(f"  ZONE_RADIUS_M = {rayon}")
    print(f"  QR_ATTENDU    = {qr}")
    ok = input("\nConfirmer ? (o/n) : ").strip().lower()

    if ok == "o":
        print("Configuration validée")
    else:
        print("Configuation échouée réesayé")
    return (lat,lon),rayon,qr
