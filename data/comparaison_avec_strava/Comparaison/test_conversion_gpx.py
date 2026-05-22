import data.comparaison_avec_strava.Comparaison.conversion_gpx as conversion_gpx
import pandas

fichier_gpx = "resultats_test/test_gpx.gpx"
arrivee_csv = "resultats_test/res_csv.csv"
conversion_gpx.convert_gpx_to_csv(fichier_gpx, arrivee_csv)
resultat = pandas.read_csv(arrivee_csv)
print(resultat)

