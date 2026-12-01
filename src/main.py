from contextlib import asynccontextmanager
from datetime import date
from pathlib import Path
import hmac
import sqlite3

from fastapi import FastAPI, Depends, HTTPException, Query, Request, Response, Header
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field

from database import connection
from database.demo import preparer_demo
from database.programme_repository import sauvegarder_programme, lister_programmes, supprimer_programme
from catalogue import filtrer_lieux, trouver_lieu
from catalogue_service import catalogue_complet
from programme import generer_programme
import comptes
import sorties_service

WEB = Path(__file__).parent / 'web'
COOKIE = 'turisty_session'


@asynccontextmanager
async def lifespan(app):
    connection.init_schema()
    preparer_demo()
    yield


app = FastAPI(title='Turisty', version='3.0', lifespan=lifespan)
app.mount('/static', StaticFiles(directory=WEB), name='static')


@app.middleware('http')
async def origine_et_entetes(request: Request, call_next):
    if request.method in ('POST', 'PUT', 'PATCH', 'DELETE'):
        origin = request.headers.get('origin')
        if origin and origin.rstrip('/') != str(request.base_url).rstrip('/'):
            return JSONResponse({'detail': 'Origine de la requête refusée.'}, status_code=403)
    response = await call_next(request)
    response.headers['X-Content-Type-Options'] = 'nosniff'
    response.headers['X-Frame-Options'] = 'DENY'
    response.headers['Referrer-Policy'] = 'same-origin'
    response.headers['Content-Security-Policy'] = "default-src 'self'; style-src 'self'; script-src 'self'; img-src 'self' data:; frame-ancestors 'none'" if not request.url.path.startswith('/docs') else "frame-ancestors 'none'"
    if request.url.path.startswith('/api/'):
        response.headers['Cache-Control'] = 'no-store'
    return response


@app.exception_handler(ValueError)
async def erreur_valeur(request, erreur):
    return JSONResponse({'detail': str(erreur)}, status_code=400)


@app.exception_handler(RequestValidationError)
async def erreur_validation(request, erreur):
    return JSONResponse({'detail': 'Vérifiez les champs, leurs limites et le format des dates.'}, status_code=422)


@app.exception_handler(sqlite3.Error)
async def erreur_sql(request, erreur):
    return JSONResponse({'detail': 'L’opération sur la base a échoué. Réessayez.'}, status_code=503)


def membre(request: Request, x_csrf_token: str | None = Header(default=None)):
    compte = comptes.compte_session(request.cookies.get(COOKIE))
    if not compte:
        raise HTTPException(401, 'Connectez-vous pour continuer.')
    if request.method != 'GET' and not hmac.compare_digest(x_csrf_token or '', compte['Csrf']):
        raise HTTPException(403, 'Rechargez la page avant de réessayer.')
    return compte


class Donnees(BaseModel):
    model_config = ConfigDict(extra='forbid')


class Connexion(Donnees):
    courriel: str = Field(max_length=254)
    mot_de_passe: str = Field(min_length=1, max_length=128)


class Inscription(Connexion):
    nom: str = Field(min_length=2, max_length=80)


class Criteres(Donnees):
    budget_total: float = Field(ge=0, le=1000000, allow_inf_nan=False, strict=True)
    nb_personnes: int = Field(ge=1, le=100, strict=True)
    duree_jours: int = Field(ge=1, le=3, strict=True)
    date_debut: date
    interet: str | None = Field(default=None, max_length=80)
    tranche_age: str | None = Field(default=None, max_length=80)
    categorie: str | None = Field(default=None, max_length=80)


class Sauvegarde(Criteres):
    nom: str = Field(min_length=1, max_length=100)


class NouvelleSortie(Donnees):
    id_attraction: int = Field(gt=0, strict=True)
    date_heure: str = Field(max_length=30)
    places: int = Field(ge=1, le=100, strict=True)


class Decision(Donnees):
    statut: str = Field(max_length=20)


@app.get('/', include_in_schema=False)
def accueil():
    return FileResponse(WEB / 'index.html')


@app.get('/api/catalogue', tags=['Catalogue'])
def catalogue(q: str = '', categorie: str | None = None, interet: str | None = None,
              budget_max: float | None = Query(default=None, ge=0, allow_inf_nan=False),
              tranche_age: str | None = None, a_venir: bool = True,
              page: int = Query(default=1, ge=1), taille: int = Query(default=12, ge=1, le=100)):
    lieux = filtrer_lieux(catalogue_complet(), budget_max, categorie, interet, tranche_age)
    if q:
        lieux = [lieu for lieu in lieux if q.casefold() in lieu['nom'].casefold()]
    if a_venir:
        today = date.today().isoformat()
        lieux = [lieu for lieu in lieux if not lieu['date_fin'] or lieu['date_fin'][:10] >= today]
    debut = (page - 1) * taille
    return {'total': len(lieux), 'page': page, 'items': lieux[debut:debut + taille]}


