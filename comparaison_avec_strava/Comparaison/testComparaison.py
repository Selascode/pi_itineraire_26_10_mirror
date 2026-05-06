import comparaison_donnees
import pandas


strava_csv = "resultats_test/strava.csv"
physique_csv = "resultats_test/physique.csv"
physique_faux_csv = "resultats_test/physique_faux.csv"

print("Sans points incohérent :")
print("")
comparaison_donnees.comparaison_donnees(physique_csv,strava_csv)
print("")
print("____________________________________________________________")
print("")
print("Avec points incohérents :")
print("")
comparaison_donnees.comparaison_donnees(physique_faux_csv,strava_csv)

