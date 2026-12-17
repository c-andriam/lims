# Notifications — lot 1 : plan de simulation

Le tableau Rappels et échéances réutilise la collecte existante et ajoute
les prochains audits et les actions en retard, proches, en attente de
vérification ou inefficaces. Les actions des audits clôturés sont exclues.
Les dates d'audit déclarées restent des rappels même après clôture;
aucun rapprochement automatique entre audits successifs.

Le plan est calculé en lecture seule, avec une clé SHA-256 stable par
jour, catégorie, référence, état et date. La fonction pure déduplique
un lot et peut exclure les clés déjà traitées fournies par l'appelant.
La cadence journalière est une hypothèse de simulation, non approuvée.
Aucun registre d'envoi, planificateur, destinataire ou transport SMTP.
Un aperçu n'est jamais considéré comme un envoi effectué.

Les droits existants d'inventaire, d'instrument et d'audit sont respectés.
Tests unitaires et scénario de lecture native, absence de mutation et
déduplication; nouveau contrôle Chromium. Résultats à confirmer.
Avant activation : règles métier, destinataires autorisés, fuseau et
horaires, stockage des tentatives et états d'envoi, verrouillage,
reprise après incident et collecteur SMTP fictif. Aucun envoi réel.
