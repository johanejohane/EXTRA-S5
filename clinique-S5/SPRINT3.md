# Sprint 3 — Middleware de messages (RabbitMQ)

Quand un médecin crée un patient, l'application Java **publie un message** dans RabbitMQ.
Un programme autonome (`qrgen`) **consomme** ce message et génère le QR code du patient sur le CDN.
Un second programme (`synchro`) rattrape ce que `qrgen` a pu manquer.

```
POST /patients/creer ─> PatientController ──send("patients", {"id":7})──> RabbitMQ (file durable « patients »)
                                                                              │
          standalone/qrgen (consumer, ack manuel) <───────────────────────────┘
                 └──> /var/www/cdn/patient/7/qrcode/7-qrcode.jpeg  ──> Apache (cdn.clinique.local) ──> page détail Java

          standalone/synchro   : API getAll ──> CDN   (crée les QR manquants, supprime les QR orphelins)
          standalone/qrcommun  : code partagé par qrgen et synchro (chemin, URL du QR, génération JPEG)
          standalone/consumer  : consumer de test (affiche les messages de la file)
```

## Fichiers du sprint

| Fichier | Rôle |
|---|---|
| `app-clinique/pom.xml` | dépendance `spring-rabbit 3.2.6` |
| `app-clinique/src/main/resources/app.properties` | propriétés `rabbitmq.*` |
| `app-clinique/src/main/java/com/app/config/AppConfig.java` | scan du package `com.app.messaging` |
| `app-clinique/src/main/java/com/app/messaging/MessageHandler.java` | **producer** : `send(queue, message)` |
| `app-clinique/src/main/java/com/app/controller/PatientController.java` | appelle `send()` après la création d'un patient |
| `standalone/qrcommun/__init__.py` | code commun (seul `__init__.py` non vide) |
| `standalone/qrgen/__main__.py` | consumer RabbitMQ → génère les QR |
| `standalone/synchro/__main__.py` | rattrapage API → CDN |
| `standalone/consumer/__main__.py` | consumer de test |
| `standalone/requirements.txt` | `qrcode[pil]`, `pika` |

`qrgen/__init__.py`, `synchro/__init__.py` et `consumer/__init__.py` sont des fichiers **vides**.
L'ancien dossier `qr-generator/` est supprimé (remplacé par `standalone/`).

## Réglages (`app.properties`)

```properties
rabbitmq.host=localhost
rabbitmq.port=5672
rabbitmq.username=guest
rabbitmq.password=guest
rabbitmq.queue=patients
```

## Installation (une seule fois)

```bash
sudo apt install rabbitmq-server
sudo systemctl enable --now rabbitmq-server
sudo rabbitmq-plugins enable rabbitmq_management       # interface web : http://localhost:15672 (guest / guest)

sudo mkdir -p /var/www/cdn && sudo chown -R $USER /var/www/cdn

cd standalone
touch qrgen/__init__.py synchro/__init__.py consumer/__init__.py
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
```

## Démarrage (dans cet ordre)

1. **MySQL** (XAMPP) : `sudo /opt/lampp/lampp startmysql`, puis `ss -ltn | grep 3306` doit afficher `LISTEN`.
2. **RabbitMQ** : démarre tout seul (`systemctl status rabbitmq-server`).
3. **Application** : `./deploy.sh`, puis `~/tomcat/bin/startup.sh`.
   Si MySQL a été démarré *après* Tomcat, relancer Tomcat (`shutdown.sh` puis `startup.sh`) : l'application ne retente pas la connexion toute seule.
4. **qrgen** (terminal à laisser ouvert) :
   ```bash
   cd standalone && source .venv/bin/activate
   python3 -m qrgen
   ```

## Tests

### A. Le message arrive dans RabbitMQ (producer Java)
`qrgen` arrêté. Dans le navigateur : `http://localhost:8080/clinique-s5/login`, connexion en médecin, **Patients → Nouveau**, créer un patient.
- `http://localhost:15672` → *Queues and Streams* : la file `patients` existe, **Ready = 1** (type Durable).
- *Get messages* : `{"id":N}`.
- Terminal : `sudo rabbitmqctl list_queues name messages_ready` puis `python3 -m consumer --peek`.

### B. Le consumer génère le QR (qrgen)
Lancer `python3 -m qrgen` : `QR code créé pour le patient N`, *Ready* retombe à 0.
- Fichier : `ls /var/www/cdn/patient/*/qrcode/`
- Navigateur : `http://localhost:8080/clinique-s5/patients/detail?id=N` (le QR s'affiche si le VirtualHost `cdn.clinique.local` d'Apache est en place, voir `SPRINT2.md`).
- Créer un autre patient pendant que `qrgen` tourne : son QR apparaît en quelques secondes.

