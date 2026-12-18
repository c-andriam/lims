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

## Paramétrage explicite et contrôles

Dans une transaction de configuration autorisée, configure_ratios(mapping,
services, calculations) reçoit les deux dossiers natifs Analysis Services
et Calculations. Les neuf mots-clés doivent désigner des services actifs
uniques. Les quatre sources doivent porter la même unité explicite. Les
cinq cibles doivent être sans dimension et sans calcul existant. La routine
n’écrase aucun calcul, vérifie les dépendances et annule les cinq associations
en cas d’échec. Elle ne valide pas la transaction et ne s’exécute pas à
l’installation. Vérifier au préalable que les services correspondent à
la bonne méthode, au même échantillon et à la même base d’expression.

Seuls les calculs explicitement associés sont soumis au contrôle des ratios.
Le recalcul reste natif. À la génération définitive, une mesure absente,
non numérique, censurée ou négative, un dénominateur nul, une unité
incompatible, une formule modifiée ou une dépendance incorrecte bloquent
le rapport. Les données d’entrée ne sont pas arrondies par l’extension.
L’affichage conserve la convention existante du LIMS à deux décimales.
Aucune limite de quantification locale ne peut être déduite du classeur.
Les seuils et méthodes doivent provenir du catalogue qualifié.

Références méthodologiques générales
- [Eurachem, aptitude des méthodes analytiques](https://dev.eurachem.org/images/stories/Guides/pdf/MV_guide_2nd_ed_EN.pdf)
- [NIST GLP 9, arrondis](https://www.nist.gov/system/files/documents/2019/05/14/glp-9-rounding-20190506.pdf)

## Contrôle avant livraison

Depuis une instance de recette isolée contenant cette version de l’extension,
fournir le nom du site et le chemin du mapping JSON des neuf services.
Utiliser le lanceur de l’instance qui a accès à sa base de recette.

```sh
TRIMETA_SITE_ID=senaite TRIMETA_RATIO_MAPPING=/chemin/mapping.json \
    bin/instance run /chemin/2.6.0/scripts/check-ratio-catalog.py
```

Le contrôle ne configure rien. Il annule la transaction et affiche uniquement
l’état des cinq cellules quand le catalogue est lisible. Une cible non
configurée, une formule ou une dépendance divergente, une unité incompatible,
un mot-clé absent, inactif ou ambigu font échouer le contrôle. Un succès
ne valide ni les seuils locaux ni l’équivalence métier des méthodes.

Le contrôle de cohérence compare le résultat SENAITE aux mesures sources
sans arrondir les entrées. Il vérifie par multiplication les deux bornes
qui donnent la valeur affichée à deux décimales, avec la convention
ROUND_HALF_UP existante. Pour un ratio positif qui serait affiché à zéro,
la valeur stockée reste visible à sa précision native et les bornes utilisent
son dernier chiffre. Aucun résultat en base n’est réécrit.
