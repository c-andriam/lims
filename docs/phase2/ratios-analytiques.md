# Ratios analytiques J32–J36 — préparation du paramétrage natif

Source relue : LOGICIEL LABO - BESOINS ESSENTIELS.xlsx, Feuil1,
J31–K36. J31 cite RAPPORT DGGCRF note 2003-61. Le classeur prescrit :

| Cellule | Rapport |
|---|---|
| J32 | vanilline / PHB |
| J33 | acide vanillique / PHB |
| J34 | acide PHB / PHB |
| J35 | vanilline / acide vanillique |
| J36 | vanilline / acide PHB |

Le classeur ne prescrit pas de règle d'arrondi, de conversion d'unités,
de traitement des limites de détection ou de dénominateur nul.
Il ne fournit pas les mots-clés réels du catalogue SENAITE.

Le générateur externe Python 3 `2.6.0/scripts/ratio_plan.py`
construit un plan JSON en lecture seule. Exemple fictif de mapping :

```json
{"vanilline":"VAN","phb":"PHB","acide_vanillique":"AV","acide_phb":"APHB","J32":"R32","J33":"R33","J34":"R34","J35":"R35","J36":"R36"}
```

Depuis 2.6.0/scripts : `python3 ratio_plan.py mapping.json`.
Le plan contient cinq formules natives à rapprocher des services
existants. Les mots-clés sont fournis explicitement, distincts
et limités à un sous-ensemble ASCII sûr. Il ne crée aucun objet,
ne calcule aucune mesure, ne modifie aucun résultat ni PDF.

Les huit tests purs de ce générateur ont réussi sous Python 3
(`python3 -m unittest -v test_ratio_plan` depuis 2.6.0/scripts).
Ce n'est pas une qualification SENAITE.

## Intégration restante

1. Inventorier les services et calculs existants dans la recette isolée,
   confirmer leur correspondance et leurs unités avec le laboratoire.
2. Valider la politique des valeurs manquantes, censurées, des unités
   incompatibles, de zéro et de précision avant tout calcul publiable.
3. Réutiliser ou créer les services et Calculation natifs après validation,
   sans modifier les définitions historiques ni les approbations.
4. Qualifier dépendances, recalcul, refus des saisies manuelles indues,
   empreinte scientifique, validation et rendu dynamique FR/EN du COA.
5. Ne pas ajouter de calcul parallèle au gabarit PDF.

Aucune activation automatique, aucun changement de production.

## Recette native isolée

Le module coa/ratios.py partage les définitions avec le générateur.
check-ci-readback.py crée dans une transaction annulée les quatre services
sources et les cinq calculs natifs, vérifie les dépendances et le recalcul
SENAITE sur des valeurs exactes. Aucune affectation de mots-clés réels,
aucun résultat publié. Les valeurs limites et les règles de publication
restent tributaires du catalogue et des décisions du laboratoire.
