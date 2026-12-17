<?php

declare(strict_types=1);

/**
 * Configuration du site PHP Clinique S5.
 * La clé API doit être identique à api.key dans app.properties.
 */

// URL de base de l'API Java (sans slash final).
const JAVA_API_URL = 'http://localhost:8080/clinique-s5/api/patients';

// Clé d'authentification partagée avec l'API Java.
const API_KEY = '2855731db2f39de818140e5167ac71279f5662f6b327bda8a16f8d837e756bd9';

// URL de base du serveur Apache qui héberge les QR codes.
const CDN_BASE_URL = 'http://cdn.clinique.local';
