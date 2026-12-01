# COA Trimeta — français et anglais

Sur l'écran de génération, choisir le gabarit :
- COA-Trimeta : français (gabarit historique, choix par défaut inchangé).
- COA-Trimeta-EN : anglais.

Les deux gabarits appellent le même corps de rapport. Les libellés fixes, les
sept analyses Trimeta, les catégories et les valeurs de référence connues
sont traduits, avec virgule FR et point EN. Les dates FR sont JJ/MM/AAAA,
les dates EN AAAA-MM-JJ, les heures ne changent pas. Les noms propres,
identifiants, valeurs mesurées et archives restent inchangés. La terminologie
PHB est conservée, à préciser avec le laboratoire si son nom chimique
officiel doit être développé. Les remarques libres, méthodes non référencées
et textes personnalisés restent dans leur langue de saisie, à traduire et
valider par le laboratoire si nécessaire.

Après sauvegarde et récupération de la branche :
1. make test-pure
2. make redeploy-addon COMPOSE="docker compose"
3. portal_setup/manage_upgrades : profil senaite.trimeta.samplefields,
   étape 1012 vers 1013 (enregistre le gabarit EN, sans migration de données).
4. Ouvrir un nouvel aperçu VN-0001, choisir COA-Trimeta puis COA-Trimeta-EN.
5. Comparer les deux PDF : en-tête, cinq icônes, sept valeurs, unités,
   références, QR et code-barres, pagination, mentions et responsables.
6. Vérifier le provisoire, les résultats absents et les exports groupés.
   Ne pas envoyer d'e-mail ni publier un rapport de recette.

La recette du rendu réel reste indispensable avant fusion. C09 (coordonnées
officielles du laboratoire) et C13 (date réelle de publication) restent à
traiter séparément. Aucun PDF archivé n'est régénéré par cette mise à jour.
