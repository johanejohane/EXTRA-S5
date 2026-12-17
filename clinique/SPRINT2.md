# Sprint 2 — QR codes des patients

```
Tomcat (clinique-s5)  --getAll-->  qr-generator (Python)  --écrit-->  /var/www/cdn/patient/{id}/qrcode/{id}-qrcode.jpeg
        ^                                                                    |
        |                                                          Apache VirtualHost « cdn »
   findById                                                                  |
        |                                              fiche patient Java  <--+  (balise <img>)
   php-site (Apache :7777)  <--  scan du QR code : http://localhost:7777/patient/{id}
```

## 1. Application Java

`./deploy.sh` (comme avant). Réglages dans `app-clinique/src/main/resources/app.properties` :
`cdn.base-url=http://cdn.clinique.local` et `api.key=...` (change la clé).

## 2. Apache : CDN et site PHP

```bash
sudo apt install apache2 libapache2-mod-php
sudo mkdir -p /var/www/cdn /var/www/clinique-php
sudo chown -R $USER /var/www/cdn                 # le programme autonome y écrit
sudo cp php-site/*.php /var/www/clinique-php/
sudo cp apache/clinique.conf /etc/apache2/sites-available/clinique.conf
sudo a2enmod rewrite && sudo a2ensite clinique
echo "127.0.0.1 cdn.clinique.local" | sudo tee -a /etc/hosts
sudo systemctl reload apache2
```

- `ServerName` / `DocumentRoot` du CDN : dans `apache/clinique.conf` (premier VirtualHost).
- `php-site/config.php` : même `api.key` que `app.properties`, et l'adresse de l'API Java.
- Avec XAMPP : mets les deux VirtualHost dans `/opt/lampp/etc/extra/httpd-vhosts.conf` (adapte les chemins, par ex. `/opt/lampp/htdocs/...`).

## 3. Programme autonome

```bash
cd qr-generator
pip install -r requirements.txt
python3 generateur_qr.py --api-key MA_CLE --output-dir /var/www/cdn
```

Options : `--api-url`, `--php-url` (contenu du QR, défaut `http://localhost:7777/patient`), `--interval` (secondes, défaut 30), `--once` (un seul passage). Chaque option existe aussi en variable d'environnement (`QR_API_KEY`, `QR_OUTPUT_DIR`, `QR_PHP_URL`, `QR_API_URL`, `QR_INTERVAL`).
Il saute les patients qui ont déjà leur QR code ; laisse-le tourner pour que les nouveaux patients en reçoivent un.
