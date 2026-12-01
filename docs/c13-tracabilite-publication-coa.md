# C13 — Traçabilité de la publication et de la génération COA

## Constat
Le modèle précédent affichait view.timestamp et view.current_user sous
« Date de publication » et « Publié par » pour un rapport non provisoire.
Ces valeurs décrivent la génération du document, pas une publication.

SENAITE Core v2.6.0, browser/workflow/client.py : l'action native
publish_samples lit les UID des échantillons contenus dans les ARReport
sélectionnés, puis effectue publish/republish/prepublish sur les
échantillons. ARReport stocke le PDF, sa date de génération et un
journal des envois par email, mais la publication manuelle native ne
lie pas son événement à une version PDF particulière.

## Correction
- Lire une seule fois l'historique natif de chaque échantillon (du plus
  récent au plus ancien), et en extraire les événements de validation
  et de publication.
- Pour un échantillon actuellement publié, prendre le dernier événement
  publish ou republish du cycle courant. Ne pas retenir prepublish.
  Ne pas reprendre un événement d'un cycle invalidé ou retiré.
- Date et acteur doivent provenir du même événement. Aucun remplacement
  d'une donnée manquante par la date courante, le signataire désigné
  ou l'utilisateur connecté. Un compte supprimé conserve son identifiant
  si ce n'est pas une adresse email.
- Afficher séparément « Dernière publication de l'échantillon »,
  « Échantillon publié par », « Date de génération » et « Généré par ».
  Un échantillon non publié à la génération est explicitement identifié.
  Ne jamais annoncer qu'un fichier particulier a été publié ou transmis
  à partir du seul historique de l'échantillon.
- Modèle commun FR/EN, aucun changement des calculs, arrondis, icônes,
  en-tête, QR codes, permissions, workflow, envoi ou téléchargement.
  Pas de migration de données propre à C13.

## Limite importante / suite D23
Le PDF archivé avant la publication n'est pas réécrit : sa mention
« Non publié à la génération » reste historiquement vraie. Pour consulter
l'état publié dans un PDF, créer un nouvel aperçu après la transition,
sans republier simplement pour obtenir l'aperçu. Le nouveau document
indique la dernière publication de l'échantillon à l'instant du rendu.
Ce n'est pas une preuve de diffusion de cette version PDF. La gestion
de versions et l'association d'une publication/diffusion à un ARReport
précis doivent faire l'objet de D23 et d'une recette de workflow dédiée.
L'heure réelle d'envoi est distincte de la publication et relève du
journal SendLog. Aucun email ne doit être envoyé pendant cette recette.

## Recette prévue le 02/12/2026
1. Sauvegarder, récupérer la branche, exécuter make test-pure puis
   make redeploy-addon COMPOSE="docker compose". Le profil 1013 du COA
   bilingue doit être actif.
2. VN-0001 déjà publié : comparer la date/acteur de publication du
   nouvel aperçu FR/EN avec l'historique natif de l'échantillon.
   Régénérer avec un autre utilisateur autorisé : seuls date et auteur
   de génération changent, sans transition du workflow.
3. Echantillon de recette vérifié mais non publié : créer un aperçu
   puis un rapport archivé sans email. Vérifier la mention non publié.
4. Publier manuellement cet échantillon via la liste de rapports.
   Générer un nouvel aperçu, comparer date/acteur avec la transition.
   Ne pas réécrire l'ancien rapport.
5. Tester une republication autorisée sur un échantillon fictif,
   et vérifier l'événement le plus récent; tester un rapport provisoire.
6. Tester plusieurs échantillons, historiques absents, compte sans nom,
   et vérifier qu'aucune adresse email d'un publieur n'apparaît.
7. Télécharger un ancien PDF avant/après et comparer le SHA-256.
   Tester les exports groupés et les résultats à deux décimales.

Tests unitaires autonomes ajoutés et tests de raccordement étendus.
Le rendu réel et l'historique de la véritable instance restent à valider.
