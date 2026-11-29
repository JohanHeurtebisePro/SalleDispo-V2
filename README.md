# SalleDispo — Gestionnaire de salles en temps réel

[![Architecture diagram](https://gitdiagram.com/diagram-badge.svg)](https://gitdiagram.com/johanheurtebisepro/salledispo-v2?utm_source=readme&utm_medium=badge)

> **V2** — Réécriture complète du projet initial : passage d'un prototype fichier (JSON + ICS locaux) à une application multi-sites avec base de données relationnelle, comptes utilisateurs, réservation réelle et administration complète.

## Sommaire

- [Description](#description)
- [Contexte et besoin](#contexte-et-besoin)
- [Fonctionnalités](#fonctionnalités)
- [Ce qui a changé depuis la V1](#ce-qui-a-changé-depuis-la-v1)
- [Stack technique](#stack-technique)
- [Architecture & fonctionnement interne](#architecture--fonctionnement-interne)
- [Structure du projet](#structure-du-projet)
- [Modèle de données](#modèle-de-données)
- [Installation sous Windows 11](#installation-sous-windows-11)
- [Accès par Tailscale](#accès-par-tailscale)
- [Sauvegarde et restauration](#sauvegarde-et-restauration)
- [Développement et tests](#développement-et-tests)
- [Sécurité](#sécurité)
- [Statut & licence](#statut--licence)

---

## Description

**SalleDispo** est une application web destinée aux IUT et universités, qui permet aux étudiants et au personnel de trouver instantanément une salle libre pour travailler, en agrégeant en temps réel les emplois du temps (calendriers ICS) de l'établissement.

Contrairement à un simple visualiseur d'emploi du temps, SalleDispo va plus loin : elle **croise** les cours planifiés (via ICS) avec les **réservations réelles** faites par les utilisateurs sur l'application, pour donner à tout moment une vision fiable et unique de la disponibilité de chaque salle — combien de places restent libres, jusqu'à quelle heure, et pour combien de personnes on peut encore réserver.

## Contexte et besoin

**Le problème.** Les emplois du temps changent constamment, l'information sur l'ENT n'est pas toujours consultable rapidement, et trouver une salle libre implique souvent de vérifier physiquement chaque salle dans les couloirs — ou de se fier à un planning qui ne dit rien des réservations informelles déjà prises par d'autres groupes.

**La solution apportée par SalleDispo :**
- lecture automatique des calendriers ICS des salles (compatibles exports ADE/ENT), en fichier local ou en **URL distante**, avec rafraîchissement à la demande ;
- calcul en temps réel de l'occupation (Libre / Occupé / Bientôt libre), avec le **nombre de places encore disponibles** quand la salle n'est occupée qu'en partie ;
- réservation directe d'un créneau, avec vérification automatique qu'il n'entre pas en conflit avec un cours ou une réservation existante ;
- système de signalement d'incidents matériels, avec suivi de statut et échanges entre utilisateurs et administration ;
- gestion multi-sites, pour un établissement réparti sur plusieurs campus ou bâtiments.

## Fonctionnalités

### Recherche et disponibilité
- **Disponibilité en temps réel**, calculée à partir des cours (ICS) et des réservations, avec gestion précise du fuseau horaire (`Europe/Paris`).
- **Places restantes** : une salle "occupée" par un petit groupe reste réservable pour la capacité restante, calculée à partir du nombre réel de participants inscrits sur chaque réservation.
- **Barre de progression** du cours ou de la réservation en cours, pour savoir en un coup d'œil si la salle se libère bientôt.
- **Filtres multi-critères** : équipements (PC, vidéoprojecteur, tableau), étage, aile du bâtiment, capacité minimale.
- **Heatmap horaire** : vue d'ensemble de l'occupation par jour de la semaine et tranche horaire, pour repérer les créneaux les plus demandés.
- **Choix du site/campus** en session, pour filtrer automatiquement les salles pertinentes.

### Réservation
- Réservation d'un créneau libre, avec sélection du nombre de participants et ajout de participants nommés.
- Confidentialité : organisateur, motif et participants ne sont visibles que par les personnes concernées et les admins de la salle. Les autres voient « Réservé » et le nombre de places.
- Vérification automatique des conflits (cours planifié, blocage administratif, autre réservation, capacité dépassée).
- Vue "Mes réservations" : à venir (avec possibilité d'annulation) et passées.
- Blocages ponctuels d'une salle par l'administration (maintenance, événement), invisibles aux utilisateurs comme des créneaux libres.

### Mode Kiosque (écran TV)
- Interface dédiée `/tv` (et `/tv/<site>` pour un affichage filtré par campus), pensée pour les écrans dans les halls ou salles de projet.
- Tri automatique : salles libres mises en avant.
- Actualisation automatique ; aucun nom ni motif de réservation n'est affiché.

### Signalement et suivi d'incidents
- Formulaire de signalement (panne, ménage, matériel manquant) associé à une salle.
- Historique complet par signalement : changements de statut horodatés et fil de commentaires entre l'utilisateur et l'administration.
- Alerte visible sur le tableau de bord pour prévenir les autres usagers d'un problème en cours.

### Compte utilisateur
- Connexion, consultation du profil (les comptes sont créés par le super-admin, sans inscription libre).
- Changement de mot de passe depuis le profil (avec jauge de robustesse en direct).
- Mot de passe oublié : lien par e-mail si l'envoi est activé, sinon demande transmise au super-admin.
- Notifications et annonces envoyées par l'établissement.

### Administration
- Gestion des salles : création, modification, photos, équipements, statut actif/inactif, association à une URL ICS (avec bouton de rafraîchissement manuel) ou à un fichier local.
- Gestion des utilisateurs et des administrateurs, réinitialisation de mot de passe (**super-admin uniquement**).
- Deux niveaux d'administration : **super-admin** (vue et gestion sur tous les sites) et **admin de site** (limité aux salles, réservations, blocages et signalements de son campus).
- Gestion des sites/campus (horaires d'ouverture, jours d'ouverture, couleur, logo) et des promotions d'étudiants.
- Traitement des signalements : changement de statut, priorité, réponse aux utilisateurs.
- Annonces (super-admin), export et purge des réservations, création manuelle de créneaux.
- Paramétrage général de l'établissement (nom, logo).

## Ce qui a changé depuis la V1

Le projet est parti d'un prototype simple (lecture de fichiers ICS statiques + stockage JSON) pour devenir une application multi-utilisateurs avec base de données. Principaux changements :

| Aspect | V1 (prototype) | V2 (actuelle) |
|---|---|---|
| **Stockage** | Fichiers JSON (`config.json`, `reports.json`) | Base de données relationnelle **SQLite**, 16 tables |
| **Comptes utilisateurs** | Aucun compte, accès libre | Comptes utilisateurs complets (Flask-Login), rôles **étudiant / admin de site / super-admin** |
| **Sites/campus** | Un seul établissement | Support **multi-sites**, sélection de campus, admin scindé par site |
| **Réservation** | Consultation seule (libre/occupé) | **Réservation réelle** de créneaux, gestion des participants, détection des conflits, capacité restante calculée précisément |
| **Signalements** | Écriture directe dans `reports.json`, sans historique | Table `reports` + `report_events` (historique horodaté) + `report_comments` (échanges) |
| **Sources ICS** | Fichiers `.ics` déposés manuellement dans `salleICS/` | Fichier local **ou** URL distante (ADE/ENT), **chiffrée en base** (Fernet), rafraîchissable depuis l'admin |
| **Mode TV** | Accessible sans authentification | Protégé par connexion (`@login_required`), avec variante par site (`/tv/<site_id>`) |
| **Mot de passe oublié** | Non géré | Lien à usage unique par e-mail, ou demande au super-admin |
| **Notifications** | Aucune | Notifications utilisateur + annonces diffusées par l'établissement |
| **Sécurité** | Aucune protection spécifique | CSRF (Flask-WTF), limitation des connexions (`limiteur.py`), en-têtes de sécurité (Flask-Talisman), mots de passe hachés (`scrypt`) |
| **Administration** | Aucune interface dédiée | Back-office complet (salles, utilisateurs, sites, promotions, signalements, annonces) |

Le cœur du calcul de disponibilité (lecture ICS, calcul libre/occupé, fuseau horaire) reste dans la même logique que la V1, mais a été étendu pour tenir compte des réservations et des capacités restantes, et non plus seulement des cours.

## Stack technique

| Élément | Choix | Rôle |
|---|---|---|
| Backend | Flask 3 | Routing, logique métier |
| Authentification | Flask-Login | Sessions utilisateurs |
| Formulaires | Flask-WTF | Protection CSRF |
| Anti-abus | `limiteur.py` | Limitation des tentatives de connexion |
| Serveur | waitress | Serveur WSGI, compatible Windows |
| En-têtes HTTP | Flask-Talisman | Sécurisation des réponses HTTP |
| Base de données | SQLite (`sqlite3`) | Persistance de toutes les données métier |
| Calendrier | `icalendar` | Lecture des flux/fichiers `.ics` |
| Fuseaux horaires | `pytz` / `zoneinfo` | Calculs fiables en `Europe/Paris` |
| Chiffrement | `cryptography` (Fernet) | Chiffrement des URL ICS sensibles en base |
| E-mails | `smtplib` | Envoi (confirmation, reset mot de passe, annonces) |
| Frontend | HTML5, Bootstrap 5.3 | Interface responsive, style "glassmorphism" |

## Architecture & fonctionnement interne

1. **Récupération des données ICS.** Pour chaque salle, l'application lit un flux ICS — soit un fichier local, soit une URL distante déchiffrée à la volée (`ics_crypto.py`) — et en extrait les événements du jour.
2. **Calcul de disponibilité.** Ces événements sont croisés avec les réservations enregistrées en base et les blocages administratifs, pour déterminer l'état de la salle (`LIBRE` / `OCCUPÉ` / bientôt libre), le nombre de places encore disponibles et la progression du créneau en cours.
3. **Réservation.** Lorsqu'un utilisateur réserve un créneau, l'application revérifie l'absence de conflit (cours, blocage, autre réservation, capacité) avant d'enregistrer la réservation et ses participants.
4. **Rôles et périmètre.** Chaque compte a un rôle (`etudiant`, ou `admin` : rattaché à un site, il est admin de site ; sans site, il est super-admin) qui détermine les salles, utilisateurs et signalements visibles et modifiables.
5. **Notifications.** Les actions clés (réservation, changement de statut d'un signalement, annonce) génèrent des notifications visibles par les utilisateurs concernés, et certains événements déclenchent un e-mail.

## Structure du projet

```
SalleDispo-V2/
├── app.py                # Application Flask : routes et logique métier
├── config.py             # Lecture de mail.env / secrets.env, clé secrète, chemins
├── database.py           # Accès SQLite : schéma, migrations, requêtes
├── email_service.py      # Envoi des e-mails
├── ics_crypto.py         # Chiffrement des URL ICS (Fernet)
├── limiteur.py           # Limitation des tentatives de connexion
├── serveur.py            # Lancement par waitress + journaux
├── scripts/
│   ├── installer.ps1     # Installation Windows
│   ├── lancer.ps1        # Lancement Windows
│   ├── sauvegarder.ps1   # Sauvegarde Windows (appelle sauvegarder.py)
│   ├── sauvegarder.py    # Sauvegarde cohérente de la base
│   └── creer_admin.py    # Création d'un super-admin, mot de passe masqué
├── templates/
│   ├── base.html, erreur.html, 404.html
│   ├── auth.html, _champs_mdp.html             # Gabarit des pages de mot de passe
│   ├── login.html, forgot_password.html, reset_password.html, force_change_password.html
│   ├── index.html, detail.html, reserver.html, affichage_resa.html
│   ├── choisir_site.html, profil.html, tv.html
│   ├── admin.html, admin_salle_edit.html
│   └── detail_refresh.htm                      # Ancien fragment, plus utilisé
├── tests/                # Tests pytest (base temporaire)
├── requirements.txt, requirements-dev.txt
├── mail.example.env      # Modèle de mail.env
└── secrets.example.env   # Modèle de secrets.env
```

> `salledispo.db`, `mail.env`, `secrets.env`, `logs/`, `sauvegardes/` et `static/uploads/` sont ignorés par Git.

## Modèle de données

Les 16 tables de la base couvrent quatre grands domaines :

- **Établissement** : `sites`, `salles`, `salle_photos`, `promotions`, `settings`, `annonces`.
- **Comptes** : `users`, `password_reset_tokens`, `pwd_requests`, `notifications`.
- **Réservation** : `reservations`, `reservation_participants`, `blocages`.
- **Signalements** : `reports`, `report_events` (historique), `report_comments` (échanges).

(`sqlite_sequence` est une table technique gérée automatiquement par SQLite pour les identifiants auto-incrémentés.)

## Installation sous Windows 11

L'application peut être développée sur une autre machine (Mac, Linux) ; `secrets.env`, `mail.env` et la base ne passent pas par Git.

Prérequis : [Python 3.12 ou plus récent](https://www.python.org/downloads/windows/) et [Git](https://git-scm.com/download/win). Toutes les commandes se lancent dans PowerShell, sans droits administrateur.

### 1. Récupérer le code

```powershell
git clone https://github.com/JohanHeurtebisePro/SalleDispo-V2.git
cd SalleDispo-V2
```

Tant que la branche `securite-tailscale` n'est pas fusionnée dans `main`, ajoutez : `git switch securite-tailscale`.

**Reprise d'une base existante** : copiez maintenant dans ce dossier `salledispo.db` **et** le `secrets.env` d'origine (plus `static\uploads\` pour les photos). `FLASK_SECRET_KEY` déchiffre les URL ICS ; avec une autre clé, elles devront être ressaisies.

### 2. Lancer l'installation

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\installer.ps1 -UrlPublique https://NOM-DU-PC.VOTRE-TAILNET.ts.net
```

Remplacez l'adresse par celle de votre PC (sans Tailscale pour l'instant : omettez `-UrlPublique`, vous modifierez `mail.env` plus tard). `-ExecutionPolicy Bypass` ne vaut que pour cette commande : le réglage de Windows n'est pas modifié.

Le script crée le venv, installe les dépendances, crée `secrets.env` et `mail.env` (ASCII, **jamais écrasés**), initialise la base et demande le mot de passe du super-admin. Il peut être relancé sans risque.

### 3. Fichiers à vérifier ou modifier

| Fichier | Créé par l'installation | À faire |
|---|---|---|
| `secrets.env` | Oui, avec une clé aléatoire | Rien. **En garder une copie en lieu sûr et ne plus changer la clé** |
| `mail.env` | Oui, e-mails désactivés | Vérifier `APP_BASE_URL` |
| `salledispo.db` | Oui, vide | Ne pas modifier à la main |
| `mail.example.env`, `secrets.example.env` | Présents dans Git | Ne **pas** les remplir : ce sont des modèles publics |

Pour les ouvrir :

```powershell
notepad .\secrets.env
notepad .\mail.env
```

Contenu minimal de `secrets.env` :

```ini
FLASK_SECRET_KEY=la-cle-generee-par-l-installation
SMTP_PASSWORD=
```

Contenu de `mail.env` sans e-mails :

```ini
EMAIL_ENABLED=false
APP_BASE_URL=https://NOM-DU-PC.VOTRE-TAILNET.ts.net
```

Pour activer les e-mails plus tard, passez `EMAIL_ENABLED=true`, remplissez les variables `SMTP_*` de `mail.env` ([liste complète](#variables)) et `SMTP_PASSWORD` dans `secrets.env`.

Règles : une variable par ligne, sans espace autour de `=`. **Relancez l'application après chaque modification.** Ces fichiers et la base sont ignorés par Git : ne les envoyez à personne.

<details>
<summary>Créer ces fichiers à la main, sans le script d'installation</summary>

Après le clone, si `secrets.env` et `mail.env` n'existent pas :

```powershell
py -3 -m venv venv
.\venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item secrets.example.env secrets.env
Copy-Item mail.example.env mail.env
.\venv\Scripts\python.exe -c "import secrets; print(secrets.token_hex(32))"
notepad .\secrets.env
.\venv\Scripts\python.exe database.py
.\venv\Scripts\python.exe scripts\creer_admin.py
```

La cinquième commande affiche une clé : collez-la après `FLASK_SECRET_KEY=`, puis enregistrez avant de continuer.

</details>

### 4. Premier utilisateur : le super-admin

Il n'existe aucun compte ni mot de passe par défaut. L'installation demande :

1. l'identifiant (`admin` si vous validez sans rien saisir) ;
2. le nom complet ;
3. le mot de passe, 12 caractères minimum, deux fois. Rien ne s'affiche pendant la saisie : c'est normal.

Si cette étape a été interrompue :

```powershell
.\venv\Scripts\python.exe scripts\creer_admin.py
```

La commande ne fait rien si un super-admin actif existe déjà. Pour en créer un autre, par exemple si le mot de passe du seul super-admin est perdu :

```powershell
.\venv\Scripts\python.exe scripts\creer_admin.py --forcer
```

### 5. Premiers réglages dans l'application

[Lancez l'application](#lancer), connectez-vous avec le super-admin, puis dans cet ordre :

1. **Sites** → « Nouveau site » : nom, horaires et **jours d'ouverture**. Une salle sans site est ouverte de 8 h à 20 h, du lundi au vendredi.
2. **Salles** → « Nouvelle salle » : identifiant, nom, capacité, site, et URL ou fichier ICS. Un fichier ICS local se place dans `salleICS\` (dossier à créer), et on ne saisit que son nom.
3. **Utilisateurs** → « Créer un compte étudiant » : un compte par camarade.
4. **Sites** → « Nouveau compte admin », si besoin : choisissez un site pour un admin limité à ce site. **Sans site, le compte est super-admin.**
5. **Paramètres** : nom, couleur et logo de l'établissement.

**Donner son accès à un camarade** : créez son compte, puis cliquez sur la clé (« Réinitialiser MDP ») de sa ligne. Un mot de passe temporaire s'affiche une seule fois : transmettez-le-lui, il devra le changer à la première connexion. Sans cette réinitialisation, le mot de passe choisi à la création reste valable, et vous le connaissez.

**Mot de passe oublié**, e-mails désactivés : la demande apparaît dans **Utilisateurs** → « Demandes de réinitialisation ».

### Lancer

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\lancer.ps1
```

waitress écoute sur `127.0.0.1:5001` ; journal dans `logs\salledispo.log` ; arrêt par `Ctrl+C`. Pour tester sur le PC en HTTP, **sans** Tailscale, ajoutez `-TestLocal` : sans cette option, le cookie de session exige HTTPS et la connexion en `http://` échoue (formulaire expiré). Retirez l'option pour l'usage normal.

Le PC doit rester allumé, connecté et ne pas se mettre en veille.

### Mettre à jour

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\sauvegarder.ps1
git pull
powershell -ExecutionPolicy Bypass -File .\scripts\installer.ps1
```

### Variables

| Fichier | Variable | Description |
|---|---|---|
| `secrets.env` | `FLASK_SECRET_KEY` | **Obligatoire.** Signe les sessions et chiffre les URL ICS |
| `secrets.env` | `SMTP_PASSWORD` | Mot de passe d'application SMTP |
| `mail.env` | `EMAIL_ENABLED` | `false` par défaut |
| `mail.env` | `APP_BASE_URL` | Adresse utilisée dans les liens des e-mails |
| `mail.env` | `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_FROM`, `SMTP_TLS`, `SMTP_SSL` | Serveur SMTP |
| environnement | `COOKIE_SECURE` | `true` par défaut ; `false` pour un test local en HTTP |
| environnement | `HOST`, `PORT` | `127.0.0.1` et `5001` par défaut |
| environnement | `SALLEDISPO_DB`, `SALLEDISPO_LOGS` | Emplacement de la base et des journaux |
| environnement | `LOG_PROXY` | `true` : journalise les en-têtes du proxy (diagnostic) |
| environnement | `ICS_SUMMARY_MODE` | `filtered` (défaut), `none` ou `full` |
| environnement | `ENT_AUTH_MODE`, `ENT_SESSION_COOKIE`, `ENT_API_TOKEN` | Authentification des flux ICS. ⚠️ Envoyée à **toutes** les URL ICS configurées |

Les variables « environnement » peuvent aussi être placées dans `secrets.env`, sauf `HOST`, `PORT` et `COOKIE_SECURE`, fixées par `lancer.ps1`.

## Accès par Tailscale

Ces commandes sont à exécuter vous-même : aucun script ne modifie Windows ni Tailscale. **N'utilisez ni Funnel, ni redirection de port, ni règle de pare-feu entrante** : l'application n'écoute que sur la machine.

1. Dans la console Tailscale, page **DNS** : activez **MagicDNS** puis **HTTPS Certificates**. Le nom de la machine peut figurer dans les journaux publics de certificats : renommez-la si besoin.
2. Application lancée (sans `-TestLocal`), sur le PC :

   ```powershell
   tailscale serve --bg 5001
   tailscale serve status
   ```

   Le statut doit indiquer `tailnet only` et `proxy http://127.0.0.1:5001`.
3. iPhone : installez Tailscale, connectez-vous au même compte, ouvrez `https://NOM-DU-PC.VOTRE-TAILNET.ts.net`.
4. Camarades : console Tailscale → **Machines** → le PC → **Share**. Chacun accepte le lien avec son propre compte, puis utilise la même adresse. Créez-leur ensuite un compte étudiant dans SalleDispo.
   Le partage donne accès à la machine selon vos règles d'accès, **pas seulement à SalleDispo** : limitez les utilisateurs partagés (`autogroup:shared`) au port 443.
5. Arrêter la publication :

   ```powershell
   tailscale serve reset
   ```

   Cette commande efface toute la configuration Serve de la machine.

**Vérifier les en-têtes** : lancez une fois avec `$env:LOG_PROXY="true"`, ouvrez le site depuis l'iPhone et cherchez `[proxy]` dans le journal : `pair=127.0.0.1` et `HTTP_X_FORWARDED_FOR` égal à l'adresse Tailscale (`100.x.y.z`) de l'iPhone. Puis `Remove-Item Env:LOG_PROXY` et relancez.

## Sauvegarde et restauration

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\sauvegarder.ps1 -Conserver 14
```

La copie est cohérente même si l'application tourne, vérifiée, et placée dans `sauvegardes\` (ou `-Dossier`). Conservez à part, en lieu sûr, `secrets.env` et `static\uploads\` : ils n'y sont pas inclus.

Restauration, application arrêtée :

```powershell
Remove-Item .\salledispo.db-wal, .\salledispo.db-shm -ErrorAction SilentlyContinue
Copy-Item .\sauvegardes\salledispo_AAAAMMJJ_HHMMSS_xxxxxx.db .\salledispo.db
```

## Développement et tests

Sur Mac ou Linux :

```bash
python3 -m venv venv
venv/bin/pip install -r requirements-dev.txt
venv/bin/python -m pytest
```

Les tests utilisent une base temporaire et ne lisent ni `mail.env` ni `secrets.env`. Pour lancer l'application : remplissez `secrets.env`, créez le compte avec `venv/bin/python scripts/creer_admin.py`, puis `COOKIE_SECURE=false venv/bin/python serveur.py`.

## Sécurité

- **Démarrage refusé** sans `FLASK_SECRET_KEY`. Pas de mode debug, écoute sur `127.0.0.1`.
- **CSRF** (Flask-WTF) sur toutes les requêtes `POST`, formulaires et AJAX.
- **Droits** vérifiés côté serveur : un étudiant n'agit que sur ses données ; un admin de site, que sur son site ; comptes, annonces et réglages globaux réservés au super-admin.
- **Mots de passe** hachés avec `scrypt` ; changement imposé après un mot de passe temporaire.
- **Connexions** : 5 échecs par IP ou 15 par compte en 5 minutes entraînent un blocage croissant (5 min à 1 h). Compteurs en mémoire : un seul processus, remis à zéro au redémarrage. Une personne ayant accès au site peut ainsi bloquer temporairement un compte.
- **Proxy** : `X-Forwarded-For` et `X-Forwarded-Proto` ne sont acceptés que d'un unique proxy local (Tailscale Serve).
- **Cookies** `HttpOnly`, `SameSite=Lax`, `Secure`.
- **En-têtes** (Flask-Talisman) : CSP, anti-cadre, `nosniff`, HSTS en HTTPS. La CSP garde `'unsafe-inline'`, car les pages contiennent des scripts en ligne : l'échappement des données reste la protection principale.
- **URL ICS** chiffrées en base ; fichiers ICS locaux limités à `salleICS/`.
- **Redirections** limitées aux adresses internes ; formules neutralisées dans l'export CSV.

Limites connues : un changement de mot de passe ne ferme pas les sessions déjà ouvertes ; la déconnexion est un simple lien ; Bootstrap et les polices viennent de CDN externes ; les photos de salles sont accessibles sans connexion à qui connaît leur adresse.

Ce projet reste un **projet étudiant** : il n'a pas fait l'objet d'un audit de sécurité formel et ne doit pas être exposé publiquement.

## Statut & licence

Ce dépôt est publié à titre de **démonstration et de portfolio** : il montre comment l'application est construite, mais n'est pas distribué avec une licence d'utilisation libre. Sauf mention contraire, tous droits sont réservés — n'hésitez pas à me contacter si vous souhaitez réutiliser tout ou partie du code.

## Auteur

Développé par Heurtebise Johan — https://heurtebisej-pro.com
