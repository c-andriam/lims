# D16 — Requalification du 15 décembre 2026

## Périmètre et traçabilité

Le commit 2e0c0d2 conserve le travail du 11 décembre sur les remplacements
scientifiques. Les scripts sont des sources de qualification. Leur présence
ne prouve pas leur réussite. Les trois fichiers JSON produits localement
restent sur le serveur et ne doivent pas être utilisés comme preuves de
publication de COA ni comme entrées universelles de recette.

L'ancien manifeste local (SHA-256
`5ae3d1d5221367ac550d96deb7ae5e70c61d684bf2e234f9a40fd5faf3572344`)
a été sauvegardé séparément. Il référençait 38 scripts et trois sorties JSON.
L'empreinte de d16-c08-http-preview-integrated.py correspond à la version
1512718. Le changement a84eade crée des échantillons synthétiques neufs et
vérifie la version des verrous. Son empreinte correspond au script actuel.
Les 48 autres scripts manquaient dans la liste.

Depuis 2.6.0, exécuter `sh scripts/check-d16-manifest.sh`. Le manifeste
couvre les 86 scripts Python du répertoire, sans les sorties de tests.
Le contrôle échoue si une source est modifiée, ajoutée ou absente. Après
revue d'un changement volontaire, régénérer depuis scripts/qualification/d16
avec `export LC_ALL=C` puis `sha256sum -- *.py > SHA256SUMS` et examiner
le diff. Cette vérification de cohérence exige une référence Git fiable.

## Résultats initiaux

- 38e1384, intégration Phase 2, 590 tests purs et sept suites JavaScript
  réussis avec Node 22. Le conteneur de test était isolé du réseau.
- 2e0c0d2, D16, 616 tests purs réussis sur les sources préservées.
- Le parcours natif, la validation indépendante des rôles, les PDF, la
  restauration et le déploiement restent à qualifier séparément.

## Vérification technique native

Sur senaite-d16-qualification sans réseau, bin/instance run avec le paquet
Trimeta dans PYTHONPATH, d16-c08-native-ajax-verify.py reproduisait un état
verified sans événement scientifique. Les abonnés DCWorkflow contrôlent
désormais l'autorisation avant la transition et écrivent la décision après
succès. Une erreur d'écriture interdit la validation de la transaction.

Le scénario synthétique sur feuille de travail a produit un seul événement
pour le bon vérificateur, la bonne analyse et la révision attendue. Résultat,
empreinte et second échantillon préservés. Transaction annulée en fin de test.
La persistance après redémarrage, les vérifications multiples et les conflits
concurrents ne sont pas établis par ce test.

## Approbation finale explicite

Le formulaire de l'en-tête propose une décision sur la révision courante
à l'utilisateur autorisé. Le serveur recalcule les droits et compare UID,
révision et empreinte avant de consigner l'approbation. Aucune publication
ni migration d'anciennes décisions ne découle de cette action.

Le scénario d16-c08-native-ajax-verify.py exécute dans la même transaction
synthétique la soumission, la vérification puis l'appel à la vue Plone
par un LabManager distinct. Refus vérifiés pour le vérificateur, GET,
absence de jeton, révision obsolète et seconde approbation. Le formulaire
accepte un jeton Plone valide. Le garde du Publisher reconnaît ensuite la
révision approuvée. état final verified, sans envoi. Annulation en fin de test.

Compilation TAL réussie dans le conteneur SENAITE. Les 616 tests purs et
huit scripts JavaScript sous Node 22 sont passés. Restent à vérifier le
rendu en navigateur, les transactions distinctes, les révocations, les
révisions avec remplacement et la chaîne de diffusion de chaque PDF.
Aucune décision sur le statut d'un rapport historique n'a été créée.

## Persistance et concurrence du registre

Dans senaite-d16-qualification sans réseau, exécuter
scripts/test-scientific-ledger-zodb.py avec parts/instance/bin/interpreter
et le paquet Trimeta dans PYTHONPATH. Les 14 tests passent. Deux connexions
indépendantes simulent des écritures concurrentes. Deux approbateurs ne
peuvent pas écraser la décision gagnante. Une approbation et une révision
simultanées produisent un conflit dans les deux ordres de validation.
Une nouvelle révision après relecture conserve la décision antérieure.