### C. Le rattrapage (synchro)
```bash
export QR_API_KEY=<api.key de app.properties>
python3 -m synchro --dry-run        # affiche ce qui serait fait, sans rien modifier
python3 -m synchro                  # crée les QR manquants, supprime les orphelins
```
Pour tester : arrêter `qrgen`, créer 2 patients, en supprimer 1 qui avait un QR, lancer `synchro`.

### D. RabbitMQ arrêté
`sudo systemctl stop rabbitmq-server` → créer un patient : la création **réussit** (le log Tomcat contient `message non envoyé`).
`sudo systemctl start rabbitmq-server` puis `python3 -m synchro` : le QR manquant est rattrapé.

### Vérifier le contenu d'un QR
```bash
sudo apt install zbar-tools
zbarimg /var/www/cdn/patient/N/qrcode/N-qrcode.jpeg      # QR-Code:http://localhost:7777/patient/N
```

## Options des programmes (toujours depuis `standalone/`)

| Option | Variable | Défaut | Programmes |
|---|---|---|---|
| `--output-dir` | `QR_OUTPUT_DIR` | `/var/www/cdn` | qrgen, synchro |
| `--php-url` | `QR_PHP_URL` | `http://localhost:7777/patient` | qrgen, synchro |
| `--amqp-url` | `QR_AMQP_URL` | `amqp://guest:guest@localhost:5672/%2F` | qrgen, consumer |
| `--queue` | `QR_QUEUE` | `patients` | qrgen, consumer |
| `--api-url` | `QR_API_URL` | `http://localhost:8080/clinique-s5/api/patients/getAll` | synchro |
| `--api-key` | `QR_API_KEY` | (obligatoire) | synchro |
| `--force` | | régénère les QR existants | qrgen, synchro |
| `--dry-run` | | simule | synchro |
| `--autoriser-vide` | | autorise la suppression de tous les QR si l'API renvoie 0 patient | synchro |
| `--peek` | | lit 1 message sans le retirer de la file | consumer |

Pour scanner le QR avec un téléphone, remplacer `localhost` par l'IP du PC :
`--php-url http://<IP-du-PC>:7777/patient`, puis `python3 -m synchro --force` pour régénérer les QR existants.

## Choix de conception

- **Message** : JSON `{"id": 7}` (lisible par Java et Python).
- **File durable** : déclarée par le producer *et* par les consumers avec les mêmes paramètres (sinon RabbitMQ refuse).
- **Producer tolérant** : un RabbitMQ arrêté ne bloque jamais la création d'un patient (délai de connexion 3 s, erreur journalisée). `synchro` rattrape.
- **qrgen** : acquittement manuel, `prefetch=1` ; message invalide → ack et ignoré (il ne reste pas bloqué) ; erreur de génération → journalisée, `nack` sans remise en file (pas de boucle infinie) ; reconnexion automatique ; arrêt propre sur Ctrl+C / SIGTERM.
- **synchro** : un seul passage (utilisable avec `cron`). Refuse de supprimer des QR si l'API renvoie une liste vide, sauf `--autoriser-vide`. Ne supprime que le fichier QR du patient, jamais le reste de son dossier.

## Dépannage

| Symptôme | Cause / solution |
|---|---|
| `404` sur `/clinique-s5/login` | l'application n'a pas démarré : voir `~/tomcat/logs/localhost.<date>.log` (`grep "Caused by"`). Souvent MySQL arrêté au démarrage de Tomcat → démarrer MySQL puis relancer Tomcat |
| `Communications link failure` dans les logs | MySQL n'est pas joignable sur 3306 |
| `BindException: Adresse déjà utilisée` | deux Tomcat lancés : `shutdown.sh`, `ps aux \| grep [c]atalina`, `kill`, puis `startup.sh` |
| La file `patients` n'apparaît pas après la création | chercher `message non envoyé` dans `catalina.out` (identifiants / port RabbitMQ) |
| `qrgen` : `PRECONDITION_FAILED` | la file existe avec d'autres paramètres : la supprimer (interface web ou `sudo rabbitmqctl delete_queue patients`) |
| Page détail : « QR code pas encore généré » | le fichier n'existe pas (`qrgen` arrêté → lancer `synchro`) ou le VirtualHost `cdn.clinique.local` / `/etc/hosts` manque |
| `lampp status` demande de supprimer un `.pid` | répondre `n` ; utiliser `sudo /opt/lampp/lampp status` |