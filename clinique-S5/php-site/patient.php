
<?php
// Page ouverte après le scan : /patient/{id}
// Apache réécrit cette URL vers patient.php?id={id}.

require __DIR__ . '/config.php';


function h(string $texte): string
{
    return htmlspecialchars(
        $texte,
        ENT_QUOTES | ENT_SUBSTITUTE,
        'UTF-8'
    );
}


function page(int $statut, string $titre, string $contenu): void
{
    http_response_code($statut);

    echo '<!DOCTYPE html><html lang="fr"><head><meta charset="UTF-8">'
        . '<meta name="viewport" content="width=device-width, initial-scale=1">'
        . '<title>' . h($titre) . ' · Clinique</title><style>'
        . 'body{font-family:system-ui,sans-serif;background:#f3f6f5;color:#1d2b29;margin:0;padding:16px}'
        . 'main{max-width:520px;margin:40px auto;background:#fff;border:1px solid #d9e2e0;border-radius:10px;padding:24px}'
        . 'h1{margin:0 0 16px;font-size:1.4rem}'
        . 'dt{color:#5f716e;font-size:.9rem}'
        . 'dd{margin:0 0 14px;font-weight:500;overflow-wrap:anywhere}'
        . 'img{display:block;margin:20px auto 0;width:160px;height:160px;object-fit:contain}'
        . '</style></head><body><main>'
        . $contenu
        . '</main></body></html>';
}


// Vérification de l'identifiant patient.
$id = filter_input(
    INPUT_GET,
    'id',
    FILTER_VALIDATE_INT,
    ['options' => ['min_range' => 1]]
);

if ($id === false || $id === null) {

    page(
        400,
        'Requête invalide',
        '<h1>Requête invalide</h1>
         <p>Identifiant de patient manquant ou incorrect.</p>'
    );

    exit;
}


// Appel de l'API Java avec la clé API.
$url = JAVA_API_URL . '/findById?id=' . rawurlencode((string) $id);

$contexte = stream_context_create([
    'http' => [
        'method' => 'GET',

        'header' =>
            "X-API-Key: " . API_KEY . "\r\n"
            . "Accept: application/json\r\n",

        'timeout' => 8,
        'ignore_errors' => true,
    ],
]);


$reponse = @file_get_contents(
    $url,
    false,
    $contexte
);


$statut = 0;

if (
    isset($http_response_header[0])
    && preg_match(
        '/\s(\d{3})(?:\s|$)/',
        $http_response_header[0],
        $match
    )
) {
    $statut = (int) $match[1];
}


// Vérification de la connexion Java.
if ($reponse === false || $statut === 0) {

    page(
        502,
        'Service indisponible',
        '<h1>Service indisponible</h1>
         <p>Le serveur de la clinique ne répond pas.</p>'
    );

    exit;
}


// Vérification de la clé API.
if ($statut === 401 || $statut === 403) {

    page(
        502,
        'Erreur API',
        '<h1>Erreur API</h1>
         <p>La clé API est invalide ou non autorisée.</p>'
    );

    exit;
}


// Patient inexistant.
if ($statut === 404) {

    page(
        404,
        'Patient introuvable',
        '<h1>Patient introuvable</h1>
         <p>Aucun patient ne correspond à cet identifiant.</p>'
    );

    exit;
}


// Vérification du statut HTTP.
if ($statut !== 200) {

    page(
        502,
        'Erreur serveur',
        '<h1>Erreur serveur</h1>
         <p>Le serveur de la clinique a retourné une erreur.</p>'
    );

    exit;
}


// Conversion de la réponse JSON.
$patient = json_decode($reponse, true);


// Vérification des données reçues.
if (
    !is_array($patient)
    || !isset(
        $patient['id'],
        $patient['nom'],
        $patient['email'],
        $patient['dateCreation']
    )
) {

    page(
        502,
        'Réponse invalide',
        '<h1>Réponse invalide</h1>
         <p>Les informations reçues du serveur sont incomplètes.</p>'
    );

    exit;
}


// Construction de l'adresse du QR code.
$qr = rtrim(CDN_BASE_URL, '/')
    . '/patient/' . (int) $id
    . '/qrcode/' . (int) $id . '-qrcode.jpeg';


// Affichage de la fiche patient.
$contenu = '<h1>Fiche patient : '
    . h((string) $patient['nom'])
    . '</h1>'

    . '<dl>'

    . '<dt>Identifiant</dt>'
    . '<dd>' . h((string) $patient['id']) . '</dd>'

    . '<dt>Email</dt>'
    . '<dd>' . h((string) $patient['email']) . '</dd>'

    . '<dt>Inscrit le</dt>'
    . '<dd>' . h((string) $patient['dateCreation']) . '</dd>'

    . '</dl>'

    . '<img src="' . h($qr) . '" alt="QR code du patient">';


page(
    200,
    'Fiche patient',
    $contenu
);
