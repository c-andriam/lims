# Recette de sauvegarde et restauration - Phase 1

## Reference

- Date : 3 decembre 2026
- Branche : release/trimeta-phase1-rc1
- Version controlee : 8231ecb
- Profil Trimeta : 1015
- Environnement : DEV/TEST

## Resultats de validation

| Reference | Controle | Resultat |
|---|---|---|
| SR01 | Identification du stockage | Conforme |
| SR02 | Mecanisme de sauvegarde | Conforme |
| SR03 | Sauvegarde complete | Conforme |
| SR04 | Integrite SHA-256 | Conforme |
| SR05 | Restauration isolee | Conforme |
| SR06 | Donnees metier | Conforme |
| SR07 | Certificats historiques | Conforme |
| SR08 | Utilisateurs et permissions | Conforme |
| SR09 | Journal d'audit | Conforme |
| SR10 | Documentation et tests finaux | Conforme sur le perimetre teste |

## Preuves techniques

- Archive de sauvegarde : 772 fichiers, environ 16 Mo.
- Volume restaure : environ 78 Mo.
- Verification SHA-256 de l'archive : OK.
- Sauvegarde de secours de la cible : OK.
- Comparaison des fichiers restaures avec l'archive : OK.
- Demarrage de l'instance restauree : HTTP 200.
- Instance DEV/TEST d'origine restee disponible
  pendant la restauration isolee.

## Preuves fonctionnelles

- Six echantillons retrouves.
- Cinq echantillons publies.
- Deux clients retrouves.
- Trois feuilles de travail et 35 analyses recensees.
- Contenu detaille de 28 analyses controle.
- Tableau de bord fonctionnel.
- 26 rapports historiques retrouves.
- Quatre recherches par code et lot conformes.
- Trois PDF historiques identiques avant et apres restauration.
- 29 evenements d'audit conserves.
- Export CSV du journal d'audit identique.
- Authentification LabManager, Analyst et Client fonctionnelle.
- Isolation des clients conforme.
- Protection de cinq ressources contre les acces anonymes.

## Tests automatises

- Tests Python : 420/420.
- Tests de sauvegarde : 6/6.
- Total : 426/426.

## Reserves et limites

- Regle de publication avec controles NOK a confirmer
  avec le laboratoire avant production.
- Requetes directes d'ecriture non testees separement.
- Contenu detaille de WS-001 non reteste individuellement.
- Tous les filtres du tableau de bord non retestes.
- Integrite du troisieme PDF avant la correction C15
  non demontree faute d'exemplaire de reference.
- Version initiale du journal vide dans le CSV et
  changements au format HTML : comportement preexistant.
- Sauvegardes a externaliser et permissions a renforcer.
- Reconstruction complete depuis les sources a verifier.
- Les fichiers de donnees deja presents dans l'historique
  Git ne sont pas purges par leur retrait du suivi.

## Conclusion

Aucune perte de donnees ni regression de securite
constatee dans le perimetre controle.

La recette de sauvegarde et de restauration est validee
sur l'environnement DEV/TEST, avec les limites documentees.

Cette validation ne constitue pas une autorisation
de deploiement en production.
