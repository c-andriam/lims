# Qualification de l’intégration Phase 2

## 1. Contre-analyses et calculs

Le 15 décembre 2026, tests en recette avec données fictives, réseau
désactivé, code d’intégration copié dans un répertoire temporaire de
senaite-d16-qualification et chargé dans PYTHONPATH avec bin/instance run.
Chaque scénario annule sa transaction. Aucun envoi de rapport.

- d16-c08-scientific-replacement-final.py valide deux remplacements de
  même type (retract puis retract, retest puis retest). Les trois résultats
  restent distincts. Les liens, empreintes, verrous, identités et positions
  de feuille sont contrôlés. Une erreur injectée annule le deuxième changement.
  Une nouvelle requête retrouve la position active, contrairement au cache
  de position réutilisé dans la requête du banc. Vérification indépendante
  et garde de publication passent. Un avertissement natif de position a
  été observé pendant la réutilisation de la requête.
- Dans les essais exploratoires, les séquences mixtes n’ont pas toutes
  promu l’échantillon à verified. Une nouvelle tentative dans la même
  requête a aussi présenté cette limite. Les séquences mixtes et les
  chaînes indépendantes sur le même échantillon sont donc refusées avant
  modification. Les deux refus mixtes préservent les données et le registre.
  Restent à éprouver les séquences plus longues et les requêtes navigateur.
- d16-c08-submit-calculation-preflight.py vérifie 4, 8, 12 et 20 sur deux
  branches convergentes. Une modification directe du résultat calculé ou
  de sa source à la soumission est refusée. Enregistrer et recalculer avant
  soumission. Un refus sur la dépendance racine préserve tout le graphe.
  d16-c08-submit-graph-permissions.py a validé le refus et la cascade
  autorisée sur la base initiale. Une analyse indépendante reste intacte.
- Le remplacement direct d’une analyse participant à un calcul reste
  interdit. La réaffectation de ses dépendances n’est pas qualifiée.

## 2. Contrôle qualité dans la feuille de travail

La décision métier du 15 décembre 2026 retient les tolérances de SENAITE
seules, le signalement des limites absentes et les NOK non bloquants.
Le récapitulatif, en lecture seule au chargement, affiche la position,
le mot-clé et l’état pour les contrôles accessibles aux utilisateurs internes
habilités. Il ne change ni autorisation, ni seuil, ni valeur, ni workflow.

Les duplicatas utilisent getResultsRange du duplicata et la variation
de l’analyse initiale. SENAITE 2.6.0 déclare 0.00 par défaut sur le champ
DuplicateVariation. Le bandeau précise qu’un zéro peut être cette valeur
par défaut. Une variation absente n'est jamais remplacée par zéro par
Trimeta. Pour les références, les bornes proviennent du service dans
l’échantillon de référence. Absence de borne, inversion des limites,
référence périmée, attente et résultat non comparable sont distingués.

Cinq tests purs et le scénario natif d16-c08-native-ajax-verify.py passent.
Avec une source à 10 et une variation à 5 %, 10,5 est inclus et 10,6 est NOK.
Pour une référence de 9 à 11, 9 est inclus et 12 est NOK. La suppression
des limites sur la seule fixture signale un seuil absent. Les deux alertes
sont rendues pour l’analyste, aucune pour le client. Un lot mélangeant
résultats de routine et contrôle est refusé sans écriture partielle.
La saisie propre aux contrôles ne passe pas par le modèle CSV de routine.

## 3. Matrice scientifique D16

Résultats du contrôle des trois permissions Trimeta sur la feuille,
l’échantillon et l’analyse dans d16-c08-native-ajax-verify.py.

| Rôle SENAITE | Vérifier | Approuver | Publier |
|---|---|---|---|
| LabClerk | Non | Non | Non |
| Analyst | Non | Non | Non |
| Verifier | Oui | Non | Non |
| LabManager | Non | Oui | Non |
| Publisher | Non | Non | Oui |
| RegulatoryInspector | Non | Non | Non |
| Client | Non | Non | Non |

Les 63 comparaisons passent. Les rôles Client, ClientGuest, Manager et
Site Administrator associés simultanément aux trois rôles scientifiques
ne reçoivent aucune capacité du résolveur pour ces opérations. Les 12
contrôles d’exclusion passent. Le profil d’administration ne vaut pas
habilitation scientifique.

Une permission reste soumise au périmètre, aux droits natifs, à la
séparation des intervenants, à la révision et à l’état de l’objet.
Cette matrice ne certifie pas les droits de toutes les pages Plone,
les groupes temporaires, la révocation en session ni les permissions
d’une installation réelle. Les utilisateurs sont synthétiques.

## 4. Traçabilité des révisions

Pour les nouvelles révisions, le registre lie l’instantané précédent
à l’acteur et à l’horodatage. Pour une modification de résultats, il
conserve les identifiants des analyses et les noms des champs modifiés.
Pour un remplacement, il conserve l’action, la source et la cible. Aucune
copie des valeurs brutes n’est ajoutée à ces événements. Les vérifications
et approbations restent liées à la révision qu’elles concernent.

Le test pur refuse un lien historique contradictoire et un remplacement
sur le même identifiant. Les scénarios natifs vérifient le détail de la
saisie CSV, la conservation des anciens résultats, les deux types de
remplacement et l’annulation du lot lors d’une erreur. Aucune réécriture
des anciennes révisions. Ce journal ZODB ne constitue ni une signature
cryptographique ni une preuve de remise du COA.

## 5. MP02 sur la branche intégrée