@app.get('/api/catalogue/options', tags=['Catalogue'])
def options():
    lieux = catalogue_complet()
    return {'categories': sorted({lieu['categorie'] for lieu in lieux}),
            'interets': sorted({i for lieu in lieux for i in lieu['interets']}),
            'total': len(lieux), 'date': date.today().isoformat()}


@app.get('/api/catalogue/{id_lieu}', tags=['Catalogue'])
def detail_lieu(id_lieu: str):
    lieu = trouver_lieu(catalogue_complet(), id_lieu)
    if not lieu:
        raise HTTPException(404, 'Attraction introuvable.')
    return lieu


@app.post('/api/comptes', status_code=201, tags=['Comptes'])
def inscription(infos: Inscription):
    identifiant = comptes.creer_compte(infos.nom, infos.courriel, infos.mot_de_passe)
    return {'id_compte': identifiant, 'message': 'Compte créé. Vous pouvez vous connecter.'}


@app.post('/api/connexion', tags=['Comptes'])
def connexion(infos: Connexion, request: Request, response: Response):
    try:
        jeton = comptes.ouvrir_session(infos.courriel, infos.mot_de_passe)
    except comptes.ErreurCompte as erreur:
        raise HTTPException(401, str(erreur)) from erreur
    ancien = request.cookies.get(COOKIE)
    if ancien:
        comptes.fermer_session(ancien)
    response.set_cookie(COOKIE, jeton, max_age=43200, httponly=True, samesite='strict',
                        secure=request.url.scheme == 'https')
    return comptes.compte_session(jeton)


@app.get('/api/moi', tags=['Comptes'])
def moi(request: Request):
    return {'compte': comptes.compte_session(request.cookies.get(COOKIE))}


@app.post('/api/deconnexion', tags=['Comptes'])
def deconnexion(request: Request, response: Response, compte=Depends(membre)):
    comptes.fermer_session(request.cookies[COOKIE])
    response.delete_cookie(COOKIE)
    return {'message': 'Déconnexion effectuée.'}


def calculer(criteres):
    return generer_programme(catalogue_complet(), **criteres)


@app.post('/api/programmes/generer', tags=['Programmes'])
def generer(criteres: Criteres):
    return calculer(criteres.model_dump())


@app.post('/api/programmes', status_code=201, tags=['Programmes'])
def sauvegarder(infos: Sauvegarde, compte=Depends(membre)):
    criteres = infos.model_dump(exclude={'nom'})
    programme = calculer(criteres)
    identifiant = sauvegarder_programme(compte['IdCompte'], infos.nom, programme)
    return {'id_programme': identifiant, 'programme': programme}


@app.get('/api/programmes', tags=['Programmes'])
def programmes(compte=Depends(membre)):
    return lister_programmes(compte['IdCompte'])


@app.delete('/api/programmes/{identifiant}', tags=['Programmes'])
def supprimer(identifiant: int, compte=Depends(membre)):
    supprimer_programme(compte['IdCompte'], identifiant)
    return {'message': 'Programme supprimé.'}


@app.get('/api/sorties', tags=['Sorties'])
def sorties(request: Request):
    compte = comptes.compte_session(request.cookies.get(COOKIE))
    return sorties_service.lister_sorties(compte['IdCompte'] if compte else None)


@app.post('/api/sorties', status_code=201, tags=['Sorties'])
def creer_sortie(infos: NouvelleSortie, compte=Depends(membre)):
    identifiant = sorties_service.creer_sortie(compte['IdCompte'], infos.id_attraction, infos.date_heure, infos.places)
    return {'id_sortie': identifiant}


@app.post('/api/sorties/{identifiant}/demandes', status_code=201, tags=['Sorties'])
def participer(identifiant: int, compte=Depends(membre)):
    return sorties_service.participer(compte['IdCompte'], identifiant)


@app.get('/api/demandes', tags=['Sorties'])
def demandes(compte=Depends(membre)):
    return sorties_service.demandes_organisateur(compte['IdCompte'])


@app.patch('/api/sorties/{identifiant}/demandes/{id_membre}', tags=['Sorties'])
def decision(identifiant: int, id_membre: int, infos: Decision, compte=Depends(membre)):
    sorties_service.decider(compte['IdCompte'], identifiant, id_membre, infos.statut)
    return {'message': 'Décision enregistrée.'}


if __name__ == '__main__':
    import argparse
    import uvicorn
    from database import database, dataset
    parser = argparse.ArgumentParser(description='Turisty — serveur local')
    parser.add_argument('--reset', action='store_true', help='Efface la base locale avant le lancement')
    parser.add_argument('--sync', action='store_true', help='Actualise les données de Montréal avant le lancement')
    parser.add_argument('--port', type=int, default=8000)
    args = parser.parse_args()
    if args.reset:
        database.remove()
    connection.init_schema()
    preparer_demo()
    if args.sync:
        dataset.sync()
    uvicorn.run(app, host='127.0.0.1', port=args.port)
