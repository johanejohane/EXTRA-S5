#!/usr/bin/env python3
"""
qrgen : consumer RabbitMQ. Écoute la file « patients » et génère le QR code de chaque patient reçu.

Message attendu (JSON) : {"id": 7}

Acquittement manuel :
  - message valide, QR créé (ou déjà présent)  -> ack
  - message invalide (pas du JSON, pas d'id)   -> ack + ignoré (sinon il resterait bloqué dans la file)
  - erreur pendant la génération               -> erreur journalisée, nack SANS remise en file
                                                  (sinon boucle infinie) ; « synchro » rattrape les QR manquants

Lancer depuis le dossier standalone/ :  python3 -m qrgen
Arrêt propre : Ctrl+C ou SIGTERM.
"""
import argparse
import json
import os
import signal
import sys
import time
import warnings

import pika
from pika.exceptions import AMQPError

from qrcommun import ajouter_options_qr, generer_pour_patient, log, verifier_options_qr

warnings.filterwarnings("ignore", message="BlockingConnection is deprecated", category=DeprecationWarning)

AMQP_URL_DEFAUT = "amqp://guest:guest@localhost:5672/%2F"
FILE_DEFAUT = "patients"
DELAI_RECONNEXION = 5  # secondes

arret_demande = False


def demander_arret(signum, _frame) -> None:
    global arret_demande
    arret_demande = True
    log(f"Signal {signal.Signals(signum).name} reçu : arrêt après le message en cours...")


def lire_id(corps: bytes):
    """Renvoie l'id (entier > 0) contenu dans le message, ou None si le message est invalide."""
    try:
        donnees = json.loads(corps.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        return None
    if not isinstance(donnees, dict):
        return None
    valeur = donnees.get("id")
    if isinstance(valeur, bool):
        return None
    if isinstance(valeur, str) and valeur.isascii() and valeur.isdigit():
        valeur = int(valeur)
    if isinstance(valeur, int) and valeur > 0:
        return valeur
    return None


def traiter(channel, method, corps: bytes, args: argparse.Namespace) -> None:
    patient_id = lire_id(corps)
    if patient_id is None:
        log(f"Message invalide ignoré : {corps[:200]!r}")
        channel.basic_ack(method.delivery_tag)
        return

    try:
        cree = generer_pour_patient(args.output_dir, args.php_url, patient_id, force=args.force)
    except Exception as erreur:  # on journalise tout : un message en échec ne doit jamais arrêter le consumer
        log(f"ERREUR : QR code du patient {patient_id} non généré ({type(erreur).__name__}: {erreur})")
        channel.basic_nack(method.delivery_tag, requeue=False)
        return

    log(f"QR code {'créé' if cree else 'déjà présent'} pour le patient {patient_id}")
    channel.basic_ack(method.delivery_tag)


def consommer(args: argparse.Namespace) -> None:
    """Une session de consommation (se termine à l'arrêt demandé, ou lève une erreur si la connexion tombe)."""
    connexion = pika.BlockingConnection(pika.URLParameters(args.amqp_url))
    try:
        channel = connexion.channel()
        # mêmes paramètres que le producer Java (durable, sans autre argument), sinon RabbitMQ refuse
        channel.queue_declare(queue=args.queue, durable=True)
        channel.basic_qos(prefetch_count=1)  # un message à la fois
        log(f"Connecté. En attente de messages sur la file « {args.queue} »...")

        # inactivity_timeout : le générateur rend la main chaque seconde pour tester arret_demande
        for method, _props, corps in channel.consume(args.queue, inactivity_timeout=1):
            if method is not None:
                traiter(channel, method, corps, args)
            if arret_demande:
                break
        channel.cancel()  # les messages reçus mais non acquittés retournent dans la file
    finally:
        if connexion.is_open:
            connexion.close()


def lire_arguments() -> argparse.Namespace:
    env = os.environ.get
    parser = argparse.ArgumentParser(description="Consumer RabbitMQ : génère le QR code de chaque patient créé.")
    parser.add_argument("--amqp-url", default=env("QR_AMQP_URL", AMQP_URL_DEFAUT),
                        help="url RabbitMQ (défaut amqp://guest:guest@localhost:5672/%%2F)")
    parser.add_argument("--queue", default=env("QR_QUEUE", FILE_DEFAUT), help="nom de la file (défaut patients)")
    parser.add_argument("--force", action="store_true", help="régénère le QR code même s'il existe déjà")
    ajouter_options_qr(parser)
    args = parser.parse_args()
    if not args.amqp_url.startswith(("amqp://", "amqps://")):
        parser.error("--amqp-url doit commencer par amqp:// ou amqps://")
    verifier_options_qr(parser, args)
    return args


def attendre(secondes: int) -> None:
    for _ in range(secondes):
        if arret_demande:
            return
        time.sleep(1)


def main() -> int:
    args = lire_arguments()
    signal.signal(signal.SIGINT, demander_arret)
    signal.signal(signal.SIGTERM, demander_arret)

    log(f"File : {args.queue} | CDN : {args.output_dir} | URL dans le QR : {args.php_url.rstrip('/')}/{{id}}")
    while not arret_demande:
        try:
            consommer(args)
        except (AMQPError, OSError) as erreur:  # RabbitMQ arrêté, connexion perdue, file incompatible...
            if arret_demande:
                break
            log(f"RabbitMQ : {type(erreur).__name__} {erreur} — nouvelle tentative dans {DELAI_RECONNEXION}s")
            attendre(DELAI_RECONNEXION)
    log("Arrêt propre terminé.")
    return 0


if __name__ == "__main__":
    sys.exit(main())