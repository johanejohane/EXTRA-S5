
#!/usr/bin/env bash

# ============================================================
# Déploiement Clinique S5 sur Tomcat 10.1
# Base MySQL : clinique
#
# Usage :
# ./deploy.sh
# ./deploy.sh --init-db
#
# Variables :
# TOMCAT_HOME
# DB_USER
# DB_PASS
# ============================================================

set -Eeuo pipefail


SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"

APP_NAME="clinique-s5"
WAR_NAME="${APP_NAME}.war"

TOMCAT_HOME="${TOMCAT_HOME:-/home/johane/tomcat}"
TOMCAT_WEBAPPS="$TOMCAT_HOME/webapps"

PROJECT_DIR="$SCRIPT_DIR/app-clinique"
FRAMEWORK_DIR="$SCRIPT_DIR/mini-framework-johane"

INIT_DB=false


# Lecture des options.
for arg in "$@"; do

    case "$arg" in

        --init-db)
            INIT_DB=true
            ;;

        -h|--help)
            echo "Usage : $0 [--init-db]"
            exit 0
            ;;

        *)
            echo "Option inconnue : $arg" >&2
            exit 1
            ;;

    esac

done


# Couleurs.
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
NC='\033[0m'


ok() {
    echo -e "${GREEN}✔ $*${NC}"
}

warn() {
    echo -e "${YELLOW}⚠ $*${NC}"
}

fail() {
    echo -e "${RED}✘ $*${NC}" >&2
    exit 1
}


WAR_FILE="$PROJECT_DIR/target/$WAR_NAME"
DEST_WAR="$TOMCAT_WEBAPPS/$WAR_NAME"

EXPLODED_APP="$TOMCAT_WEBAPPS/$APP_NAME"

WORK_CACHE="$TOMCAT_HOME/work/Catalina/localhost/$APP_NAME"


# ============================================================
# 1. Vérification des prérequis
# ============================================================

[[ -f "$PROJECT_DIR/pom.xml" ]] \
    || fail "pom.xml introuvable : $PROJECT_DIR"

[[ -f "$FRAMEWORK_DIR/pom.xml" ]] \
    || fail "pom.xml du framework introuvable"

[[ -d "$TOMCAT_WEBAPPS" ]] \
    || fail "Dossier webapps introuvable : $TOMCAT_WEBAPPS"

command -v mvn >/dev/null 2>&1 \
    || fail "Maven introuvable. Installe-le avec sudo apt install maven"

command -v java >/dev/null 2>&1 \
    || fail "Java introuvable. Installe Java 17."


JAVA_VERSION="$(java -version 2>&1 | head -n 1)"


echo
echo "Application : $APP_NAME"
echo "Java        : $JAVA_VERSION"
echo "Tomcat      : $TOMCAT_HOME"
echo "Base        : clinique"
echo


# ============================================================
# 2. Compilation du mini-framework
# ============================================================

echo "[1/3] Compilation du mini-framework..."

mvn \
    -f "$FRAMEWORK_DIR/pom.xml" \
    clean install \
    -DskipTests

ok "Mini-framework installé dans Maven"


# ============================================================
# 3. Compilation de l'application
# ============================================================

echo "[2/3] Compilation de l'application..."

mvn \
    -f "$PROJECT_DIR/pom.xml" \
    clean package \
    -DskipTests


[[ -s "$WAR_FILE" ]] \
    || fail "WAR non généré ou vide : $WAR_FILE"

ok "WAR généré : $WAR_FILE"


# ============================================================
# 4. Initialisation facultative de MySQL
# ============================================================

if [[ "$INIT_DB" == true ]]; then

    SCHEMA="$PROJECT_DIR/sql/schema.sql"

    [[ -f "$SCHEMA" ]] \
        || fail "Fichier SQL introuvable"

    if [[ -x /opt/lampp/bin/mysql ]]; then

        MYSQL_BIN="/opt/lampp/bin/mysql"

    elif command -v mysql >/dev/null 2>&1; then

        MYSQL_BIN="$(command -v mysql)"

    else

        fail "Client MySQL introuvable"

    fi


    DB_USER="${DB_USER:-root}"


    if [[ -n "${DB_PASS+x}" ]]; then

        "$MYSQL_BIN" \
            -u "$DB_USER" \
            --password="$DB_PASS" \
            < "$SCHEMA"

    elif [[ "$MYSQL_BIN" == "/opt/lampp/bin/mysql" ]]; then

        "$MYSQL_BIN" \
            -u "$DB_USER" \
            --password= \
            < "$SCHEMA"

    else

        "$MYSQL_BIN" \
            -u "$DB_USER" \
            -p \
            < "$SCHEMA"

    fi

    ok "Script SQL exécuté"

fi


# ============================================================
# 5. Déploiement dans Tomcat
# ============================================================

echo "[3/3] Déploiement dans Tomcat..."


# Supprimer uniquement l'ancienne application clinique-s5.
rm -f -- "$DEST_WAR"


if [[ -d "$EXPLODED_APP" ]]; then

    rm -rf -- "$EXPLODED_APP"

fi


if [[ -d "$WORK_CACHE" ]]; then

    rm -rf -- "$WORK_CACHE"

fi


# Copier le nouveau WAR.
install -m 0644 "$WAR_FILE" "$DEST_WAR"

ok "WAR copié : $DEST_WAR"


# ============================================================
# 6. Informations finales
# ============================================================

cat <<INFO

Déploiement préparé.

Si Tomcat est arrêté, démarre-le avec :

$TOMCAT_HOME/bin/startup.sh

URLs :

Accueil :
http://localhost:8080/$APP_NAME/

Connexion :
http://localhost:8080/$APP_NAME/login

Patients :
http://localhost:8080/$APP_NAME/patients

API liste :
http://localhost:8080/$APP_NAME/api/patients/getAll

API patient :
http://localhost:8080/$APP_NAME/api/patients/findById?id=1

Les API nécessitent l'en-tête X-API-Key.

Base utilisée : clinique.

Seule l'application $APP_NAME a été remplacée.

INFO
