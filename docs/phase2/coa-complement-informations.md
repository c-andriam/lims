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
