# COA — intégrité des signatures graphiques (v3)

La preuve des métadonnées couvre désormais le signataire désigné ainsi
que les responsables des départements retournés par getDepartments
(source du modèle Impress). Pour chaque contact : identité, nom complet,
civilité, fonction, département par défaut et empreinte SHA-256 des
octets stockés dans le champ natif Signature. Les départements et leurs
responsables sont associés de manière déterministe. Les références sont
protégées par lecture transactionnelle. La lecture des images n'utilise
aucun réseau, ne journalise aucun octet et limite les données à 8 Mio
par image. Une signature absente reste distincte d'une signature présente.

Le scénario natif ajoute un contact et une image GIF de 1 pixel
entièrement fictifs, modifie l'image après approbation, vérifie la dérive
sans changement du graphe, le refus de génération/transmission et le
rollback. Les signatures des responsables de département sont incluses
dans la collecte, mais un scénario natif avec département et responsable
distincts reste à ajouter. Le rendu des images et des modèles n'est pas
intégralement figé par cette empreinte.

Il s'agit d'une preuve d'intégrité d'image, pas d'une signature
électronique qualifiée ni d'une preuve d'identité cryptographique.
Les approbations v1/v2 doivent passer par la revue explicite ; aucun
backfill. Les PDF historiques restent inchangés et consultables selon
leurs preuves de publication. Aucun changement de production.
Les tests CI restent à confirmer.
