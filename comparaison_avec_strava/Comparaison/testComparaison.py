import comparaison_donnees
import pandas


strava_csv = "resultats_test/vrai_2_104_500_104_bg.csv"
physique_csv = "resultats_test/GNSS_2_104_500_104_bg.csv"
physique_apres_traitement = "resultats_test/resultat_code_selasi_GNSS.csv"

print("debut comparaison :")
print("")
comparaison_donnees.comparaison_donnees(physique_csv,strava_csv)

