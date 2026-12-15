# Phase 2 — Précision et importation

## A12 — Filtre du tableau de bord et présentation

Le 15 décembre 2026, avant correction, 1.00000000000000001 passait sous
un maximum de 1, une borne non numérique pouvait désactiver le filtre
et une limite <0.005 conservait le point en français. Les tests de
régression ont reproduit les trois défauts.

Les tris et filtres de vanilline utilisent désormais Decimal. Une borne
vide reste facultative. Une borne non vide invalide ne retourne aucune
ligne. Les résultats censurés restent exclus des comparaisons numériques.
Les valeurs limites conservent leur précision en français et en anglais.
Les essais ne modifient aucune mesure stockée. La règle actuelle d'arrondi
à deux décimales pour les mesures ordinaires reste à valider par le métier.

Exécution sur la branche d'intégration avec run_pure.py, 619 tests réussis.
Dans l'image SENAITE 2.6.0, 81 tests réussis sur test_dashboard,
test_dashboard_sorting, test_coa_precision_pure et test_worksheet_precision.
Ces suites se recouvrent. Elles ne couvrent pas le rendu final en navigateur.

## Import CSV — Décision du 15 décembre 2026

Seul le modèle exporté par le LIMS est destiné à la réimportation. Toutes
les lignes doivent rester présentes. Un résultat vide signifie conserver
la valeur en base. Les résultats saisis restent modifiables dans le LIMS
avant soumission, conformément aux permissions natives.

Le premier lot ajoute un lecteur sans écriture. Le serveur fournit les
colonnes, les lignes de référence et la clé de chaque analyse. Les huit
tests test_csv_preview passent dans SENAITE 2.6.0. Ils couvrent notamment
les cellules vides, doublons, changements de contexte, séparateurs FR/EN,
ordre des lignes, encodage et absence de résultat partiel en cas d'erreur.

## Feuille de travail — mode opératoire

1. Ouvrir la feuille avec le compte de l'analyste affecté. Enregistrer
   d'abord toute saisie en cours dans le logiciel.
2. Dans « Résultats par CSV », choisir « Exporter le modèle ». Ce modèle
   dédié est indépendant des colonnes du listing et de sa pagination.
   Les autres exports restent destinés à la consultation.
3. Dans le tableur, ouvrir le fichier en UTF-8, séparateur point-virgule,
   en conservant les colonnes comme texte pour éviter les conversions
   automatiques. Conserver tous les en-têtes et toutes les lignes.
4. Saisir uniquement dans Resultat. Le point ou la virgule représentent
   la décimale. Utiliser des nombres sans séparateur de milliers, exposant,
   formule ou signe de limite de détection. Zéro est une mesure. Une case
   vide ne change rien et ne supprime aucune donnée.
5. Enregistrer au même format. Dans la même feuille avec le même compte,
   choisir le fichier puis « Importer sans soumettre ». Vérifier le retour
   et les résultats. Corriger si nécessaire dans le logiciel. La soumission
   et les contrôles scientifiques restent des opérations distinctes.
6. Si les données, la feuille ou les habilitations changent, réexporter
   un modèle à jour. Ne pas modifier manuellement la référence du modèle.

Le fichier est limité à 4 Mio dans cette version. Le périmètre initial
couvre les analyses de routine numériques affectées à l'utilisateur,
en état assigned et sans calcul, choix de résultats ou opérateur de
détection. Les autres cas restent dans les parcours natifs. Le serveur
reconstruit le contexte, vérifie un jeton Plone propre au modèle, à
l'utilisateur et aux révisions, puis passe par la sauvegarde de saisie
existante. Cette preuve technique ne vaut pas approbation scientifique.

## Recette synthétique

Dans senaite-d16-qualification, réseau désactivé, copie temporaire du
paquet d'intégration dans PYTHONPATH, exécution par bin/instance run du
scénario scripts/qualification/d16/d16-c08-native-ajax-verify.py.
Formulaire rendu avec authentificateur, export de deux lignes, réimport
vide, partiel et complet, maintien du zéro, correction manuelle, refus
de GET, du POST sans jeton, d'une unité modifiée et du modèle périmé.
Les appels emploient une requête Zope réelle et un fichier en mémoire.
Aucun envoi SMTP. Annulation de la transaction de recette. Restent à
qualifier l'interface navigateur, le transfert multipart réel, les
tableurs utilisés au laboratoire et les gros volumes.

Un défaut injecté après les écritures et avant la réponse a annulé le
lot complet. Les résultats, empreintes, registres et états des deux
échantillons correspondent aux valeurs relevées avant le test.
