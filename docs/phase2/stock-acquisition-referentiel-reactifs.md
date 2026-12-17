# Stock — dates d'acquisition et base de traçabilité extensible

N8 : date d'acquisition facultative sur les fiches stock, sans inférence
pour les anciens articles. Date de fabrication facultative pour les
consommables (support de la traçabilité D26–D29), en plus de la
péremption existante. Validation commune du format ISO et de l'ordre
fabrication/acquisition et fabrication/péremption lorsque renseignées.
La règle ne présume pas de la date réelle d'utilisation. Les champs
absents dans une requête de mise à jour conservent leurs valeurs ;
une chaîne vide explicite les efface. Les écritures restent soumises
aux droits existants, avec journal avant/après et révision.

Le catalogue stock accepte déjà des catégories, désignations et lots
supplémentaires sans code ni redéploiement. Le noyau reagent_evidence
extrait une copie détachée d'un lot de consommable depuis un événement
de stock, quelle que soit sa catégorie, avec code article et numéro
de révision. Test d'un cinquième réactif fictif (méthanol) et d'une
correction ultérieure sans changement de la preuve antérieure.
Ce helper n'est pas une nouvelle base de stock, n'effectue pas de
mouvement et ne prouve pas l'utilisation réelle du réactif. Le futur
appelant doit résoudre l'événement depuis le journal serveur, contrôler
les droits et la validité du lot, puis enregistrer la référence et
la preuve dans la fiche d'analyse. Aucun endpoint ni migration dans
ce lot. Les quatre champs existants restent compatibles.

La recette HTTP des dates de stock et de la future association
échantillon/lot reste à faire ; les tests purs et la CI doivent passer.
Les dates d'acquisition ne sont pas automatiquement synchronisées avec
l'installation des instruments natifs. Aucune donnée réelle modifiée.

## Compatibilité des anciennes fiches en consultation

La recette 67 a réussi. La revue du rendu a néanmoins identifié un accès
par clé obligatoire aux deux dates ajoutées après la création de certaines
fiches historiques. La projection d'affichage complète ces clés par des
chaînes vides uniquement dans sa copie locale. Aucune date n'est inventée,
aucune migration ni écriture sur les fiches historiques. Un test natif
vérifie les deux familles d'articles sans ces clés, sans mutation de la
fiche. La qualification du correctif reste à exécuter.
