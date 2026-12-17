# Audit — concurrence des écritures

Qualification native ajoutée sur une ZODB MappingStorage dédiée, avec deux
connexions et gestionnaires de transactions indépendants. Trois scénarios,
chacun exécuté dans les deux ordres de commit :

- clôture contre modification d'une action déjà vérifiée efficace ;
- clôture contre ajout d'une action supplémentaire ;
- clôture sans écart ni action contre création de la toute première action
  (registre correctif absent lors de la lecture initiale).

Les deux opérations sont préparées avant le premier commit. Le second
commit doit lever ConflictError. Le test recharge les données et contrôle
les révisions, le journal, la décision de clôture ou l'action modifiée.
Une nouvelle tentative doit refuser une écriture sur audit clôturé ou
une clôture fondée sur une ancienne révision ou une action non terminée.
Le compteur commun action_epoch constitue la barrière déjà introduite
dans le lot de clôture. Aucun changement de code métier ni de permissions.

Les tests sont branchés sur le readback natif Python 2.7 de la recette.
Ils ne touchent ni aux données du site ni à la production. Ce lot ne
constitue pas un test de charge ni une qualification de concurrence
HTTP multi-processus. Résultats CI à confirmer.
