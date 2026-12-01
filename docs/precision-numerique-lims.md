# Politique de precision commune Trimeta — 01/12/2026

Decision metier : les resultats numeriques presentes ont deux decimales,
arrondies au plus proche (demi-unite loin de zero, Decimal ROUND_HALF_UP).
Cette decision remplace la presentation brute de C11 et l'exception des
petites mesures non nulles de la premiere version du COA.
Exemples : 1.1 -> 1.10 ; 0.0266666666667 -> 0.03 ;
2.57777777778 -> 2.58 ; 1.005 -> 1.01 ; 0.004 -> 0.00.
Les valeurs stockees, mesures saisies, calculs, seuils et tris/filtres ne
sont pas arrondis. Une valeur non nulle peut donc s'afficher a 0.00.
Les limites de detection sont des bornes, pas des mesures : ne pas
changer leur valeur par arrondi. Les textes, identifiants, dates et
comptages ne sont pas transformes. Les champs manuels editables gardent
la precision saisie afin de ne pas la perdre lors d'une sauvegarde.

Le formateur commun result_precision.format_measure est utilise par les
trois tables de fiche echantillon, les WS classique/transposee, les
impressions WS, le tableau de bord (resultats et poids), les moyennes
dans le formulaire de repetitions et le COA FR/EN. Les exports natifs
de ces listings consomment formatted_result/formatted_value ou les
cellules du tableau de bord; les exports usuels affichent donc la meme
precision pour les resultats. Excel peut masquer les zeros terminaux
d'un CSV lors de son ouverture, car CSV ne porte pas de format de cellule.
Les PDF historiques ne sont pas regeneres. Les futurs gabarits Excel
devront utiliser un format numerique a deux decimales.

Le composant natif CalculatedField affiche Result plutot que
formatted_result. Pour un resultat numerique calcule, le DTO final
de listing utilise donc la valeur formatee pour ce champ desactive;
les valeurs manuelles editables restent brutes et les droits natifs
restent applicables. Aucun setter de resultat n'est ajoute.

Recette 02/12 : comparer VR-0001, WS-002 et le tableau de bord :
1.10 / 0.30 / 0.09 / 0.03 / 0.02. VN-0001 : 2.58 / 0.50 /
0.12 / 0.05 / 0.03 / 28.00 / 0.62. Tester avant et apres soumission,
verification, recalcul, export classique/transpose et COA FR/EN.
Verifier que les mesures originales restent identiques et qu'une
saisie a plus de deux decimales n'est pas alteree. Tester les cas
limites, les droits, les archives, les tris et filtres. Les autres
interfaces natives et champs de saisie devront etre inventories
lors de la recette globale; ce lot ne modifie pas le noyau SENAITE.
