# Notifications — lot 2 : file persistante de simulation

La file est explicitement limitée au mode simulation. Aucun appel SMTP,
point d'entrée HTTP d'écriture ou planificateur n'est installé. Le
registre ZODB associe une clé d'alerte journalière à un identifiant de
route opaque (pas d'adresse). Aucun nom, URL ou contenu métier détaillé
n'est copié. Une même alerte et route ne créent qu'une entrée.

États : queued, in_flight, failed_before_send, uncertain,
simulated_success. Le jeton de tentative est unique et la révision
globale sérialise les écritures. Un échec certain avant envoi peut
être repris explicitement avec une nouvelle tentative dans une limite
fournie par l'appelant. Un résultat indéterminé ou une interruption
n'est jamais remis en file automatiquement. Le journal conserve les
états avant/après et l'acteur. Il ne constitue pas une preuve
cryptographique ni une preuve de livraison. Les opérations doivent
être encadrées par une transaction; le futur worker devra committer
la réservation avant tout appel externe et traiter les interruptions.

La recette crée une chaîne fictive échec/reprise/succès simulé,
vérifie sa restauration et tente deux réservations concurrentes
sur deux connexions ZODB isolées. Tests purs ajoutés. Aucun résultat
de CI pour ce lot n'est acquis avant exécution. Les destinataires,
les règles d'envoi, la reprise manuelle, le transport SMTP de test
et la planification restent à définir/qualifier. Aucun envoi réel.
