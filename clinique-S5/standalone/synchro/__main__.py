#!/usr/bin/env python3
"""
synchro : programme de rattrapage (un seul passage, à lancer à la main ou par cron).

  1. appelle l'API getAll de l'application Java (en-tête X-API-Key) ;
  2. génère les QR codes MANQUANTS sur le CDN (patients créés pendant que qrgen était arrêté) ;
  3. supprime les QR codes ORPHELINS (patients supprimés de la base).

Lancer depuis le dossier standalone/ :  python3 -m synchro --api-key MA_CLE
Code de sortie : 0 = tout va bien, 1 = erreur (API injoignable, génération ou suppression en échec).
"""
import argparse
import json
import os
import sys
import urllib.error
import urllib.request
from dataclasses import dataclass
from pathlib import Path

from qrcommun import ajouter_options_qr, chemin_qrcode, generer_pour_patient, log, verifier_options_qr

API_URL_DEFAUT = "http://localhost:8080/clinique-s5/api/patients/getAll"


@dataclass(frozen=True)
class Patient:
    id: int
    nom: str = ""


def fetch_patients(api_url: str, api_key: str, timeout: int = 10) -> list[Patient]:
    """Appelle getAll() et renvoie les patients valides."""
    requete = urllib.request.Request(api_url, headers={"X-API-Key": api_key, "Accept": "application/json"},
                                     method="GET")
    with urllib.request.urlopen(requete, timeout=timeout) as reponse:
        donnees = json.loads(reponse.read().decode("utf-8"))

    if not isinstance(donnees, list):
        raise ValueError("L'API getAll doit retourner une liste JSON.")

    patients = []
    for element in donnees:
        if not isinstance(element, dict) or element.get("id") is None:
            log(f"Patient ignoré : données invalides ({element!r})")
            continue
        try:
            patient_id = int(element["id"])
        except (TypeError, ValueError):
            log(f"Identifiant invalide : {element.get('id')!r}")
            continue
        if patient_id <= 0:
            log(f"Identifiant non valide : {patient_id}")
            continue
        patients.append(Patient(id=patient_id, nom=str(element.get("nom", ""))))
    return patients


def ids_sur_cdn(repertoire: Path) -> set[int]:
    """Ids des dossiers {repertoire}/patient/{id} présents sur le CDN (seuls les noms 100 % numériques comptent)."""
    racine = repertoire / "patient"
    if not racine.is_dir():
        return set()
    return {int(d.name) for d in racine.iterdir() if d.is_dir() and d.name.isascii() and d.name.isdigit()}


def supprimer_orphelin(repertoire: Path, patient_id: int) -> None:
    """Supprime le QR code (et les fichiers temporaires) du patient, puis les dossiers devenus vides.
    Le reste du dossier patient (autres fichiers éventuels) n'est jamais touché."""
    dossier_qr = chemin_qrcode(repertoire, patient_id).parent
    if dossier_qr.is_dir():
        for fichier in dossier_qr.glob(f"{patient_id}-qrcode*.jpeg"):
            fichier.unlink()
        try:
            dossier_qr.rmdir()
        except OSError:
            pass  # il reste d'autres fichiers : on laisse
    try:
        dossier_qr.parent.rmdir()
    except OSError:
        pass


def synchroniser(args: argparse.Namespace) -> int:
    patients = fetch_patients(args.api_url, args.api_key)
    ids_api = {p.id for p in patients}
    erreurs = 0

    # --- 1. QR codes manquants
    crees = 0
    for patient in sorted(patients, key=lambda p: p.id):
        try:
            if args.dry_run:
                if not chemin_qrcode(args.output_dir, patient.id).is_file():
                    log(f"[dry-run] créerait le QR code du patient {patient.id}")
                    crees += 1
            elif generer_pour_patient(args.output_dir, args.php_url, patient.id, force=args.force):
                log(f"QR code créé pour le patient {patient.id}")
                crees += 1
        except Exception as erreur:
            erreurs += 1
            log(f"ERREUR : QR code du patient {patient.id} non généré ({type(erreur).__name__}: {erreur})")

    # --- 2. QR codes orphelins
    orphelins = sorted(ids_sur_cdn(args.output_dir) - ids_api)
    supprimes = 0
    if orphelins and not ids_api and not args.autoriser_vide:
        # liste vide = très probablement un problème côté API/base, pas « tous les patients supprimés »
        log(f"ATTENTION : l'API ne renvoie aucun patient alors que le CDN en contient {len(orphelins)} : "
            f"aucune suppression (ajoutez --autoriser-vide si c'est voulu).")
    else:
        for patient_id in orphelins:
            try:
                if args.dry_run:
                    log(f"[dry-run] supprimerait le QR code orphelin du patient {patient_id}")
                else:
                    supprimer_orphelin(args.output_dir, patient_id)
                    log(f"QR code orphelin supprimé : patient {patient_id}")
                supprimes += 1
            except OSError as erreur:
                erreurs += 1
                log(f"ERREUR : suppression du patient {patient_id} impossible ({erreur})")

    log(f"{len(patients)} patient(s) dans l'API | QR créés : {crees} | orphelins supprimés : {supprimes} "
        f"| erreurs : {erreurs}" + (" (dry-run)" if args.dry_run else ""))
    return 1 if erreurs else 0


def lire_arguments() -> argparse.Namespace:
    env = os.environ.get
    parser = argparse.ArgumentParser(description="Rattrapage : génère les QR codes manquants, supprime les orphelins.")
    parser.add_argument("--api-url", default=env("QR_API_URL", API_URL_DEFAUT), help="endpoint getAll de l'application Java")
    parser.add_argument("--api-key", default=env("QR_API_KEY"), help="clé d'API (api.key de app.properties) ; ou QR_API_KEY")
    parser.add_argument("--force", action="store_true", help="régénère aussi les QR codes déjà présents")
    parser.add_argument("--dry-run", action="store_true", help="affiche ce qui serait fait, sans rien écrire ni supprimer")
    parser.add_argument("--autoriser-vide", action="store_true",
                        help="autorise la suppression de tous les QR codes quand l'API ne renvoie aucun patient")
    ajouter_options_qr(parser)
    args = parser.parse_args()
    if not args.api_key:
        parser.error("la clé d'API est obligatoire (--api-key ou variable QR_API_KEY)")
    if not args.api_url.startswith(("http://", "https://")):
        parser.error("--api-url doit être une URL HTTP ou HTTPS")
    verifier_options_qr(parser, args)
    return args


def main() -> int:
    args = lire_arguments()
    log(f"API : {args.api_url} | CDN : {args.output_dir}")
    try:
        return synchroniser(args)
    except urllib.error.HTTPError as erreur:
        log(f"Erreur HTTP {erreur.code} pendant l'appel API : {erreur.reason}")
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, ValueError, OSError) as erreur:
        log(f"Erreur : {erreur}")
    return 1


if __name__ == "__main__":
    sys.exit(main())