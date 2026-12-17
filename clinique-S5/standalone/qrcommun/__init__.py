"""Code commun à qrgen (consumer RabbitMQ) et synchro (rattrapage API -> CDN).

Un seul endroit pour : le chemin du fichier QR sur le CDN, l'URL encodée dans le QR code,
la génération de l'image JPEG, le journal et les options de ligne de commande partagées.
"""
import argparse
import os
from datetime import datetime
from pathlib import Path

import qrcode

PHP_URL_DEFAUT = "http://localhost:7777/patient"
CDN_DIR_DEFAUT = "/var/www/cdn"


def log(message: str) -> None:
    print(f"[{datetime.now():%H:%M:%S}] {message}", flush=True)


def chemin_qrcode(repertoire: Path, patient_id: int) -> Path:
    """{repertoire}/patient/{id}/qrcode/{id}-qrcode.jpeg"""
    return repertoire / "patient" / str(patient_id) / "qrcode" / f"{patient_id}-qrcode.jpeg"


def url_patient(php_url: str, patient_id: int) -> str:
    """Contenu du QR code : {url php}/{id}, ex. http://localhost:7777/patient/7"""
    return f"{php_url.rstrip('/')}/{patient_id}"


def generer_qrcode(contenu: str, destination: Path) -> None:
    """Crée le QR code en JPEG (fichier temporaire puis renommage : Apache ne sert jamais un fichier à moitié écrit)."""
    destination.parent.mkdir(parents=True, exist_ok=True)

    qr = qrcode.QRCode(error_correction=qrcode.constants.ERROR_CORRECT_M, box_size=10, border=4)
    qr.add_data(contenu)
    qr.make(fit=True)
    image = qr.make_image(fill_color="black", back_color="white").get_image().convert("RGB")

    temporaire = destination.with_name(destination.stem + ".tmp.jpeg")
    try:
        image.save(temporaire, format="JPEG", quality=95)
        os.replace(temporaire, destination)
    finally:
        if temporaire.exists():
            temporaire.unlink()


def generer_pour_patient(repertoire: Path, php_url: str, patient_id: int, force: bool = False) -> bool:
    """Génère le QR code du patient. Renvoie True s'il a été créé, False s'il existait déjà (et force est faux)."""
    destination = chemin_qrcode(repertoire, patient_id)
    if destination.is_file() and not force:
        return False
    generer_qrcode(url_patient(php_url, patient_id), destination)
    return True


def ajouter_options_qr(parser: argparse.ArgumentParser) -> None:
    """Options communes : où écrire les QR codes et quelle URL y encoder."""
    env = os.environ.get
    parser.add_argument("--output-dir", type=Path, default=Path(env("QR_OUTPUT_DIR", CDN_DIR_DEFAUT)),
                        help="répertoire racine du CDN (DocumentRoot du VirtualHost) ; défaut /var/www/cdn")
    parser.add_argument("--php-url", default=env("QR_PHP_URL", PHP_URL_DEFAUT),
                        help="url de la fiche PHP mise dans le QR code (l'id est ajouté à la fin)")


def verifier_options_qr(parser: argparse.ArgumentParser, args: argparse.Namespace) -> None:
    if not args.php_url.startswith(("http://", "https://")):
        parser.error("--php-url doit être une URL HTTP ou HTTPS")