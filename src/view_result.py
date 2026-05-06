import pandas as pd
import matplotlib.pyplot as plt

df_final = pd.read_csv('resultat_final_gps.csv')
df_raw = pd.read_csv('gps.csv')

plt.figure(figsize=(12, 7))

# Points GPS bruts
plt.scatter(df_raw['lon'], df_raw['lat'], color='red', alpha=0.4, s=20, label='GPS Brut')

# Trajectoire Fusionnée (On ignore les 2 premières lignes pour supprimer le trait)
plt.plot(df_final['longitude'].iloc[2:], df_final['latitude'].iloc[2:], 
         color='blue', linewidth=2, label='Trajectoire Fusionnée (Lisse)')

plt.xlabel('Longitude')
plt.ylabel('Latitude')
plt.title('Fusion de données - Trajectoire Nettoyée')
plt.legend()
plt.grid(True, linestyle='--', alpha=0.7)
plt.show()