Rejeu isolé le 15 décembre 2026 des scripts test-scheduled-backup,
test-backup, test-storage-lock, test-backup-retention, test-backup-robustness,
test-backup-remote-retry et test-receiver-mixed réussi. test-restore-recovery
réussit 5/5 scénarios principaux et refuse le blob manquant avec retour à
la sauvegarde de secours. Voir qualification-mp02-2026-12-15.md.
Aucune mise à niveau des scripts installés. Le cycle planifié réel,
le site distant et la coupure physique restent hors de cette vérification.

## 6. Concurrence et temps de traitement

Le 15 décembre 2026 dans l'image 2.6.0 isolée, 1 CPU et 512 Mio,
test-scientific-ledger-zodb.py passe 14 tests. test-phase2-contention.py
lance dix séries de quatre rédacteurs simultanés sur MappingStorage.
Dix validations et trente conflits, onze révisions avec la valeur initiale.
La prévisualisation CSV sur cinq passages donne des médianes de 1,7,
17,2 et 75,7 ms pour 100, 1 000 et 5 000 lignes fictives.
Ces mesures excluent le navigateur, le catalogue, le disque et le réseau.
Elles ne dimensionnent pas la production.

## 7. Saisie Excel des fiches

Voir [le guide et les limites](saisie-excel-fiches.md). Le 15 décembre 2026,
d16-c08-native-ajax-verify.py a exécuté dans SENAITE 2.6.0 isolé les
scénarios suivants, sur deux fiches fictives et avec annulation finale.

- Rendu du formulaire, refus GET, export POST avec 93 champs en plus des
  deux identifiants dans la configuration testée. Réimport inchangé sans
  écriture, lecture seule du client et modification des remarques autorisée.
- Refus du fichier illisible, d'une formule, d'un en-tête changé, de lignes
  retirées ou dupliquées, d'une modification du client, du type, de l'UID
  ou du signataire. Refus de la date invalide, de la précision excessive,
  du mauvais type de contact, d'une conformité inconnue et du code dupliqué.
- Panne simulée à l'ouverture du deuxième gestionnaire d'écriture.
  Retour à l'état initial vérifié par comparaison des données et acceptation
  du modèle précédent. Plone choisit une clé dans son trousseau, donc deux
  jetons valides ne sont pas nécessairement identiques.
- Import POST partiel. Relecture de 0012, case cochée, poids à 13.56,
  remarques accentuées, date, NOK, préparateur et validateur technique.
  Cellule jaune vide sans écrasement et rejet du modèle devenu obsolète.
  La suite native se termine par la republication de recette et le refus
  après modification des résultats. 635 tests unitaires réussis séparément.
  Les essais Excel utilisent le compte de recette Manager et des classeurs
  générés par Python. La qualification sur poste reste ouverte.

## 8. Import au niveau des tableaux de résultats

Les tableaux laboratoire et terrain utilisent chacun un modèle CSV distinct.
La colonne Feuille représente l'identifiant de la fiche dans les deux
tableaux d'un échantillon. Les vues classique et transposée d'une même
feuille partagent un seul modèle. Utiliser « Importer » puis « Exporter le
modèle ». Le CSV de consultation natif ne remplace pas le modèle authentifié.
Seule la colonne Resultat est saisissable, uniquement pour les résultats
numériques directs attribués à l'utilisateur. Les calculs, options, seuils
de détection et contrôles qualité restent exclus. Les cellules vides ne
remplacent aucune mesure. Aucun envoi en vérification.

Rejeu synthétique d16-c08-native-ajax-verify.py sur le point de capture
de la fixture. Import de 18,75, rejet sur l'autre point de capture, une
autre fiche et la feuille, puis refus du rejeu. Le test de panne CSV
confirme le retour arrière sur deux fiches. 635 tests unitaires et huit
cas de routage JavaScript réussis. À vérifier sur navigateur avec les deux
points de capture effectivement renseignés et les changements de page React.

## 9. Liste des échantillons

Le scénario XLSX de d16-c08-native-ajax-verify.py valide l'export depuis
deux UID de recette, le refus sans modification après désélection d'une
fiche, puis la relecture de la provenance après import complet.
Les 635 tests unitaires ont réussi. Le routage utilise les cases uids:list
de senaite.app.listing 2.6.0. Le clic dans le navigateur reste à qualifier.

## 10. Colonnes d’analyse Excel

Le [guide d’import des analyses](import-tableaux-analyses.md) décrit les
modèles, les colonnes et les exclusions. Recette synthétique SENAITE 2.6.0
du 15 décembre 2026, transactions annulées en fin de scénario.

- d16-c08-native-ajax-verify.py valide la méthode autorisée, l’unité g/L,
  le brouillon numérique 15,25, le rejet du changement de mot-clé et du rejeu.
  Les essais des fiches et des résultats CSV passent dans la même exécution.
- d16-c08-dynamic-repetitions.py refuse une modification directe de la
  moyenne. Modifier R3 de 18 à 21 pour les mesures 12, 15, 18 recalcule 16.
- d16-c08-analyst-endpoint.py rejette le faux contact, accepte le contact
  éligible et conserve le compte de workflow. Une erreur injectée après
  affectation et avant les mesures rétablit le contact et le registre.
  L'exception volontaire du test d'affectation individuelle est journalisée.
- Manifeste de 86 scripts vérifié. 635 tests unitaires réussis. Les huit
  suites JavaScript passent sous Node 22 isolé, dont dix cas de routage.
  Le Node 12 du serveur ne fournit pas Blob au test PDF existant.

Restent à qualifier sur les rôles cibles le terrain, les options de texte
et de choix, instruments, remarques, visibilité, incertitudes, volumes
limites et l’aller-retour Excel depuis le navigateur. Aucun déploiement.
