import math
from datetime import date, timedelta
from catalogue import filtrer_lieux
from catalogue_service import disponible
from database.catalogue_repository import charger_catalogue


def generer_programme(lieux, budget_total, nb_personnes, duree_jours,
                      interet=None, tranche_age=None, date_debut=None, categorie=None):
    if (isinstance(budget_total, bool) or not isinstance(budget_total, (int, float))
            or not math.isfinite(budget_total) or budget_total < 0):
        raise ValueError('Le budget total doit être un nombre positif ou nul.')
    if type(nb_personnes) is not int or not 1 <= nb_personnes <= 100:
        raise ValueError('Le nombre de personnes doit être compris entre 1 et 100.')
    if type(duree_jours) is not int or not 1 <= duree_jours <= 3:
        raise ValueError('La durée du séjour doit être de 1 à 3 jours.')
    debut = None
    if date_debut is not None:
        try:
            debut = date.fromisoformat(str(date_debut))
        except ValueError as erreur:
            raise ValueError('La date de début est invalide.') from erreur
        if debut < date.today():
            raise ValueError('Le séjour doit commencer aujourd’hui ou plus tard.')
    disponibles = []
    for lieu in filtrer_lieux(lieux, categorie=categorie, interet=interet,
                             tranche_age=tranche_age):
        prix = lieu.get('prix')
        if (isinstance(prix, bool) or not isinstance(prix, (int, float))
                or not math.isfinite(prix) or prix < 0):
            continue
        if lieu.get('unite_prix', 'Par personne') != 'Par personne':
            continue
        if lieu.get('id_lieu') is None or not lieu.get('nom'):
            continue
        disponibles.append(lieu)
    if len(disponibles) < duree_jours:
        raise ValueError("Il n'y a pas assez de lieux compatibles à prix connu.")
    # Trois jours au maximum : on recherche la combinaison valide la moins chère.
    meilleur = None
    meilleur_cout = math.inf

    def choisir(jour_index, utilises, selection, cout):
        nonlocal meilleur, meilleur_cout
        if cout >= meilleur_cout:
            return
        if jour_index == duree_jours:
            meilleur, meilleur_cout = selection[:], cout
            return
        jour = debut + timedelta(days=jour_index) if debut else None
        candidats = [lieu for lieu in disponibles
                     if lieu['id_lieu'] not in utilises and (jour is None or disponible(lieu, jour))]
        candidats.sort(key=lambda lieu: lieu['prix'])
        # Au plus trois identifiants seront utilisés. Les trois moins chers
        # disponibles ce jour suffisent pour une affectation optimale.
        uniques = []
        ids = set()
        for lieu in candidats:
            if lieu['id_lieu'] not in ids:
                uniques.append(lieu)
                ids.add(lieu['id_lieu'])
            if len(uniques) == duree_jours:
                break
        for lieu in uniques:
            choisir(jour_index + 1, utilises | {lieu['id_lieu']}, selection + [lieu],
                    round(cout + lieu['prix'] * nb_personnes, 2))

    choisir(0, set(), [], 0)
    if meilleur is None:
        raise ValueError('Aucun programme ne correspond aux dates et aux critères choisis.')
    if meilleur_cout > budget_total:
        raise ValueError('Aucun programme ne respecte ce budget.')
    journees = []
    for index, lieu in enumerate(meilleur):
        journees.append({'numero_jour': index + 1, 'id_lieu': lieu['id_lieu'],
                         'nom': lieu['nom'], 'latitude': lieu.get('latitude'),
                         'longitude': lieu.get('longitude'),
                         'date': (debut + timedelta(days=index)).isoformat() if debut else None,
                         'cout': round(lieu['prix'] * nb_personnes, 2)})
    return {'duree_jours': duree_jours, 'nb_personnes': nb_personnes,
            'budget_total': budget_total, 'date_debut': debut.isoformat() if debut else None,
            'interet': interet, 'tranche_age': tranche_age, 'categorie': categorie,
            'journees': journees, 'cout_total': meilleur_cout,
            'budget_restant': round(budget_total - meilleur_cout, 2)}


if __name__ == '__main__':
    catalogue = charger_catalogue()
    print('Attractions SQLite :', len(catalogue))
    print(generer_programme(catalogue, 150, 2, 2))
    for duree in (0, 4):
        try:
            generer_programme(catalogue, 150, 2, duree)
        except ValueError as erreur:
            print(erreur)
    payants = [{'id_lieu': 'test', 'nom': 'Lieu test', 'prix': 10}]
    try:
        generer_programme(payants, 1, 2, 1)
    except ValueError as erreur:
        print('Budget insuffisant :', erreur)
