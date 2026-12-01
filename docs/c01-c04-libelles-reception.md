# C01 / C04 — Libellés de réception

## Règle métier
| Champ technique | Français | Anglais |
|---|---|---|
| TechSampleWeight | Poids de l'Échantillontech (g) | Technical Sample Weight (g) |
| Receptionist | Personne ayant réceptionné | Sample received by |

C01 corrige la traduction du message existant. C04 emploie un
message propre au champ de réception pour éviter la confusion
avec d'autres messages du noyau. Le formulaire d'ajout traduit
déjà widget.Label via le mécanisme natif. La fiche principale
traduit explicitement ces deux libellés côté serveur. L'édition
historique conserve ses widgets et traductions natifs.

Les identifiants, types, caractère obligatoire, précision de
poids (2), unités et référence LabContact restent inchangés.
Aucune donnée, permission, archive ni règle de calcul modifiée.
Pas de migration propre à C01/C04.

## Déploiement
Après sauvegarde et récupération de la branche cumulative :
    make i18n
    make test-pure
    make redeploy-addon COMPOSE="docker compose"

La compilation .po -> .mo est indispensable (y compris pour les
titres C05). Les binaires .mo ne sont pas modifiés dans cette
intervention GitHub. Vérifier le profil 1014 et appliquer les
étapes 1013 et 1014 si elles sont encore en attente.

## Contrôles
Vérifications statiques : déclaration du schéma identique sauf
message C04, messages uniques et exacts, traduction explicite
dans la fiche, tests enregistrés, profil inchangé.
Tests automatisés ajoutés pour le schéma et la compilation
gettext des libellés. Leur exécution reste à faire.

Recette 02/12/2026 : formulaire de création, fiche VR-0001,
édition historique, valeurs présentes et champs obligatoires,
sélection d'un LabContact, sauvegarde et relecture sur une fiche
fictive. Vérifier l'affichage FR et EN, les autres titres AQ
et les interfaces/exportations qui exposent ces champs.
Aucun envoi de mail ou publication nécessaire.
