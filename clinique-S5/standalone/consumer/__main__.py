#!/usr/bin/env python3
"""
Consumer de test : se connecte à RabbitMQ avec une URL, ouvre un channel sur la file et affiche les messages.

Lancer depuis le dossier standalone/ :
  python3 -m consumer          affiche chaque message reçu en continu (Ctrl+C pour quitter)
  python3 -m consumer --peek   affiche UN message sans le retirer de la file, puis quitte

Attention : sans --peek, ce programme CONSOMME les messages (qrgen ne les recevra pas) : arrêtez qrgen avant.
"""
import argparse
import os
import warnings

import pika

warnings.filterwarnings("ignore", message="BlockingConnection is deprecated", category=DeprecationWarning)

QUEUE_NAME = os.environ.get("QR_QUEUE", "patients")                           # nom de la file
URL = os.environ.get("QR_AMQP_URL", "amqp://guest:guest@localhost:5672/%2F")  # nom de l'url


def main() -> None:
    parser = argparse.ArgumentParser(description="Affiche les messages de la file.")
    parser.add_argument("--url", default=URL)
    parser.add_argument("--queue", default=QUEUE_NAME)
    parser.add_argument("--peek", action="store_true", help="lit un message sans le retirer de la file, puis quitte")
    args = parser.parse_args()

    connexion = pika.BlockingConnection(pika.URLParameters(args.url))   # se connecter avec l'url
    channel = connexion.channel()                                       # ouvrir un channel
    channel.queue_declare(queue=args.queue, durable=True)               # la file du producer Java est durable

    try:
        if args.peek:
            method, _props, corps = channel.basic_get(args.queue, auto_ack=False)   # récupérer le message
            if method is None:
                print("File vide.")
            else:
                print(f"Message : {corps.decode('utf-8', errors='replace')}")      # l'afficher
                channel.basic_nack(method.delivery_tag, requeue=True)               # il reste dans la file
            return

        print(f"En attente sur « {args.queue} » (Ctrl+C pour quitter)...", flush=True)

        def afficher(ch, method, _props, corps):
            print(f"Message reçu : {corps.decode('utf-8', errors='replace')}", flush=True)
            ch.basic_ack(method.delivery_tag)

        channel.basic_qos(prefetch_count=1)
        channel.basic_consume(queue=args.queue, on_message_callback=afficher)
        channel.start_consuming()
    except KeyboardInterrupt:
        pass
    finally:
        if connexion.is_open:
            connexion.close()


if __name__ == "__main__":
    main()