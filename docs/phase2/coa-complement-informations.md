# COA — complément des informations descriptives (J6–J16)

La matrice versionnée des besoins signale des informations à compléter.
Ce lot rend visibles le code article et le numéro de fiche d'analyse,
distincts de la référence du rapport, et la quantité mise sous analyse
en grammes, distincte du poids à la réception. Les champs existants
CodeArticle, AnalysisSheetNumber, QuantityUnderAnalysis et ReceptionWeight
sont les sources uniques. Les deux poids utilisent le format numérique
COA FR/EN existant, sans calcul ni substitution entre les champs.
Une valeur manquante reste non renseignée. Aucun changement de schéma,
de données, de permissions, de calculs ou de circuit d'approbation.

Ces quatre champs figurent déjà dans l'empreinte trimeta-coa-metadata-v3.
Le lot ne change ni la version ni le calcul de cette empreinte. Les
PDF archivés ne sont pas modifiés. Les nouveaux rendus doivent passer
la recette des quatre PDF synthétiques (provisoires et définitifs,
FR/EN) : valeurs distinctes de 500 g et 100 g, code article, numéro de
fiche propre à chaque échantillon, pagination et séparation des clients.
Les contacts, la référence PO, les ratios et la mention exacte de portée
restent à rapprocher de la spécification originale. Le classeur n'a pas
été retrouvé dans les fichiers accessibles lors de la reprise ; aucun
calcul analytique ou équivalence métier n'est inventé.

## Lot complémentaire — titre du signataire et portée (J38–J41)

La recette 70 a réussi. L'en-tête coa_info.pt affiche déjà le contact
client natif et ses coordonnées. La mention de portée des résultats
existe dans coa_discreeter.pt. La synthèse affiche désormais aussi le
titre professionnel du signataire désigné lorsqu'il est renseigné,
sans le confondre avec l'auteur de la décision effective. JobTitle est
déjà couvert par l'empreinte v3 du signataire. Aucune réapprobation
implicite, aucune modification des PDF archivés. Les quatre PDF de la
fixture doivent contenir le titre fictif, le contact et la mention de
portée dans la langue du rapport. L'identité et le texte exact du contact
restent à qualifier plus finement ; les coordonnées ne sont pas toutes
couvertes par l'empreinte v3. ClientOrderNumber est le champ natif de
commande ; son ajout au rapport nécessite une décision de versionnement
de l'empreinte et des tests de réapprobation. Le rapprochement précis
avec le classeur métier reste ouvert.

## Correction visuelle demandée le 18 décembre

La recette 72 est réussie. Le bloc bleu était produit par coa_alerts.pt,
en plus de l'avertissement marron dans la synthèse. Seul le bloc bleu
provisoire est supprimé ; l'alerte d'invalidation, le marqueur de pied de
page et l'avertissement marron sont conservés. La section organoleptique
était déjà disponible conditionnellement, mais absente de la fixture,
qui ne contenait aucune valeur Texture, Color ou Aroma. La fixture les
renseigne maintenant, ainsi que le nom du client natif. Les PDF FR/EN
vérifient la présence de ces données et l'absence de l'avertissement
redondant. Les catégories et services demeurent dynamiques. Une recette
visuelle distincte avec plusieurs analyses reste nécessaire ; la fixture
scientifique de base conserve volontairement son seul service par
échantillon, pour préserver les tests d'isolation. Aucune donnée réelle
n'est ajoutée ou modifiée par ce lot.

## Recette visuelle complète, séparée des preuves scientifiques

La recette 73 a réussi le contrôle PDF français mais échoué sur le
libellé anglais attendu : le gabarit utilise « Sensory analysis ».
L'assertion est corrigée sans changer le gabarit. Une démonstration
provisoire distincte, avec sept services natifs répartis dans deux
catégories, est ajoutée à la fin de la recette. Ses valeurs proviennent
uniquement des exemples visuels fictifs : elles ne constituent ni des
mesures ni une spécification de laboratoire. Elle est générée dans un
savepoint annulé, sans approbation, publication, stockage de rapport ou
SMTP. Les tests PDF contrôlent les catégories, libellés, valeurs,
marqueur provisoire et pagination FR/EN. Deux PDF de démonstration
s'ajoutent aux quatre PDF de qualification habituels. L'identité
complète du laboratoire et les codes graphiques restent à qualifier.

## Contrôle visuel de la recette 74

