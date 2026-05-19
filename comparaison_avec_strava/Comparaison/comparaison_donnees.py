import numpy as np
import pandas

def comparaison_donnees (nom_fichier_donnees_physiques, nom_fichier_donnees_strava):
    donnees_physiques = pandas.read_csv(nom_fichier_donnees_physiques)
    donnees_strava = pandas.read_csv(nom_fichier_donnees_strava)
    if (len(donnees_physiques) != len(donnees_strava)) :
        print("Attention ! Données pas de même taille !")

    points_physique = list(zip(donnees_physiques["Lattitude"],donnees_physiques["Longitude"])) # car les colonnes sont de type Series 
    points_strava = list(zip(donnees_strava["Lattitude"],donnees_strava["Longitude"]))

    depart_strava = points_strava[0]
    depart_physique = points_physique[0]
    if (not points_egaux(depart_physique, depart_strava)) :
        print("Attention ! Départs théorique et pratique pas égaux !")

    # verification correspondance des donnees
    cpt_pts_incoherents = 0
    dist = 0
    for i in range(min(len(points_physique), len(points_strava))) : 
        dist = distance(points_physique[i], points_strava[i])
        print(f"valeur {i}")
        print(f"distance: {dist}")
        if dist > 1 :
            print(f"Mesure n° {i} incohérent, écart estimé : {dist}  m.")
            cpt_pts_incoherents+=1
    print("")
    print(f"Comparaison terminée. Nombre de points incohérents trouvés : {cpt_pts_incoherents}")



def points_egaux(pt_a, pt_b):
    return distance(pt_a, pt_b) <= 5

def distance (pt_a, pt_b):
    """
        DA,B = arccos (sin(ϕA) · sin(ϕB ) + cos(ϕA) · cos(ϕB ) · cos(λA − λB )) 
    """
    R = 6371000 #rayon de la terre en m

    lat1 = np.radians(pt_a[0])
    lon1 = np.radians(pt_a[1])

    lat2 = np.radians(pt_b[0])
    lon2 = np.radians(pt_b[1])

    qte = np.sin(lat1) * np.sin(lat2) + (np.cos(lat1) * np.cos(lat2) * np.cos(lon1 - lon2))
    qte = np.clip(qte, -1.0, 1.0)
    distance_angulaire = np.arccos(qte)
    
    distance_metres = distance_angulaire * R

    return distance_metres
