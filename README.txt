AK BATICOM ERP PRO - VERSION LOCALE COMPLETE (BASE FONCTIONNELLE)

WINDOWS :
1. Extraire le ZIP et ouvrir AK-BATICOM-ERP-FINAL dans VS Code.
2. Terminal PowerShell : py -m venv .venv
3. .\.venv\Scripts\python.exe -m pip install -r requirements.txt
4. .\.venv\Scripts\python.exe setup_password.py
5. .\.venv\Scripts\python.exe -m streamlit run app.py
6. Ouvrir http://localhost:8501

Sections : dashboard, clients, fournisseurs, materiaux, materiel, employes, salaires, projets, achats, depenses, stock, entretien, factures, devis, paiements, rapports, parametres.
Base SQLite creee automatiquement au premier lancement. Export Excel, apercus PDF, sauvegarde manuelle.

LIMITES IMPORTANTES :
- Cette livraison fonctionne en local uniquement. Ne publiez pas directement sur Internet.
- Une vraie version multi-appareils exige une base PostgreSQL hebergee, sauvegardes automatiques et authentification serveur robuste.
- Le mot de passe n'est pas visible dans le terminal; secrets.toml et .db ne doivent jamais etre publies.
- Les calculs de paie et les documents PDF sont indicatifs, a verifier pour usage legal en Algerie.
- Les selections utilisent des listes consultables; les suggestions texte avancees restent a ameliorer.
- Les changements de taux de salaire sont historises; ne supprimez pas les anciens enregistrements.
