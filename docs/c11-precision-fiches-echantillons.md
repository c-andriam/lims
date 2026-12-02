# C11 — Precision des resultats dans les fiches echantillons

## Constat et cause
VR-0001 : 1.1 affiche 1, 0.3 et 0.09 affiches 0, alors que les
feuilles de travail et le tableau de bord montrent les valeurs conservees.
Le core v2.6.0 appelle Analysis.getFormattedResult dans
bika/lims/browser/analyses/view.py. L'extension Trimeta des Work Sheets
remplace deja ce format par le resultat numerique stocke; les tables
table_lab_analyses, table_field_analyses et table_qc_analyses de la fiche
n'etaient pas couvertes. La cause exacte du parametrage natif a zero
decimale n'est pas necessaire pour corriger ce chemin, et reste a confirmer.

## Solution et limites
Memes vues, memes noms et permissions natives, couche Trimeta uniquement.
Appel du traitement natif avant correction de formatted_result. Pas de
lecture du resultat si le core ne l'expose pas. Reutilisation du formateur
existant des WS: aucune conversion float, conservation de zero, signes,
decimales, notation scientifique et operandes de detection. Les choix
et resultats non numeriques gardent le rendu natif. Le champ Result,
les regles de calcul, les valeurs de service, les statuts, les droits,
les alertes et les PDF archives ne sont pas modifies.
Les trois tables sont couvertes; pas de changement de format COA FR/EN,
d'export WS ou du tableau de bord dans ce lot.

## Recette (instance de test, 02/12/2026)
1. Sauvegarde, depot propre; recuperer fix/c11-sample-result-precision,
   basee sur fix/coa-trimeta-dynamic-layout. make test-pure avant redeploiement.
2. make redeploy-addon COMPOSE="docker compose".
   Profil 1013 : si pas deja active, jouer la mise a jour 1012 -> 1013
   pour le COA anglais; C11 ne requiert pas de migration.
3. VR-0001, tableau Analyses : comparer les cinq valeurs HPLC avec WS-002 :
   1.1, 0.3, 0.09, 0.0266666666667, 0.02 (virgule si configuration FR).
   Verifier apres Ctrl+F5 et reconnexion; aucun changement d'etat ni de saisie.
4. VN-0001 : comparer les sept valeurs avec WS-001 et tableau de bord.
   Les COA FR et EN restent arrondis a deux decimales (exceptions de
   securite scientifique documentees); CSV bruts gardent les chiffres stockes.
5. Echantillon de test distinct : zero, petit resultat non nul, limite
   de detection, choix qualitatif, resultat vide, puis soumission et
   verification. Les valeurs doivent rester correctes dans tous les etats.
6. Tester une analyse de terrain et un controle qualite, si disponibles.
   Tester avec un compte autorise et un compte sans ViewResults.
   Aucun resultat ne doit devenir visible a un utilisateur non autorise.
7. Verifier les exports et l'absence de regression sur WS/COA/archives.
   Ne pas modifier des donnees historiques pour effectuer la recette.

Les tests unitaires couvrent le formatage et le garde-fou des droits
avec doublures; le test d'integration verifie le raccordement des vues.
Le rendu reel et les permissions effectives restent a valider sur le serveur.

## Complement : champs numeriques de la fiche (02/12/2026)
L'interface de travail reste en francais; seul le COA est exige en FR et EN.
Presentation decimale FR dans la fiche principale pour ReceptionWeight,
QuantityReceived, QuantityUnderAnalysis, TechSampleWeight, MemberDiscount
et PodLength. Conversion de la virgule au point pour les valeurs valides
avant traitement natif; aucun changement des champs, des calculs ou des
PDF. Les valeurs inhabituelles ne sont pas reformatees et la validation
native reste active. Aucun changement de precision du stockage.
Recette VR-0001 : verifier 450,50 / 4,00 / 90,00 / 45,00 / 0,00, enregistrer
sur l'instance de test, recharger et verifier les valeurs; tester une
saisie avec point et virgule, zero et champ facultatif vide. Les tests
Python purs et scripts/test-numeric-fields.js couvrent les conversions;
le rendu navigateur et la sauvegarde restent a verifier sur SENAITE.
