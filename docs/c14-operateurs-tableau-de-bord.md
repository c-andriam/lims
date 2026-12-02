# C14 — Operateurs manquants du tableau de bord (02/12/2026)

Constat sur TEST-REC-003/004/005 : les analyses TH/AW ont un contact labo
affecte mais les champs AQ operateur sont vides. Le tableau de bord lisait
uniquement les metadonnees AQ.

Priorite aux operateurs AQ renseignes. Pour les cellules vides, lire
AssignedLabAnalyst des analyses portant les resultats affiches, avec les
memes mots-cles et la meme priorite de reprises. Ne pas attribuer un
resultat conflictuel ou une analyse invalidee/retiree. Plusieurs contacts
distincts : noms tries, separes par un point-virgule. Sans resultat
attribuable ni contact lisible, conserver la cellule vide. Aucun repli
sur le compte de saisie ou l'analyste natif de la feuille.

Une seule requete groupee au catalogue pour les resultats de la page;
lecture d'objets uniquement pour les candidats dont l'operateur AQ manque,
avec controles View, ViewResults et permission du champ. Le chemin commun
folderitems alimente aussi le CSV. Pas de migration ni reindexation,
aucune ecriture de donnees, aucune modification des COA.

Recette : make test-pure, redeploiement, Ctrl+F5 sur trimeta-dashboard.
Verifier Paul RANDRIA dans les colonnes TH/AW de REC-003/004/005;
REC-001/002 inchanges, 35 resultats conserves. Export CSV et comparaison.
Tester les droits, les conflits/reprises, les contacts multiples et
mesurer les performances sur une page representative avant reception.
