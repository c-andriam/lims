# C15 — Recherche des rapports d'analyses

Constat DEV/TEST : VR-0001 retourne 3 rapports, TEST-REC-002 et
LOT-TEST-002 aucun. Les colonnes D14 ne sont pas dans l'index natif
arreport_searchable_text.

Indexeur plus specifique IARReport/IReportCatalog, qui appelle directement
la factory native puis ajoute SampleCode et ClientSampleID de l'echantillon
primaire uniquement (meme perimetre que les colonnes). Aucun changement
de la requete de listing, du filtrage de securite ou du contenu PDF.
Une modification de l'echantillon via un evenement natif reindexe le
texte de ses rapports primaires; une ecriture hors evenement necessite
une reindexation. Les rapports multi-echantillons gardent les criteres
natifs, seuls les champs du primaire sont ajoutes.

Upgrade 1014 -> 1015 : reindexation de l'index textuel uniquement.
Sur une installation neuve, post_install fait la meme operation.
Ne pas reinstaller le profil complet pour une mise a niveau.

Recette DEV/TEST : avant migration telecharger les trois PDF existants
et conserver les empreintes SHA-256. make test-pure (420 tests attendus),
redeployer, jouer upgrade 1015, verifier journaux et recherche VR-0001,
TEST-REC-002, LOT-TEST-002, prefixes, minuscules, inexistants; CSV filtre,
compte client-isolation et acces anonymes. Comparer les empreintes des
memes trois rapports apres migration. Tests d'integration sur vraie
instance requis : les tests purs ne prouvent pas le cablage Zope effectif.
Production uniquement apres sauvegarde, restauration testee et validation.
