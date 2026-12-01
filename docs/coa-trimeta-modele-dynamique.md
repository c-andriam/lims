# COA Trimeta — corps dynamique (C02, C03, C08, C10)

## Perimetre

- Le gabarit natif d'en-tete, le bloc client/laboratoire, les QR codes,
  les codes-barres, les pieces jointes, les mentions et le pied de page
  sont conserves. Le nouveau style ne cible que le corps du COA.
- Tableaux sobres, libelles plus larges, retour a la ligne et en-tetes
  de resultats repetables. Les responsables sont presentes par ligne,
  avec leurs signatures lorsqu'elles existent.
- Les sections organoleptiques vides ne sont pas affichees. Les champs
  de synthese manquants restent identifiables. Les rapports provisoires
  comportent une mention explicite ; une mesure vide affiche En attente
  si elle est incluse par le moteur natif.
- Deux decimales pour les mesures ordinaires, avec arrondi decimal
  ROUND_HALF_UP. Les limites de detection, notations scientifiques et
  valeurs non nulles qui seraient arrondies a zero gardent leur precision.
  Aucun changement de valeur stockee, de precision de service ou de CSV.
- L'adresse mail du client est conservee ; celle du publieur reste masquee.
- Aucune migration de schema ni modification des PDF archives.
  La configuration des coordonnees du laboratoire (C09), les regles
  d'autorisation de publication et la verite des dates de publication
  (C13) ne sont pas modifiees dans ce lot.

## Recette

Sur une instance de recette, verifier une sauvegarde avant de changer
de branche. Depuis 2.6.0/ lancer make test-pure, puis redeploy-addon
avec le moteur Compose habituel. Ne pas supprimer les volumes.
Utiliser l'apercu COA-Trimeta sans Email ni publication definitive.

1. VN-0001 : 2,58 / 0,50 / 0,12 / 0,05 / 0,03 / 28,00 / 0,62.
2. VR-0001 : rapport provisoire, PHB 0,03, resultats en attente distincts
   de zero ; champs facultatifs vides et remarques longues.
3. Echantillons avec une seule analyse et de nombreuses analyses :
   sauts de page, en-tetes, absence de chevauchements et de pages
   blanches, signatures multiples et textes longs.
4. Controle des intervalles, unites, symboles, limites de detection,
   resultats qualitatifs, QR code et code-barres.
5. Generation groupee de cinq PDF : codes, lots, contenus et noms
   distincts ; comparaison des anciens PDF archives avant/apres.

Les tests de precision pure et les tests de vue sont ajoutes ou ajustes.
La pagination et la compatibilite du moteur PDF de SENAITE restent
a verifier sur l'instance reelle avant fusion et mise en production.
