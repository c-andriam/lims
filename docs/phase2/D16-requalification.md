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

## Approbation finale explicite

Le formulaire de l'en-t?te propose une d?cision sur la r?vision courante
? l'utilisateur autoris?. Le serveur recalcule les droits et compare UID,
r?vision et empreinte avant de consigner l'approbation. Aucune publication
ni migration d'anciennes d?cisions ne d?coule de cette action.

Le sc?nario d16-c08-native-ajax-verify.py ex?cute dans la m?me transaction
synth?tique la soumission, la v?rification puis l'appel ? la vue Plone
par un LabManager distinct. Refus v?rifi?s pour le v?rificateur, GET,
absence de jeton, r?vision obsol?te et seconde approbation. Le formulaire
accepte un jeton Plone valide. Le garde du Publisher reconna?t ensuite la
r?vision approuv?e. ?tat final verified, sans envoi. Annulation en fin de test.

Compilation TAL r?ussie dans le conteneur SENAITE. Les 616 tests purs et
huit scripts JavaScript sous Node 22 sont pass?s. Restent ? v?rifier le
rendu en navigateur, les transactions distinctes, les r?vocations, les
r?visions avec remplacement et la cha?ne de diffusion de chaque PDF.
Aucune d?cision sur le statut d'un rapport historique n'a ?t? cr??e.

## Persistance et concurrence du registre

Dans senaite-d16-qualification sans r?seau, ex?cuter
scripts/test-scientific-ledger-zodb.py avec parts/instance/bin/interpreter
et le paquet Trimeta dans PYTHONPATH. Les 14 tests passent. Deux connexions
ind?pendantes simulent des ?critures concurrentes. Deux approbateurs ne
peuvent pas ?craser la d?cision gagnante. Une approbation et une r?vision
simultan?es produisent un conflit dans les deux ordres de validation.
Une nouvelle r?vision apr?s relecture conserve la d?cision ant?rieure.

Un FileStorage temporaire synth?tique, ferm? puis rouvert deux fois,
conserve les deux preuves techniques et scientifiques. Elles cessent
d'?tre courantes apr?s r?vision. Ces essais du registre emploient des
identit?s simul?es. Ils ne d?montrent ni reprise apr?s panne ?lectrique
ni comportement de deux navigateurs concurrents.

## Transitions natives de publication

Sur le site synth?tique sans r?seau, d16-c08-native-ajax-verify.py a
confirm? le refus de publish avant approbation finale. Pour publish et
republish, le changement temporaire du r?sultat de 12.5 ? 99.7 entra?ne
un refus sans changement d'?tat ni du registre. Apr?s retour au point de
sauvegarde, la version approuv?e passe les deux transitions natives.
La d?cision et le registre du deuxi?me ?chantillon sont pr?serv?s.
Transaction annul?e ? la fin du sc?nario. Ce contr?le du workflow ne
certifie pas le contenu, la diffusion, ni la remise d'un PDF particulier.

## Preuves par PDF et contenu vide

La suite test_coa_delivery ex?cut?e avec l'interpr?teur SENAITE sur des
objets synth?tiques et une ZODB en m?moire passe de 11 ? 13 tests.
Avant correction, require_current_attachment acceptait un fichier de z?ro
octet avec une empreinte correspondante. Le test ?chouait sur l'absence
de refus. Le stockage et le contr?le avant envoi refusent d?sormais un
PDF vide. Le contr?le de lecture externe refuse les rapports sans preuve
de publication, les octets substitu?s et le client diff?rent. La version
publi?e correspondante reste lisible. R?sultat final 13/13.

Les r?les et permissions de lecture sont simul?s dans cette suite. Aucun
message SMTP envoy?. Pas de validation structurelle du PDF, de test
navigateur ni de preuve de remise ? un destinataire dans ce lot.

## Phase 2 ? Contre-analyses sur feuille de travail

Apr?s int?gration de f9f9cb8, le sc?nario ?tendu
d16-c08-scientific-replacement-final.py a reproduit le rejet de deux
d?cisions valides, apr?s retract et apr?s retest. La publication recalculait
une empreinte V3 alors que la r?vision de remplacement ?tait li?e aux
relations r?ciproques V4. Les trois lecteurs partagent d?sormais le m?me
choix de sch?ma, sans r??criture de donn?es ni conversion des d?cisions.

Dans senaite-d16-qualification, les deux parcours synth?tiques passent.
Le v?rificateur valide la nouvelle analyse. Le responsable qui a demand?
son remplacement ne peut pas l'approuver. Un autre responsable approuve.
Le garde de publication accepte la r?vision exacte et refuse un changement
du r?sultat historique ou actif. Le sc?nario sans remplacement conserve
les refus apr?s d?rive et les transitions publish et republish. Transactions
annul?es apr?s les tests. Un avertissement natif de position en feuille
de travail a ?t? observ? durant le sc?nario initial et reste ? examiner.

Limites : pas de diffusion de PDF ni de validation du rendu. Le test avec
remplacement s'arr?te au garde de publication. Les remplacements successifs,
analyses calcul?es et reprises compl?tes d'?chantillon restent refus?s.
