# Réception des phases I et II avant mise en production

Revue du 20 décembre 2026 sur SENAITE 2.6.0. Base examinée e7de676.
Le passage en production reste suspendu tant que les preuves du site cible manquent.
La recette synthétique valide des scénarios isolés avec un catalogue fictif.

## Périmètre contrôlé

Les 14 demandes du document Word sont identifiées dans [la revue initiale](audit-production-2026-11-27.md).
Le classeur du laboratoire comporte 138 cellules renseignées dans les six colonnes de besoins à partir de la ligne 3, titres intermédiaires compris.
Les réserves ci-dessous actualisent [la matrice historique](phase2/reception-matrice-actualisee.md).
Une présence dans le code ne vaut pas accord métier.

| Source | Mise en œuvre et preuve à rapprocher | Essai à mener sur une copie représentative |
|---|---|---|
| I D1–D4 | Réception, analyse, assurance qualité, listes et suggestions. Champs obligatoires et chronologie dans les contrôles de réception. | Créer et retrouver un lot, contrôler les unités, les droits et les suggestions par rôle. |
| I D5–D9 | COA, historique équipement, analyste, code en feuille de travail et répétitions. | Comparer la moyenne à un exemple approuvé, vérifier l’opérateur et la séparation des validations. |
| I D10–D14 | Nommage, export groupé, tableau de bord et exports des feuilles et rapports. | Rapprocher les lignes filtrées des exports sur le volume cible. Comparer un COA long FR et EN au modèle approuvé. |
| II A3–A16 | 14 lignes. Réception manuelle et Excel, code client distinct du lot, contact et services. | Tester une création par client, les doublons et les refus. Vérifier que le lot complet reste intact après erreur. |
| II D3–D61 | 59 lignes. Les champs de fin d’extraction, filtration et dilution, C4/C5, contrôle général HPLC, dates des réactifs, opérateur de transmission et détail sont présents dans qualitydata/extender.py. D58 bloque après V5. | Confirmer la signification de D22, la gestion commune de D41 et D42, les mesures TH, extrait sec et AW, les opérateurs, les corrections NOK et les transmissions. Tester réémission, partitions et nouveaux essais. |
| II G3–G6 | 4 lignes. Clients et contacts, droits natifs, import par client. | Vérifier que les utilisateurs externes et les comptes à rôles cumulés ne voient pas un autre client. |
| II J3–J41 | 38 lignes renseignées. COA, métadonnées, contrôles de publication et [cinq ratios](phase2/ratios-analytiques.md). | Contrôler les neuf services du catalogue, les unités, arrondis, seuils, valeurs censurées et absentes, dénominateurs nuls, signatures et QR sur le domaine final. |
| II N3–N16 | 14 lignes. Stocks, matériel, mouvements, historique, lots, alertes et métrologie. | Réconcilier les soldes, les numéros de série et les seuils avec l’inventaire physique. Tester les restrictions de consultation et un mouvement simultané. |
| II Q3–Q11 | 9 lignes. Audits, actions correctives, échéances et clôtures. | Vérifier lecture, modification, refus et destinataires. Tester la remise sur une boîte de recette autorisée. |

## Vérifications sur le serveur

Depuis le dépôt utilisé pour le dernier déploiement, lancer `make recette` dans un terminal local.
Cette commande distincte ne lance ni migration ni redémarrage. Elle exige Docker ou Podman, une adresse IPv4 et le proxy Caddy interne du projet. Vérifier l’adresse affichée avant de saisir le compte administrateur du site. Le mot de passe reste dans le processus. Aucun suivi de redirection. Ne transmettre que le statut et le nom de l’écran en échec.

Le contrôle compare le code à l’empreinte du dernier déploiement, le conteneur, le volume et la configuration Caddy. Il vérifie la connexion avec le certificat racine du proxy, puis lit les écrans par HTTPS. Les accès peuvent apparaître dans les journaux. Une réponse HTTP correcte ne prouve pas qu’un formulaire peut être enregistré ni que le poste client fait confiance au certificat.

## Décision

Consigner la version Git, le site, la date, les rôles utilisés, l’essai, le résultat observé, la preuve expurgée et le responsable de chaque vérification. En cas d’écart, conserver le dernier déploiement validé. Avant bascule, restaurer la sauvegarde dans une instance isolée, contrôler les objets, pièces jointes et anciens PDF, mesurer le délai et vérifier la procédure de retour. Confirmer la rotation de tout secret divulgué. Faire valider les méthodes et les rapports par le laboratoire et la reprise par l’exploitation. Aucun envoi réel durant les essais sans accord explicite.