Un FileStorage temporaire synthétique, fermé puis rouvert deux fois,
conserve les deux preuves techniques et scientifiques. Elles cessent
d'être courantes après révision. Ces essais du registre emploient des
identités simulées. Ils ne démontrent ni reprise après panne électrique
ni comportement de deux navigateurs concurrents.

## Transitions natives de publication

Sur le site synthétique sans réseau, d16-c08-native-ajax-verify.py a
confirmé le refus de publish avant approbation finale. Pour publish et
republish, le changement temporaire du résultat de 12.5 à 99.7 entraîne
un refus sans changement d'état ni du registre. Après retour au point de
sauvegarde, la version approuvée passe les deux transitions natives.
La décision et le registre du deuxième échantillon sont préservés.
Transaction annulée à la fin du scénario. Ce contrôle du workflow ne
certifie pas le contenu, la diffusion, ni la remise d'un PDF particulier.

## Preuves par PDF et contenu vide

La suite test_coa_delivery exécutée avec l'interpréteur SENAITE sur des
objets synthétiques et une ZODB en mémoire passe de 11 à 13 tests.
Avant correction, require_current_attachment acceptait un fichier de zéro
octet avec une empreinte correspondante. Le test échouait sur l'absence
de refus. Le stockage et le contrôle avant envoi refusent désormais un
PDF vide. Le contrôle de lecture externe refuse les rapports sans preuve
de publication, les octets substitués et le client différent. La version
publiée correspondante reste lisible. Résultat final 13/13.

Les rôles et permissions de lecture sont simulés dans cette suite. Aucun
message SMTP envoyé. Pas de validation structurelle du PDF, de test
navigateur ni de preuve de remise à un destinataire dans ce lot.

## Phase 2 — Contre-analyses sur feuille de travail

Après intégration de f9f9cb8, le scénario étendu
d16-c08-scientific-replacement-final.py a reproduit le rejet de deux
décisions valides, après retract et après retest. La publication recalculait
une empreinte V3 alors que la révision de remplacement était liée aux
relations réciproques V4. Les trois lecteurs partagent désormais le même
choix de schéma, sans réécriture de données ni conversion des décisions.

Dans senaite-d16-qualification, les deux parcours synthétiques passent.
Le vérificateur valide la nouvelle analyse. Le responsable qui a demandé
son remplacement ne peut pas l'approuver. Un autre responsable approuve.
Le garde de publication accepte la révision exacte et refuse un changement
du résultat historique ou actif. Le scénario sans remplacement conserve
les refus après dérive et les transitions publish et republish. Transactions
annulées après les tests. Un avertissement natif de position en feuille
de travail a été observé durant le scénario initial et reste à examiner.

Limites : pas de diffusion de PDF ni de validation du rendu. Le test avec
remplacement s'arrête au garde de publication. Les remplacements successifs,
analyses calculées et reprises complètes d'échantillon restent refusés.

## Assurance qualité à la réception

Le scénario d16-c08-native-ajax-verify.py a contrôlé deux échantillons
fictifs dans senaite-d16-qualification, avec les modules de sécurité et
d'assurance qualité identiques à ceux de l'intégration à e13c924.
Les 41 champs existent et sont facultatifs. Le blanc HPLC, les solvants
et huit contrôles d'instruments acceptent chacun OK puis NOK. Le deuxième
échantillon et les registres restent inchangés. Le retour au point de
sauvegarde rétablit les contrôles vides. Vérification, approbation et
transitions de publication repassent ensuite sur des données synthétiques.

Ces essais exercent les accesseurs des champs à la réception. Ils ne
définissent pas le traitement scientifique d'un NOK, les dérogations,
les droits d'édition ultérieurs ou le workflow des objets de référence
et duplicatas. Les règles applicables restent à confirmer avec le laboratoire.

## Décision métier sur les NOK

Le 15 décembre 2026, le laboratoire a retenu une alerte sans modification
des règles d'approbation. Le bandeau bilingue de la fiche récapitule
uniquement les NOK visibles, au chargement de la fiche. Les champs masqués
ne sont ni lus ni comptés. Le test de présentation vérifie les états
OK, NOK et vide ainsi que les exclusions. Compilation du gabarit TAL
réussie dans SENAITE 2.6.0. Rendu navigateur à vérifier.
