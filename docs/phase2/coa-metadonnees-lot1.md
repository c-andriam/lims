# COA — intégrité des métadonnées, lot 1

Le graphe scientifique D16 reste inchangé. Une empreinte SHA-256 séparée
(schema trimeta-coa-metadata-v1) couvre les champs directs énumérés dans
coa/metadata.py, la référence brute du signataire désigné, les UID et
titres du client et du type d'échantillon. L'approbation HTTP lie la
valeur au moment de la préparation du formulaire et la valeur courante
au POST. Le rendu et l'enregistrement des rapports définitifs, puis
la préparation des pièces jointes, vérifient cette empreinte.
Les PDF historiques restent lisibles selon les contrôles existants.

Limites : ce lot ne couvre pas toute la configuration de rendu, les noms
et signatures des contacts, les spécifications, les intitulés de méthode,
les ressources du laboratoire, les remarques natives et les données
dynamiques de publication. La dérive bloque la génération et transmission
mais ne modifie pas le graphe D16 ni le workflow natif.
Une approbation antérieure sans empreinte ou un ancien rapport sans preuve
metadata est refusé pour nouvelle génération/transmission. Aucune
rétro-attribution de preuve. Une stratégie de migration et de correction/
réapprobation métier doit être approuvée avant déploiement ; aucune
migration automatique.

Tests natifs ajoutés : dérive avant approbation, génération et transmission,
avec rollback. Qualification CI à confirmer. Aucun envoi réel.
