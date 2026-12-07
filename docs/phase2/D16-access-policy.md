# D16 - Politique de controle des acces Trimeta

## Principes

- Refus par defaut.
- Principe du moindre privilege.
- Comptes utilisateurs nominatifs.
- Separation des responsabilites.
- Controle des permissions cote serveur.
- Respect du perimetre des donnees.
- Respect des etats du workflow.
- Journalisation des operations sensibles.

## Profils principaux

- Secretaire.
- Analyste.
- Responsable technique.
- Responsable laboratoire.

## Habilitations complementaires

- Administrateur SI.
- Responsable qualite.
- Gestionnaire de stock.
- Publicateur.
- Auditeur.
- Client externe.

## Architecture

Reutiliser les permissions et workflows natifs SENAITE.
Les extensions doivent rester dans l'add-on Trimeta.
Aucune modification directe des sources natives.

## Validation scientifique

- Interdire la validation de ses propres resultats.
- Distinguer validation technique et validation finale.
- Associer l'approbation finale a la version des resultats.
- Invalider l'approbation apres modification des resultats.
- Interdire la publication sans approbation finale valide.
- Justifier et tracer les reouvertures.
- Conserver les anciennes versions des COA.

## Protection des donnees

- Cloisonnement strict des clients externes.
- Controle des lectures, recherches et suggestions.
- Controle des tris, filtres, imports et exports.
- Controle des URL et appels directs.
- Interdiction des suppressions metier non autorisees.
- Controle des habilitations multiples et temporaires.

## Qualification

- Tests positifs et negatifs par profil.
- Tests avec plusieurs clients et utilisateurs.
- Tests de contournement des workflows.
- Tests de concurrence et de revocation.
- Tests de non-regression.
- Contre-audit independant.

## Etat

Politique de conception approuvee.
Implementation et qualification a effectuer.
