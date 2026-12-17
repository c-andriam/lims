# Phase 2 — Association dynamique des lots aux échantillons (D26–D29)

Suite directe du lot c1b21b4. Le référentiel de stock reste unique :
aucune liste fermée de réactifs, aucune duplication de catalogue et
aucun changement des quatre champs historiques des solvants. La page
interne de l'échantillon permet d'associer un lot courant sélectionné
depuis le journal, avec une date de référence déclarée. Le serveur
résout la révision et copie les métadonnées du lot (code, catégorie,
nom, lot, fournisseur, acquisition, fabrication, péremption).

Les dates connues encadrent la date déclarée ; une date inconnue reste
vide. La date déclarée ne peut être future. Un lot inutilisable ou une
révision remplacée est refusé. Un même couple code/lot ne peut être actif
deux fois ; plusieurs lots différents restent possibles. Une annulation
exige un motif et conserve l'association et la preuve initiales. Chaque
événement porte un numéro, un acteur et une date UTC. Les anciennes
fiches restent lisibles sans migration.

Le rattachement n'est ni une preuve automatique d'utilisation réelle
ni une sortie de stock : pas de débit, pas de création d'article,
pas de modification du journal stock. Une quantité à zéro ne suffit
pas à refuser une déclaration rétrospective. Les règles de stock restent
inchangées. La lecture exige les droits de stock et de lecture de
l'échantillon/résultats. L'écriture exige également les droits natifs de
modification, un échantillon reçu ou à vérifier, sans décision technique
ni approbation inscrite, sans partition/retest (recette spécifique à
prévoir). La preuve signée est liée à l'échantillon, à la version
d'association et à la révision du stock. Vérification CSRF, dépendances
de lecture ZODB et transaction de la requête ; aucun commit manuel.

Tests de logique pure : révision remplacée, dates, nouveau réactif,
lot dupliqué, correction historisée, conservation de la preuve, absence
de mouvement et compatibilité des articles anciens. La sélection
actuelle parcourt le journal ; à mesurer sur des volumes importants
avant d'introduire un index persistant rétrocompatible.

À qualifier en vraie instance synthétique : rendu, POST, ACL, persistance,
concurrence, sauvegarde/restauration, intégration éventuelle aux
empreintes scientifiques et COA. Aucun changement COA ou d'import XLSX
dans ce lot. Ne pas présenter cette association comme preuve scientifique
qualifiée avant ces validations. Production et main inchangées.

## Recette automatisée complémentaire

La recette navigateur ajoute une catégorie et un lot de méthanol fictifs,
vérifie les trois dates en relecture, refuse deux incohérences sans
nouvelle révision et enregistre l'acquisition d'une pipette sans date de
fabrication. Elle vérifie ensuite le lien depuis la fiche, le refus
d'une date antérieure à l'acquisition, le rejet du rejeu et du doublon,
la conservation du lot historique après modification du stock, la
correction motivée, la séparation des deux échantillons et l'absence
de débit ou de mouvement. Les accès directs des rôles vérificateur,
éditeur de certificats et client sont testés. Les vérifications sont
placées avant le test existant du formulaire individuel afin d'isoler
les nouveaux résultats. Le contrôle post-restauration vérifie également
les dates, le journal et les associations enregistrées.

Les résultats restent à confirmer sur la CI. La qualification
concurrente, l'autorisation d'écriture par rôle et les cas de verrouillage
après décision nécessitent encore une recette dédiée. Aucun test existant
n'est désactivé ni assoupli.

## Résultats de la recette 61 et contrôle de restauration

La recette navigateur 61 a effectivement validé les dates de stock,
l'association dynamique et sa correction historisée, l'absence de
mouvement involontaire et le refus des accès directs des rôles exclus.
Le formulaire individuel reste en échec : les étapes de restauration et
de lecture scientifique ne sont donc pas encore exécutées.
Le script de contrôle du volume restauré distinct attend désormais
cinq articles et 63 événements, avec vérification intégrale de la
chaîne avant/après, des dates et des preuves d'association rattachées
au journal. La relecture du volume original demeure un contrôle
indépendant. Les deux ne doivent pas être confondues.

## Qualification complémentaire des écritures et verrouillage scientifique

Le contrôle de relecture de la base synthétique originale exerce la
vue POST enregistrée avec de vrais acteurs et des jetons CSRF. Il
vérifie le refus d'une requête sans CSRF, des rôles vérificateur,
éditeur et client, puis du responsable laboratoire après la transition
native de vérification et après approbation finale. Une ancienne preuve
et une preuve nouvellement signée ne permettent pas de contourner
le verrouillage. Le journal du stock, les associations des deux
échantillons et les données scientifiques doivent rester identiques
après chaque refus. Ces tests ne modifient ni la politique de droits
ni les transitions existantes. Ils restent à exécuter en CI ; la
concurrence réelle entre transactions reste à qualifier séparément.

## Recette 65 — restauration et lecture à froid

La recette Chromium 65 a réussi, y compris le formulaire individuel.
Le volume restauré a passé le contrôle SHA-256 de Data.fs et la chaîne
complète de cinq articles et 63 événements. Le premier échec restant
est la relecture de l'historique local des associations. Le lecteur
utilisait vars(aq_base(sample)) sans activer l'objet ZODB, alors que le
lecteur du registre scientifique existant active explicitement l'objet
avant de lire ses attributs. Le correctif réutilise cette fonction et
renvoie une copie détachée. Le test force désormais une lecture à froid,
contrôle l'absence de mutation et vérifie qu'une copie modifiée ne peut
pas altérer les données persistantes. La cause présumée reste à confirmer
par la prochaine restauration intégrale ; aucune donnée historique n'est
recréée ni modifiée par ce correctif.

## Recette consolidée 66 — réussite

La recette 66 (50144119733), commit 2128a08, a réussi de bout en bout.
Le volume restauré contient cinq articles, 63 événements de stock et
les trois événements de traçabilité des réactifs. Lecture à froid,
intégrité et copie détachée validées. Les refus POST sans CSRF, des
rôles exclus, après vérification technique et après approbation finale
sont validés, ainsi que la recette scientifique et les quatre PDF FR/EN.
La concurrence réelle spécifique aux associations, leur intégration
éventuelle aux empreintes scientifiques et les cas partition/retest
restent ouverts. Il ne s'agit pas d'une réception métier en production.
