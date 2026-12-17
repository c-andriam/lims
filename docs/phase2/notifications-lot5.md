# Notifications — lot 5 : politique de planification

Configuration pure, strictement validée, désactivée par défaut.
Seule la route fictive qa_sink est acceptée; aucune adresse réelle,
aucun SMTP de production. Les catégories sélectionnées sont intersectées
avec celles autorisées par l'appelant de confiance. Ce module ne décide
pas des permissions d'un utilisateur ou d'un destinataire réel.

Hypothèses de recette modifiables : 08 h 00 heure Madagascar (UTC+3),
du lundi au vendredi, fenêtre de 15 minutes, horizon 30 jours,
maximum de trois tentatives. Aucune catégorie activée par défaut.
L'horloge UTC est fournie explicitement. Aucun rattrapage après la
fenêtre et aucune traversée de minuit. Le plan n'écrit rien, ne
contient ni nom, ni adresse, ni URL; les clés existantes sont exclues.
L'horizon est un paramètre validé destiné à la couche de collecte;
le plan ne recalcule pas les échéances des lignes déjà collectées.

Tests de désactivation, validation stricte, bornes horaires, changement
de date locale, sélection de catégories, exclusion des doublons.
Le planificateur système, la persistance et l'administration de la
configuration, le raccordement au worker et les destinataires réels
restent à traiter. Aucune activation ou envoi de production.
