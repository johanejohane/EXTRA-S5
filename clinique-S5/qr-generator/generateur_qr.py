
#!/usr/bin/env python3
"""Génère automatiquement un QR code JPEG pour chaque patient."""

import argparse
import json
import os
import sys
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

import qrcode


@dataclass(frozen=True)
class Patient:
    id: int
    nom: str = ""


def log(message: str) -> None:
    print(f"[{datetime.now():%H:%M:%S}] {message}", flush=True)


def fetch_patients(
    api_url: str,
    api_key: str,
    timeout: int = 10
) -> list[Patient]:
    """Récupère et valide la liste JSON des patients."""

    request = urllib.request.Request(
        api_url,
        headers={
            "X-API-Key": api_key,
            "Accept": "application/json"
        },
        method="GET",
    )

    with urllib.request.urlopen(request, timeout=timeout) as response:
        donnees = json.loads(response.read().decode("utf-8"))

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

        patients.append(
            Patient(
                id=patient_id,
                nom=str(element.get("nom", ""))
            )
        )

    return patients


def chemin_qrcode(repertoire: Path, patient_id: int) -> Path:
    """Construit le chemin de sauvegarde du QR code."""

    return (
        repertoire
        / "patient"
        / str(patient_id)
        / "qrcode"
        / f"{patient_id}-qrcode.jpeg"
    )


def url_patient(php_url: str, patient_id: int) -> str:
    """Construit l'URL accessible depuis le téléphone."""

    return f"{php_url.rstrip('/')}/{patient_id}"


def generer_qrcode(contenu: str, destination: Path) -> None:
    """Génère une image JPEG et la sauvegarde."""

    destination.parent.mkdir(parents=True, exist_ok=True)

    qr = qrcode.QRCode(
        error_correction=qrcode.constants.ERROR_CORRECT_M,
        box_size=10,
        border=4,
    )

    qr.add_data(contenu)
    qr.make(fit=True)

    image = (
        qr.make_image(
            fill_color="black",
            back_color="white"
        )
        .get_image()
        .convert("RGB")
    )

    temporaire = destination.with_name(
        destination.stem + ".tmp.jpeg"
    )

    try:
        image.save(temporaire, format="JPEG", quality=95)
        os.replace(temporaire, destination)
    finally:
        if temporaire.exists():
            temporaire.unlink()


def cycle(args: argparse.Namespace) -> None:
    """Récupère les patients et génère leurs QR codes."""

    patients = fetch_patients(args.api_url, args.api_key)

    crees = 0
    ignores = 0

    for patient in patients:

        destination = chemin_qrcode(
            args.output_dir,
            patient.id
        )

        # Ignore les QR codes existants sauf si --force est utilisé.
        if destination.is_file() and not args.force:
            ignores += 1
            continue

        contenu = url_patient(args.php_url, patient.id)

        generer_qrcode(
            contenu,
            destination
        )

        crees += 1

        log(
            f"QR code créé pour le patient "
            f"{patient.id} : {destination}"
        )

    log(
        f"{len(patients)} patient(s) lus, "
        f"{crees} QR code(s) créé(s), "
        f"{ignores} QR code(s) ignoré(s)."
    )


def lire_arguments() -> argparse.Namespace:

    env = os.environ.get

    parser = argparse.ArgumentParser(
        description="Génère les QR codes des patients."
    )

    parser.add_argument(
        "--api-url",
        default=env(
            "QR_API_URL",
            "http://localhost:8080/clinique-s5/api/patients/getAll"
        ),
        help="URL de l'API getAll"
    )

    parser.add_argument(
        "--api-key",
        default=env("QR_API_KEY"),
        help="Clé api.key de app.properties"
    )

    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path(
            env("QR_OUTPUT_DIR", "/var/www/cdn")
        ),
        help="Dossier racine du CDN"
    )

    parser.add_argument(
        "--php-url",
        default=env(
            "QR_PHP_URL",
            "http://192.168.1.134:7777/patient"
        ),
        help="URL de base de la fiche PHP"
    )

    parser.add_argument(
        "--interval",
        type=int,
        default=int(env("QR_INTERVAL", "30")),
        help="Délai entre deux vérifications"
    )

    parser.add_argument(
        "--once",
        action="store_true",
        help="Effectue un seul passage"
    )

    parser.add_argument(
        "--force",
        action="store_true",
        help="Régénère les QR codes même s'ils existent déjà"
    )

    args = parser.parse_args()

    if args.interval < 1:
        parser.error("--interval doit être supérieur ou égal à 1")

    if not args.api_key:
        parser.error(
            "La clé API est obligatoire : "
            "--api-key ou QR_API_KEY"
        )

    if not args.api_url.startswith(("http://", "https://")):
        parser.error("--api-url doit être une URL HTTP ou HTTPS")

    if not args.php_url.startswith(("http://", "https://")):
        parser.error("--php-url doit être une URL HTTP ou HTTPS")

    return args


def main() -> int:

    args = lire_arguments()

    log(f"API : {args.api_url}")
    log(f"Répertoire : {args.output_dir}")
    log(
        f"URL dans les QR codes : "
        f"{args.php_url.rstrip('/')}/{{id}}"
    )

    while True:

        try:
            cycle(args)

        except urllib.error.HTTPError as erreur:
            log(
                f"Erreur HTTP {erreur.code} "
                f"pendant l'appel API : {erreur.reason}"
            )

            if args.once:
                return 1

        except (
            urllib.error.URLError,
            TimeoutError,
            json.JSONDecodeError,
            KeyError,
            ValueError,
            OSError
        ) as erreur:

            log(f"Erreur pendant la génération : {erreur}")

            if args.once:
                return 1

        if args.once:
            return 0

        try:
            time.sleep(args.interval)

        except KeyboardInterrupt:
            log("Arrêt demandé")
            return 0


if __name__ == "__main__":
    sys.exit(main())
