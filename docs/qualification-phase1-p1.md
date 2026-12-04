# Qualification des corrections P1 du 4 décembre 2026

Base de comparaison : `c96ad847595b9d79b001a7ef50d37114dc97e78f`. Essais dans une copie de travail distincte sur le serveur Ubuntu. Les volumes de recette, les résultats et les pièces jointes ont été créés pour cette campagne.

| Domaine | Résultat observé | Limite |
|---|---|---|
| A01, A06 — stockage | Refus des faux enregistrements FS21. Restauration sur volume neuf nommé, refus du volume non vide, détection du blob courant manquant et récupération de la sauvegarde de secours dans l’image 2.6.0. | Mesurer le délai sur un volume représentatif et reconstruire le site complet sur un autre hôte. |
| A02 — concurrence | Conflit de verrou sur les commandes publiques, conservation après interruption du processus parent et acquisition imbriquée testées. | Les commandes Docker lancées hors des procédures restent du ressort des habilitations système. |
| A03, A04 — droits | Les calculs du tableau utilisent les analyses lisibles. Les tests de la vue de suggestions vérifient les refus client, anonyme et utilisateur sans droit de réception. | Les identités et permissions sont simulées dans ces tests. Recetter les rôles réellement attribués sur un site synthétique configuré comme la cible. |
| A05 — transport | La configuration Compose est valide et le garde de démarrage refuse une liaison publique simulée. | Vérifier les ports effectifs et le pare-feu pendant la recette réseau. |
| A07 — calcul | La moyenne de 0,08 et 0,09 est présentée sous les formes 0,09 et 0.09 par le formateur COA natif étendu. | Valider la règle métier et signer les PDF effectivement générés. |
| A08 — coffre | Dans un récepteur isolé, la paire saine est promue, acquittée et nettoyée malgré une autre paire invalide. Une unité utilisateur systemd temporaire a confirmé l’exécution de ExecStopPost après échec. | Le nouveau service reste à qualifier sur le serveur de coffre avant activation. |

**Suites exécutées.** 421 tests purs, 41 tests ciblés sous SENAITE 2.6.0/Python 2.7.18, 9 tests du validateur et 8 tests de rétention. Les scripts de robustesse, récupération, verrouillage, reprise des transferts, démarrage et redéploiement ont été exécutés séparément. Les six programmes de test JavaScript ont réussi sous Node 22. Les décomptes par suite peuvent se recouper.

**Observation du cycle déjà en exploitation.** Le 4 décembre, heure de Madagascar, les journaux du serveur source indiquent la fin de la sauvegarde à 02 h 00 min 11 s, le retour HTTPS à 02 h 00 min 59 s, le transfert à 02 h 12 min 40 s et la confirmation distante à 02 h 28 min 16 s pour la même archive. Cette observation porte sur la version antérieure aux correctifs.

**Suivi avant production.** Maintenir ouverts A09–A10 (capacité, fenêtre d’arrêt et croissance des relectures), A11 (couverture d’intégration complète), A12–A13 (bornes numériques et contrat d’échange CSV), A14 (portabilité Windows) et A15 (consolidation des preuves). Suivre également la recette d’import, le rendu des deux PDF, les délais de reprise et la qualification matérielle.
