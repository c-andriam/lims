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
