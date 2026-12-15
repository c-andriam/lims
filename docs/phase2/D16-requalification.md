# D16 ? Requalification du 15 d?cembre 2026

## P?rim?tre et tra?abilit?

Le commit 2e0c0d2 conserve le travail du 11 d?cembre sur les remplacements
scientifiques. Les scripts sont des sources de qualification. Leur pr?sence
ne prouve pas leur r?ussite. Les trois fichiers JSON produits localement
restent sur le serveur et ne doivent pas ?tre utilis?s comme preuves de
publication de COA ni comme entr?es universelles de recette.

L'ancien manifeste local (SHA-256
`5ae3d1d5221367ac550d96deb7ae5e70c61d684bf2e234f9a40fd5faf3572344`)
a ?t? sauvegard? s?par?ment. Il r?f?ren?ait 38 scripts et trois sorties JSON.
L'empreinte de d16-c08-http-preview-integrated.py correspond ? la version
1512718. Le changement a84eade cr?e des ?chantillons synth?tiques neufs et
v?rifie la version des verrous. Son empreinte correspond au script actuel.
Les 48 autres scripts manquaient dans la liste.

Depuis 2.6.0, ex?cuter `sh scripts/check-d16-manifest.sh`. Le manifeste
couvre les 86 scripts Python du r?pertoire, sans les sorties de tests.
Le contr?le ?choue si une source est modifi?e, ajout?e ou absente. Apr?s
revue d'un changement volontaire, r?g?n?rer depuis scripts/qualification/d16
avec `export LC_ALL=C` puis `sha256sum -- *.py > SHA256SUMS` et examiner
le diff. Cette v?rification de coh?rence exige une r?f?rence Git fiable.

## R?sultats initiaux

- 38e1384, int?gration Phase 2, 590 tests purs et sept suites JavaScript
  r?ussis avec Node 22. Le conteneur de test ?tait isol? du r?seau.
- 2e0c0d2, D16, 616 tests purs r?ussis sur les sources pr?serv?es.
- Le parcours natif, la validation ind?pendante des r?les, les PDF, la
  restauration et le d?ploiement restent ? qualifier s?par?ment.

## V?rification technique native

Sur senaite-d16-qualification sans r?seau, bin/instance run avec le paquet
Trimeta dans PYTHONPATH, d16-c08-native-ajax-verify.py reproduisait un ?tat
verified sans ?v?nement scientifique. Les abonn?s DCWorkflow contr?lent
d?sormais l'autorisation avant la transition et ?crivent la d?cision apr?s
succ?s. Une erreur d'?criture interdit la validation de la transaction.

Le sc?nario synth?tique sur feuille de travail a produit un seul ?v?nement
pour le bon v?rificateur, la bonne analyse et la r?vision attendue. R?sultat,
empreinte et second ?chantillon pr?serv?s. Transaction annul?e en fin de test.
La persistance apr?s red?marrage, les v?rifications multiples et les conflits
concurrents ne sont pas ?tablis par ce test.
