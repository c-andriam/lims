# COA — intégrité des métadonnées, lot 2

Le schéma d'empreinte passe à trimeta-coa-metadata-v2. Il ajoute
le nom client natif (champ Name, en plus de Title), la référence
de spécification et son titre, l'identité et le titre du signataire
désigné et son JobTitle, ainsi que les références et titres des
méthodes, associées aux UID d'analyses et triées de manière stable.
Les objets référencés lus sont protégés par readCurrent, comme le
graphe D16. Une référence optionnelle renseignée mais non résolue
est refusée. Les informations d'état et de date de publication,
qui changent naturellement, ne sont pas ajoutées à cette empreinte.

Le test natif modifie le nom du client dans son objet indépendant,
vérifie la différence d'empreinte sans différence du graphe scientifique,
puis le refus du stockage et de l'attachement, avec rollback.
Les méthodes et spécifications sont capturées mais leurs scénarios
de dérive dédiés restent à qualifier (fixture représentative requise).

Les signatures binaires, les autres signataires dynamiques, les libellés
de services, les coordonnées, le contexte complet de spécification,
les ressources de rendu et les modèles de rapport ne sont pas tous
couverts. Aucun nouveau visa de conformité global.

Les approbations v1 et sans empreinte ne sont pas requalifiées
implicitement en v2. Elles restent historiques ; leur nouvelle
génération/transmission est refusée tant qu'une procédure métier
de migration et réapprobation n'a pas été qualifiée.
Les PDF publiés restent consultables selon la preuve historique.
Aucun déploiement, aucune migration ou transmission réelle.
