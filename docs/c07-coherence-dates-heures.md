# C07 — Cohérence des dates et heures (FR 24h / EN AM-PM)

Décision métier du 01/12/2026 :
- FR : JJ/MM/AAAA HH:mm sur 24 heures, exemple 01/12/2026 13:21.
- EN : AAAA-MM-JJ hh:mm AM/PM sur 12 heures, exemple
  2026-12-01 01:21 PM. Midi = 12:00 PM, minuit = 12:00 AM.
- Fuseau du laboratoire Indian/Antananarivo (UTC+03:00 pour les
  dates contemporaines). Le compose existant définit déjà TZ.
- Séparer présentation, sélection et stockage. Aucun horodatage
  existant n'est réécrit; les tris et filtres restent sur les données.

## Périmètre et choix technique

La fonction datetime_policy.format_lab_datetime centralise le rendu.
Pour les instants avec zone, elle convertit vers le fuseau du laboratoire.
Pour les valeurs naïves, elle préserve l'heure murale: ne pas supposer un
décalage non prouvé. Elle ne relit jamais une chaîne localisée ambiguë.
AM/PM est produit explicitement et ne dépend pas de la locale système.

Le COA utilise sa langue sélectionnée, indépendamment de celle du LIMS.
Le tableau de bord et les points natifs SENAITE vérifiés
(dtime.to_localized_time, alias bika.lims.browser.ulocalized_time,
alias du widget Archetypes) utilisent la langue de la requête Trimeta.
Ce raccordement est volontairement limité à la couche navigateur de
l'add-on. Hors couche, langue autre que FR/EN ou valeur non reconnue,
le rendu natif est conservé. Le widget de saisie HTML type=time
garde son fonctionnement natif: son apparence AM/PM ou 24h dépend
du navigateur et de son environnement. Il envoie déjà une valeur HH:mm.
Aucune réécriture du JavaScript de saisie ou du noyau de stockage.

Les écrans et exports passant par ces points d'entrée sont concernés.
D'autres composants natifs peuvent utiliser des chemins indépendants
de localisation (ou des formats propres au navigateur); leur rendu doit
être inventorié en recette. Le patch ne modifie pas les archives.
Aucune migration propre à C07.

## Recette du 02/12/2026

1. Sauvegarde, branche fix/c07-date-time-consistency, make test-pure,
   make redeploy-addon COMPOSE="docker compose". Profil 1013 pour le COA.
2. Comparer VR-0001 : heure de prélèvement dans la fiche, le sélecteur,
   la liste et la valeur enregistrée; déterminer si l'écart 08h/20h
   provient de la saisie, du stockage ou du rendu. Ne pas corriger
   les données historiques sans preuve.
3. Sur un nouvel échantillon fictif, saisir 08:00 AM, 08:00 PM,
   12:00 AM, 12:00 PM, 01:21 PM; sauvegarder, recharger et comparer
   les représentations FR et EN.
4. Contrôler réception, début/fin, vérification, publication et génération.
5. Vérifier les listes, feuilles de travail, tableau de bord, CSV,
   équipements, assurance qualité, historiques, audits et COA FR/EN.
   Vérifier les champs uniquement date et les valeurs absentes.
6. Tester changement de jour (21:23 UTC -> 00:23 le lendemain),
   tris chronologiques et filtres de période, puis archives inchangées.

Les tests unitaires couvrent heures/minutes, minuit, midi, fuseau et
dates absentes; tests de raccordement ajoutés pour SENAITE réel.
La cause historique de l'écart 08h/20h n'est pas confirmée tant que
la donnée source et la saisie ne sont pas observables sur l'instance.
