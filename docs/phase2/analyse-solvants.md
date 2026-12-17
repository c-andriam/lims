# Analyse — traçabilité des solvants D26–D32

Huit champs facultatifs complètent les quatre lots existants : date de
fabrication et date de péremption pour éthanol, acétonitrile, eau HPLC,
isopropanol. Les valeurs restent propres à la fiche échantillon ;
pas de synchronisation automatique avec le stock, ni d'inférence
historique. Les numéros de série colonne/lampe et le contrôle de
conformité restent inchangés.

Le validateur commun contrôle les valeurs projetées par opération :
une date renseignée exige un lot ; si les deux dates sont présentes,
péremption >= fabrication. Une date inconnue peut rester vide. Ce
contrôle ne détermine pas la conformité d'un solvant le jour de son
utilisation et ne remplace pas la procédure du laboratoire. Le header
et l'import XLSX utilisent les mêmes règles et les droits existants.
L'import valide toutes les lignes avant écriture. Les autres voies
d'écriture et la correction d'un lot avec dates conservées ne sont pas
encore qualifiées. Aucun historique de changement spécifique, aucune
intégration à l'empreinte D16 dans ce lot.

Tests purs des quatre groupes, tests de présentation (52 champs,
8 sections, 20 lignes génériques), recette XLSX avec péremption
inversée refusée, import des quatre lots et relecture après restauration.
Catalogue PO/MO actualisé. Les règles métier et la couverture de
qualification doivent être confirmées avant toute mise en production.
