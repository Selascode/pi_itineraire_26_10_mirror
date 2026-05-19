
def reperage(pos, points_arrivee, rayon):
    # prend en argument une liste de pts qui sont des coordonées de balises
    # renvoie un booléen correspondant à s'il faut biper ou non
    buzzer = false
    for pt in points_arrivee :
        if (distance(pt, pos) < rayon):
            buzzer = true
    return buzzer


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


def principale(points_arrivee) :
    while(true):
        # recuperer la position
        # pos = ... 
        if (reperage(pos, points_arrivee, 5)) :
            print()