Les six PDF ont été produits en deux pages. Le spécimen français a été
inspecté visuellement : synthèse et identification page 1, organoleptique,
sept mesures en deux catégories et responsables page 2. Aucun chevauchement
observé. Le bandeau bleu a disparu. La fiche Laboratory est vide dans la
fixture de base, donc l'identité et le pied de page ne sont pas renseignés.
Le spécimen enrichi renseigne l'objet natif uniquement dans le savepoint
annulé, avec identité, adresse, téléphone et domaine example.invalid
explicitement fictifs, ainsi que le titre du responsable. Le test vérifie
le texte de l'en-tête et les coordonnées sur chaque page FR/EN. Les alertes
ne créent plus de conteneur vide si aucun rapport n'est invalidé ; la
véritable alerte rouge reste inchangée. Les QR codes et codes-barres ne
sont pas visibles dans le PDF de recette 74. Leurs sources HTML sont des
conteneurs destinés au JavaScript ; la génération graphique compatible
avec le moteur PDF et sa lecture doivent être qualifiées séparément.

## Code-barres PDF — lot indépendant

Recette 75 réussie : six PDF, coordonnées fictives du laboratoire et
pagination. Le conteneur JavaScript Code 128 est remplacé, dans le seul
gabarit Trimeta, par une image SVG autonome générée côté serveur.
L'identifiant natif de l'échantillon est encodé en Code 128-B, avec
checksum modulo 103, zones blanches de dix modules et module de 0,25 mm.
La taille est bornée à 24 caractères ASCII imprimables afin de conserver
la lisibilité dans l'espace du rapport. Les identifiants hors périmètre
restent lisibles dans la synthèse sans code-barres trompeur. Les six PDF
seront rasterisés à 300 dpi et décodés indépendamment avec ZBar, en
comparant l'identifiant décodé à celui du document. Aucun ajout de
bibliothèque dans l'instance Python 2.7. Le QR code reste indépendant.
Qualification réelle à exécuter avant toute mise en production.

## QR code — lot suivant

Recette 76 réussie : six codes Code 128 décodés. Le QR code natif du
COA Trimeta devient une image vectorielle générée sans JavaScript,
avec qrcode 6.1 (BSD, Python 2.7), dépendance déclarée et épinglée.
La recette utilise l'archive PyPI contrôlée par SHA-256, disponible
hors réseau dans le conteneur isolé. Seule l'URL HTTP(S) native de
l'échantillon est encodée, sans identifiant secret, paramètre, jeton,
ou requête externe. Taille limitée à 256 octets ; une URL hors
périmètre n'est pas encodée. Le QR ne confère aucun droit de lecture.
Les six PDF doivent être décodés avec ZBar à 300 dpi, et les valeurs
comparées aux URL natives conservées dans des fichiers temporaires
non publiés. La mise en production exige le buildout avec la nouvelle
dépendance et la vérification du domaine HTTPS réel. Aucun changement
sur les PDF historiques ni les autorisations. Qualification en attente.

## Correction de qualification 77

La génération des six PDF et le contrôle SHA-256 de qrcode ont réussi.
Le premier Code 128 a été décodé mais la lecture de son fichier de référence
URL a échoué : umask 077 dans le conteneur, UID différent du runner.
Le fichier synthétique .url reçoit maintenant le même mode 0644 que le PDF.
Il reste exclu de la liste explicite des artefacts. Aucune permission de
l’application ou des données réelles n’est modifiée. Le décodage QR réel
reste à qualifier ; la recette 77 n’est pas déclarée réussie.

## Recette 78 et numéro de commande client

Les six PDF synthétiques FR/EN de la recette 78 ont chacun deux pages.
ZBar a lu le Code 128 et le QR de chaque document à 300 dpi. La cible
correspond à l’URL native de l’échantillon dans la recette isolée.
Le domaine HTTPS réel et la lecture sur téléphone restent à vérifier.

Pour J6–J16, la ligne « Commande client (PO) » / « Purchase order (PO) »
lit ClientOrderNumber. Sans valeur, elle affiche un tiret long, même si
un contrat ou un bon d’entrée existe. Le jeu de recette distingue une
commande renseignée sur QAT-0001 et une commande absente sur QAT-0002.

L’empreinte v4 inclut cette référence. Une décision v3 nécessite une
nouvelle revue des métadonnées avant génération ou envoi. Aucun historique
n’est converti automatiquement. La recette contrôle le refus après
modification, puis la réapprobation après publication et le retour à la
valeur initiale sans réactivation des anciennes pièces jointes.
