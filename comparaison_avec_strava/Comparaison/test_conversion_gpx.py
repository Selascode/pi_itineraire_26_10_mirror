import conversion_gpx
import pandas

fichier_gpx = "resultats_test/2_104_500_104_bg.gpx"
arrivee_csv = "resultats_test/vrai_2_104_500_104_bg.csv"
conversion_gpx.convert_gpx_to_csv(fichier_gpx, arrivee_csv)
resultat = pandas.read_csv(arrivee_csv)
print(resultat)

