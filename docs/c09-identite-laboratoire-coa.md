# C09 — Identité officielle du laboratoire dans les COA FR/EN

Source unique : fiche native Laboratory, bika_setup/laboratory.
Configurer le champ Name avec la dénomination officielle à faire
figurer sur le certificat, les adresses postale et physique,
Phone, Fax, EmailAddress et LabURL. Le responsable est le contact
Supervisor existant. Aucun renseignement réel n'est inventé ou écrit
dans la configuration. Le champ Name natif sert de dénomination
officielle; il n'existe pas de champ distinct raison sociale/nom
du laboratoire dans ce lot.

Le COA garde l'en-tête, le logo, les données client, l'accréditation
et le QR code. L'adresse postale figure en priorité dans l'en-tête,
l'adresse physique dans le pied de page, avec repli sur l'autre
adresse si elle est vide. Les adresses distinctes ne sont pas
fusionnées. Les champs vides sont omis, y compris les libellés
téléphone/fax et séparateurs. Un nom générique non configuré est
signalé explicitement dans le bloc laboratoire. Le nom officiel
n'est pas traduit. Les liens web ne sont actifs que pour les URL
HTTP(S) explicites. Le pied de page standard rend les coordonnées
en texte; le pied de page HTML personnalisé du registre Impress,
s'il existe, reste prioritaire et doit être vérifié séparément.
L'email du laboratoire n'est pas celui du compte publieur.
Aucun changement des PDF historiques, des autres gabarits, des
permissions, des résultats, de la publication ou du profil 1014.

## Vérifications
8 tests unitaires exécutés localement avec une doublure de compat,
dont les 16 combinaisons de présence des quatre coordonnées.
Les blobs du module et des tests sont identiques à ceux de GitHub.
En-tête/logo, bloc client, QR/accréditation, pied de page
personnalisé et profil contrôlés statiquement. Rendu TAL, accès à
l'objet Laboratory réel et PDF FR/EN restent à vérifier.

## Recette cumulative — 02/12/2026
1. Sauvegarde et dépôt propre, récupérer fix/c09-laboratory-identity.
2. Depuis 2.6.0 : make i18n, make test-pure.
3. Si tests réussis : make redeploy-addon COMPOSE="docker compose".
4. Appliquer les mises à jour GenericSetup 1012 -> 1013 -> 1014
   si elles n'ont pas déjà été effectuées.
5. Vérifier la fiche laboratoire et faire confirmer les coordonnées
   réelles par le responsable. Enregistrer via les droits natifs.
6. Générer des aperçus VN-0001 FR/EN sans email ni publication :
   vérifier le bloc laboratoire, pied de page, absence de séparateurs
   inutiles, noms officiels, longues adresses, client et QR inchangés.
7. Tester les données partielles et vides sur instance de recette,
   sans remplacer les coordonnées officielles sur la production.
8. Vérifier l'ensemble C01-C13 et les points D1-D14 restés partiels.
   Ne pas fusionner dans main avant validation.
