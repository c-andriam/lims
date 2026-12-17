# COA — qualification de la réapprobation après publication

Deux transactions indépendantes sur MappingStorage préparent une
nouvelle décision à partir de la même approbation antérieure. Dans
les deux ordres de commit, un seul ajout doit être validé ; le
second commit doit lever ConflictError. Après relecture, une demande
périmée est refusée et la décision historique reste inchangée.
Le test porte sur la persistance du ledger, pas sur la charge HTTP.

Le readback natif simule également une correction de désignation
sur un échantillon publié : refus de l'ancien attachement et de la
réémission avant revue, accès historique maintenu, décision append-only,
nouvelle génération autorisée, ancien attachement toujours refusé,
nouveau PDF inaccessible au client avant publication sélective.
Le scénario est annulé intégralement sans commit de publication ni SMTP.
La qualification initiale de la publication sélective est distincte.

Les deux tests sont ajoutés sans modification du code métier. Résultats
CI à confirmer. Le contrôle d'attachement porte sur le digest des
métadonnées et la révision scientifique, pas encore sur l'identifiant
de la décision de revue : un retour ultérieur à des valeurs identiques
nécessite une politique explicite. Pas de migration de production.
