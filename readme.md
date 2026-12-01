# Turisty — Soumission 3



## Installation et lancement sous Windows


```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe .\src\main.py
```

Ouvrir http://127.0.0.1:8000 dans le navigateur. Laisser le terminal ouvert. Ctrl+C arrête le serveur. `/docs` permet de consulter et tester les routes de l’API. Pour les routes protégées testées depuis `/docs`, une connexion crée le cookie et le champ `Csrf` retourné doit être envoyé dans l’en-tête `X-CSRF-Token` (un client HTTP convient aussi). Le site ajoute cet en-tête automatiquement.

Autre lancement, après installation des dépendances :

```powershell
.\.venv\Scripts\python.exe -m uvicorn main:app --app-dir src --host 127.0.0.1 --port 8000
```

Le schéma, ses migrations additives et les lieux fictifs de démonstration sont préparés au démarrage avec les deux méthodes. Aucune connexion Internet n’est nécessaire au lancement. Les données SQLite du ZIP sont une photographie historique des données publiques, pas une promesse de prix ou d’horaires actuels.

## Fonctions disponibles

- Catalogue SQLite, recherche par titre, catégorie, intérêt et prix maximal, fiche détaillée et pagination.
- Compte fictif à créer depuis « Se connecter → Créer un compte ». Aucun compte et aucun mot de passe prédéfinis.
- Programme de 1 à 3 jours, une attraction par jour, critères, dates, coûts et budget restant.
- Sauvegarde, relecture et suppression des programmes de son compte.
- Création d’une sortie future, demande de participation, acceptation ou refus par l’organisateur.
- Erreurs affichées dans les formulaires. Protection des accès aux programmes et aux décisions de sorties.

Le coût comprend uniquement les activités choisies. Les événements à prix inconnu sont exclus du générateur. Les informations d’âge absentes sont signalées et ne permettent pas de garantir l’admissibilité. Les coordonnées apparaissent dans les fiches lorsqu’elles existent. La carte interactive, le chat et l’administration avancée restent hors de cette version finale.

## Données publiques et démonstration

Le ZIP conserve la base publique reçue. Si elle est absente, le programme ajoute neuf activités fictives signalées « Démo » : arts, cuisine, musique, nature et prix inconnu. Leurs dates vont du jour de leur création à un an plus tard. Les données ne sont pas renouvelées silencieusement aux lancements suivants. Pour une démonstration après cette période, utiliser une base de test neuve ou réinitialiser volontairement la base.

Pour actualiser les événements de Montréal avant de lancer le serveur :

```powershell
.\.venv\Scripts\python.exe .\src\main.py --sync
```

Le téléchargement a des délais d’attente et une limite de taille. En cas d’indisponibilité, un message apparaît et le serveur conserve les données locales. Des tests simulent ces erreurs. Le téléchargement réel n’a pas abouti dans l’environnement de vérification fourni.

La commande suivante **efface tous les comptes, séjours et sorties de la base locale**, puis prépare une nouvelle base de démonstration :

```powershell
.\.venv\Scripts\python.exe .\src\main.py --reset
```

`TURISTY_DB` permet de choisir un autre fichier SQLite, notamment pour des tests isolés. Les tests ajoutés utilisent des bases temporaires.

## Tests

```powershell
.\.venv\Scripts\python.exe .\tester.py
.\.venv\Scripts\python.exe .\src\test_sorties.py
```

`tester.py` prépare une base si nécessaire avant de lancer tous les tests `unittest`. Les six scénarios historiques de Matheus s’exécutent avec la deuxième commande et affichent attendu, observé et verdict. `tester.py --rapport` actualise la preuve JSON locale dans `docs`.

## Documentation finale

- [Contributions et aide reçue](docs/Soumission_3_Contributions.md)
- [Dossier technique](docs/Dossier_Technique_Soumission3.docx)
- [Plan et résultats des tests](docs/Plan_tests_final.md)
- [Résultats détaillés automatisés](docs/Resultats_tests.json)
- [Rapport historique de la soumission 2](docs/Rapport_de_Progression.md)


## Sécurité et portée

Utiliser des renseignements fictifs. Les mots de passe sont hachés avec scrypt et un sel aléatoire. Les sessions expirent après 12 heures, sont révocables et utilisent un cookie HttpOnly SameSite Strict. Le jeton de session est haché dans SQLite. Les écritures authentifiées vérifient un jeton CSRF et l’identité du compte côté serveur. Les requêtes SQL utilisent des paramètres.

Serveur de démonstration local, lancé sur `127.0.0.1`. Une mise en ligne publique nécessiterait notamment HTTPS, limites de tentatives de connexion, exploitation et sauvegardes adaptées. Aucun déploiement public n’est inclus.

