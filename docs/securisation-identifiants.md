# Securisation des identifiants SENAITE

## Architecture

- trimeta.cfg : configuration generale versionnee.
- .private/bootstrap-password : secret local non versionne.
- prepare-bootstrap.py : generation et validation du secret.
- secure-entrypoint.sh : generation du custom.cfg dans le conteneur.
- Secret aleatoire de 256 bits.
- Repertoire prive : permissions 700.
- Fichier prive : permissions 600.

## Initialisation

Depuis le repertoire 2.6.0 :

    make prepare-bootstrap

Un secret existant et conforme est conserve.
Aucune valeur confidentielle ne doit etre affichee.

## Protection des conteneurs

Les anciens conteneurs non conformes sont refuses avant
demarrage, redemarrage historique ou redeploiement.

Le remplacement du conteneur existant doit faire l'objet
d'une maintenance controlee avec sauvegarde et retour arriere.

## Recette du 3 decembre 2026

- 420 tests fonctionnels : OK.
- 6 tests de sauvegarde : OK.
- 5 controles de securite du secret : OK.
- 5 controles des protections : OK.
- 6 controles d'integration Compose : OK.
- Refus du redeploiement historique : OK.

Conservation des trois comptes, des roles, des groupes
et des mots de passe validee sur une base restauree isolee.

Authentifications LabManager et Analyst : OK.

## Reserves

Le remplacement du conteneur actif et le cycle complet
make start / make restart restent a valider.

Les anciens identifiants publics doivent etre renouveles
s'ils sont encore utilises.

La generation du secret initial ne renouvelle pas les
mots de passe des comptes existants.

L'audit specialise des secrets reste a effectuer.

Aucun deploiement en production effectue.

## Audit Gitleaks du 3 decembre 2026

- Version Gitleaks : 8.30.1.
- Historique local : 341 commits analyses.
- Detection historique : 1 jeton CSRF.
- Commit concerne : 3c048ab79532.
- Retrait de 17 fichiers Playwright du suivi Git.
- Protection permanente par .gitignore.
- Revalidation de la version preparee : 0 detection.
- Aucun secret prive local transmis au scanner.

## Risques residuels

- Les anciens identifiants restent dans l'historique Git.
- Les identifiants exposes encore actifs doivent etre renouveles.
- Les anciennes sessions concernees doivent etre invalidees.
- Aucune reecriture de l'historique effectuee.
- Le remplacement du conteneur actif reste a valider.
- Le cycle complet make start / make restart reste a tester.
- La compatibilite Podman reste a verifier.
- Aucun deploiement en production autorise.

## Validation complementaire du 3 decembre 2026

- Migration securisee DEV/TEST effectuee.
- Recette fonctionnelle de repetition : 10/10.
- Recette fonctionnelle DEV/TEST : 8/8.
- make start et make restart valides avec Docker Compose.
- Conservation du volume historique et des comptes testes.
- Aucun compte admin dans la sauvegarde avant migration.
- Secret absent des journaux Docker controles.
- Protection automatique des fichiers sensibles apres Buildout.
- Protection des commandes de redeploiement et test-setup.
- Tests automatises de non-regression : 435/435.

## Incident Docker Compose

Deux anciens conteneurs de test ont ete supprimes lors
de la recreation du service senaite.

Le volume historique et les volumes nommes de restauration
et de repetition sont restes presents.

Ajout d'un controle preventif des identites Compose
avant la migration. Ce controle doit aussi etre utilise
avant toute recreation manuelle.

## Reserves restantes

- Application finale des nouvelles protections a DEV/TEST.
- Invalidation des anciennes sessions non demontree.
- Compatibilite Podman non validee.
- Aucun deploiement en production effectue.

## Cloture technique MP01 - 3 decembre 2026

Version technique validee : 01de288.

- Protection permanente Buildout validee sur DEV/TEST.
- Conteneur, volume historique et secret local conserves.
- Renouvellement des trousseaux _system, _forms et _anon.
- Absence de secret partage confirmee.
- Ancien jeton CSRF de test refuse.
- Nouveau jeton CSRF accepte.
- Ancienne session Alain invalidee.
- Nouvelles connexions Alain et Marie validees.
- Six echantillons conserves.
- Rapports accessibles.
- Recette finale DEV/TEST : 5/5.
- HTTP et HTTPS : 200.
- Tests automatises : 435/435.

### Sauvegarde avant renouvellement

Archive : senaite-data-20261203-085633-526638.tar.gz
Taille : 16 Mo.
Permissions archive et empreinte : 600.
Verification SHA-256 : OK.

### Reserves finales

Les anciennes reserves concernant le deploiement DEV/TEST
et le renouvellement des cles sont levees.

La cause du premier echec de connexion Marie reste indeterminee.
La connexion suivante a ete validee sans changement de mot de passe.

L'historique Git n'a pas ete reecrit.
Les anciens identifiants exposes ne doivent jamais etre reutilises.
La compatibilite Podman reste a valider.
La restauration de cette derniere archive n'a pas ete testee.
La confiance du certificat HTTPS reste a valider.
Aucun deploiement en production effectue.

Statut : MP01 valide techniquement sur DEV/TEST.
