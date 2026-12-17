# Correctifs de qualification — département et extraction

La recette 49 a échoué sur Synthetic department not resolved : le
département de la catégorie ne suffit pas à remplir le champ Department
de l'analyse, hérité d'AbstractBaseAnalysis. La fixture renseigne
également le champ du service, avant création des échantillons, et
contrôle la propagation native vers l'analyse et getDepartments.
Aucune permission ni donnée réelle n'est modifiée.

La non-régression navigateur 51 a échoué sur la correspondance PO/MO.
Le catalogue français est recompilé avec ses trois nouvelles chaînes,
sans suppression de message ni désactivation du test de traduction.
Le contrôle readback fin sans début fournit explicitement une date
de début absente afin de tester aussi la fiche où l'import a réussi.

Résultats de la nouvelle recette à confirmer. La saisie individuelle
HTTP reste à qualifier ; aucune mise en production.
