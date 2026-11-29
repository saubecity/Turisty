from dataclasses import dataclass
from datetime import datetime, timedelta
import json
import math
import requests
from log import log_info, log_ok, log_warn
from database import connection


@dataclass
class DatasetMetadata:
    sync_handler: object
    dataset_id: str
    dataset_api: str
    cache_duration: timedelta = timedelta(hours=24)

    @property
    def package_url(self):
        return self.dataset_api + 'action/package_show?id=' + self.dataset_id

    def get_resource(self):
        try:
            with requests.get(self.package_url, timeout=(5, 20)) as response:
                response.raise_for_status()
                payload = response.json()
            if not isinstance(payload, dict):
                raise ValueError('La description du jeu de données doit être un objet JSON.')
            package = payload.get('result')
            if not payload.get('success') or not isinstance(package, dict):
                raise ValueError('Description du jeu de données invalide.')
            resources = package.get('resources')
            if not isinstance(resources, list):
                raise ValueError('Liste des ressources absente.')
            url = next((r.get('url') for r in resources if isinstance(r, dict)
                        and str(r.get('format', '')).upper() == 'GEOJSON'), None)
            if not isinstance(url, str) or not url.startswith('https://'):
                raise ValueError('Aucune ressource GeoJSON HTTPS disponible.')
            with requests.get(url, timeout=(5, 30), stream=True) as response:
                response.raise_for_status()
                data = download_with_progress(response, package.get('name', 'Montréal'))
            return json.loads(data)
        except (requests.RequestException, json.JSONDecodeError, UnicodeDecodeError) as erreur:
            raise ValueError('Le téléchargement des événements a échoué. Les données locales sont conservées.') from erreur

    def register_cache(self):
        with connection.get_db() as conn:
            _cache(conn, self)

    @property
    def cache_expired(self):
        with connection.get_db() as conn:
            row = conn.execute('SELECT expiration_date FROM dataset_metadata WHERE dataset_id=?',
                               (self.dataset_id,)).fetchone()
        try:
            return not row or datetime.now() > datetime.fromisoformat(row['expiration_date'])
        except ValueError:
            return True

    def update(self):
        if self.cache_expired:
            payload = self.get_resource()
            # Le cache ne devient valide qu'après la réussite du traitement.
            self.sync_handler(payload, self.dataset_id)
            self.register_cache()

    def sync(self):
        self.update()


def _cache(conn, dataset):
    maintenant = datetime.now()
    conn.execute('''INSERT INTO dataset_metadata VALUES (?,?,?,?)
        ON CONFLICT(dataset_id) DO UPDATE SET dataset_url=excluded.dataset_url,
        fetched_date=excluded.fetched_date,expiration_date=excluded.expiration_date''',
        (dataset.dataset_id, dataset.package_url, maintenant.isoformat(),
         (maintenant + dataset.cache_duration).isoformat()))


def download_with_progress(response, name):
    chunks, taille = [], 0
    for chunk in response.iter_content(chunk_size=8192):
        taille += len(chunk)
        if taille > 30 * 1024 * 1024:
            raise ValueError('La ressource dépasse la limite de 30 Mo.')
        chunks.append(chunk)
    return b''.join(chunks)


def _nombre(value, minimum, maximum):
    if isinstance(value, bool):
        return None
    try:
        value = float(value)
        return value if math.isfinite(value) and minimum <= value <= maximum else None
    except (ValueError, TypeError):
        return None


def general_sync_handler(geojson, dataset_id):
    if not isinstance(geojson, dict) or not isinstance(geojson.get('features'), list):
        raise ValueError('La ressource ne contient pas une liste GeoJSON valide.')
    rows = []
    for feature in geojson['features']:
        p = feature.get('properties') if isinstance(feature, dict) else None
        if not isinstance(p, dict) or not isinstance(p.get('titre'), str) or not p['titre'].strip():
            continue
        debut, fin = p.get('date_debut'), p.get('date_fin')
        if not isinstance(debut, str) or not isinstance(fin, str):
            continue
        try:
            start = datetime.fromisoformat(debut.replace('Z', '+00:00')).date()
            end = datetime.fromisoformat(fin.replace('Z', '+00:00')).date()
        except ValueError:
            continue
        if end < start:
            continue
        cout = p.get('cout')
        prix = 0 if isinstance(cout, str) and cout.strip().upper() == 'GRATUIT' else None
        geometry = feature.get('geometry') or {}
        coords = geometry.get('coordinates') if isinstance(geometry, dict) else None
        lat, lon = p.get('lat'), p.get('long')
        if isinstance(geometry, dict) and geometry.get('type') == 'Point' and isinstance(coords, list) and len(coords) >= 2:
            lon, lat = coords[:2]
        categorie = p.get('type_evenement')
        if not isinstance(categorie, str) or categorie.strip().lower() in ('', 'nan'):
            categorie = 'Autre'
        description = p.get('description') if isinstance(p.get('description'), str) else None
        adresse = p.get('adresse') if isinstance(p.get('adresse'), str) else None
        rows.append((p['titre'].strip(), description, categorie, start.isoformat(), end.isoformat(), prix,
                     _nombre(lat, -90, 90), _nombre(lon, -180, 180), dataset_id, adresse))
    if not rows:
        raise ValueError('Aucun événement valide reçu. Les données locales sont conservées.')
    with connection.get_db() as conn:
        conn.execute('''INSERT OR IGNORE INTO dataset_metadata VALUES (?,?,?,?)''',
                     (dataset_id, 'https://donnees.montreal.ca/', datetime.now().isoformat(), '1970-01-01'))
        conn.executemany('''INSERT INTO Attraction
            (NameAttraction,Description,TypeAttraction,date_debut,date_fin,PrixAttraction,
             Latitude,Longitude,dataset_id,AdresseAttraction) VALUES (?,?,?,?,?,?,?,?,?,?)
            ON CONFLICT(NameAttraction,date_debut,dataset_id) DO UPDATE SET
            Description=excluded.Description,TypeAttraction=excluded.TypeAttraction,
            date_fin=excluded.date_fin,PrixAttraction=excluded.PrixAttraction,
            Latitude=excluded.Latitude,Longitude=excluded.Longitude,AdresseAttraction=excluded.AdresseAttraction''', rows)
    log_ok(f'{len(rows)} événements synchronisés.')


datasets = [DatasetMetadata(general_sync_handler, '6a4cbf2c-c9b7-413a-86b1-e8f7081e2578',
                            'https://donnees.montreal.ca/api/3/', timedelta(days=2))]


def sync():
    erreurs = []
    for dataset in datasets:
        try:
            dataset.sync()
        except (ValueError, requests.RequestException) as erreur:
            erreurs.append(str(erreur))
            log_warn(str(erreur))
    return erreurs
