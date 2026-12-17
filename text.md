
# Sprint 3
Ajout de middleware message broker (RabbitMQ?).
le consumer est un programme standalone et le producer sera dans le controller? java de l'ajout de patient.

- [x] setup
  - [x] installation de RabbitMQ
  - [x] configuration
  - [x] dependance spring-rabbit (3.2.6) dans le pom
  - [x] proprietes rabbitmq.\* dans application.properties
- [x] the producer
  - [x] creer une classe utilitaire (MessageHandler, @Component)
    - [x] creer le CachingConnectionFactory (host, port, user, password)
    - [x] creer le RabbitTemplate et le RabbitAdmin
    - [x] fermer la connexion a l'arret (DisposableBean)
    - [x] fonction send(String queue, Object message)
      - [x] declarer la file (durable, creee si absente)
      - [x] add the message to the queue (convertAndSend)
  - [x] appeler send() dans le controller de l'ajout de patient
  - [x] tester l'envoi avec un vrai serveur RabbitMQ (interface web :15672)
- [x] standalone program (the consumer)
  - [x] set le nom de la file
  - [x] set le nom de l'url
  - [x] se connecter avec l'url
  - [x] ouvrir un chanel avec le queue-name depuis la connexion
  - [x] recuperer le message
  - [x] print it
- [x] qrgen devient un consumer
  - [x] ecouter la file "patients" (ack manuel)
  - [x] lire l'id du patient dans le message
    - [x] message invalide : ack et ignorer (sinon il reste bloque dans la file)
  - [x] generer et sauvegarder le qrcode du patient recu
  - [x] arret propre (Ctrl+C / SIGTERM)
  - [x] logger l'erreur si la generation du qrcode echoue
- [x] programme de rattrapage (standalone/synchro)
  - [x] deplacer la synchronisation API -> CDN hors de qrgen
  - [x] generer les qrcodes manquants
  - [x] supprimer les qrcodes orphelins
  - [x] mettre en commun le code QR avec qrgen (module standalone/qrcommun)

# Sprint 4

A propos de :
Parametre et ordonnance
Etablissement medical

Parametre
pulse
temperature
tension
poids

on fait une consultation et on doit savoir qui et ou on l'a fait

Consultation
Qui patient
Qui docteur
Ou etablissement
Date heure

Entite Medicament aussi
libelle

Une consultation donne un parametre et un ordonnance

Ordonnance:
posologie
medicament
nbr jours de consommation

Workflow : en tant que medecin
page consultation -> choisit le patient, l'etablissement -> saisie les parametres -> saisie lignes d'ordonnances.

Livraison : page pour faire une consultation et une fiche patient (qui get l'api de findById (n'importe quel techno)) avec la liste de consultation.

- [x] etablir les tables a utiliser
  - [x] parametre
  - [x] medicament
  - [x] etablissement
  - [x] consultationMere
  - [x] consultationFille
  - [x] ordonnanceMere
  - [x] ordonnanceFille
- [x] Creation table medecin pour les informations du medecin
- [x] changement de logique pour la recuperation d'information du patient 
- [x] creation des entities et repositories
  - [x] parametre
  - [x] medicament
  - [x] etablissement
  - [x] consultationMere
  - [x] consultationFille
  - [x] ordonnanceMere
  - [x] ordonnanceFille
- [ ] Consultation
  - [ ] backend
    - [x] showConsultationForm
      - [x] ListParametre
      - [x] ListPatient
      - [x] ListEtablissement
      - [x] ListMedicament
    - [x] creation de ConsultationFormDto
    - [x] lier les donnees de chaque variable dans le formulaire
      - [x] fonction de validation de donnees
      - [x] validate consultationFille et consultationMere
    - [x] fonction d'insertion
      - [x] valider donneer avant d'inserer
    - [ ] fonction d'update
    - [ ] fonction delete
    - [ ] fonction pour lister les consultations du patient
    - [ ] getConsultationDetails pour une certaine consultation (new endpoint)
    - [ ] modifier le findById pour envoyer la liste de consultation
  - [ ] frontend
    - [ ] creation le formulaire pour la consultation
    - [ ] creation page vue pour la fiche du patient
	    - [ ] fetch depuis l'endpoint de findById de java
    - [ ] creation component pour lister les consultations
- [x] CRUD pour les medicaments
  - [x] faire les pages
    - [x] liste
      - [x] detail
    - [x] form (avec dto)