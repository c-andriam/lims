# COA — rattachement à la décision précise

Le stockage définitif vérifie et conserve le triplet révision scientifique,
empreinte des métadonnées, empreinte canonique de l'approbation courante.
Il contrôle à nouveau ce triplet après génération. La préparation d'une
pièce jointe exige ces trois valeurs et l'intégrité du PDF ; readCurrent
protège également l'objet rapport pendant la transaction.

Cas A → B → A : deux décisions peuvent approuver les mêmes données
descriptives. L'empreinte de la décision comprend son historique
(previous_approval_digest lors d'une réapprobation), son auteur et sa date.
Un retour aux valeurs A après une décision B ne réactive donc pas
les anciens rapports A. Il faut une nouvelle décision puis un nouveau
rapport. Les PDF historiques restent consultables selon leurs preuves
de publication, qui ne sont pas modifiées.

Le test natif prolonge le scénario publié avec retour aux valeurs
initiales, refus de toutes les pièces jointes précédentes, nouvelle
génération et lecture des octets historiques. Aucun commit de ce
scénario, aucun SMTP. Résultats à confirmer.

Un PDF antérieur sans empreinte de décision ne peut être retransmis
par cette voie, même si ses autres empreintes correspondent. Aucune
attribution rétroactive automatique. La politique de reprise et
l'impact sur les opérations existantes doivent être approuvés avant
déploiement. Le système ne détecte pas les modifications transitoires
A → B → A jamais soumises à une nouvelle décision. Le présent contrôle
ne constitue pas une signature numérique ni un journal de toutes
les modifications de métadonnées.
