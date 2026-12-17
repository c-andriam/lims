# Métrologie et fiche de vie — analyse de conception

Référence : besoins essentiels du laboratoire, interface matériels N8–N16,
et matrice-besoins-labo.md. Revue des sources natives SENAITE v2.6.0,
le 17 décembre 2026. Cette note ne valide pas une nouvelle règle métier.

## Réutilisation native

| Type | Champs et mécanismes vérifiés dans le code natif |
|---|---|
| Instrument | Manufacturer, Supplier, Model, SerialNo, AssetNumber, Methods, InstrumentLocation, InstallationDate, InstallationCertificate |
| InstrumentCalibration | Instrument, DateIssued, DownFrom, DownTo, Calibrator, Worker, ReportID, Considerations, WorkPerformed, Remarks |
| InstrumentCertification | Instrument, TaskID, Internal, Agency, Date, ExpirationInterval, ValidFrom, ValidTo, Preparator, Validator, Document, Remarks |
| InstrumentValidation | Rapport daté, période d'indisponibilité, travail effectué, intervenant, identifiant de rapport |
| InstrumentMaintenanceTask | Instrument, Type, DownFrom, DownTo, Maintainer, Considerations, WorkPerformed, Remarks, Cost, Closed |

Sources amont : https://github.com/senaite/senaite.core/tree/v2.6.0/src/bika/lims/content
(instrument.py, instrumentcalibration.py, instrumentcertification.py,
instrumentvalidation.py, instrumentmaintenancetask.py).

Instrument expose notamment getLatestValidCalibration,
getLatestValidCertification, getLatestValidValidation,
getCertificateExpireDate et getWeeksToExpire. Le registre stock Trimeta
reste indépendant. Les vues Repair et Preventive existent dans
equipment_history.py et browser/equipment_history.py.

## Écarts et proposition

- Ne pas assimiler InstallationDate à une date d'acquisition.
- Réutiliser la fiche Instrument pour l'identité et les méthodes.
  Étudier un lien stable UID vers le matériel inventorié ; ne pas
  rapprocher automatiquement deux objets par leur seul nom ou numéro.
- Réutiliser InstrumentCalibration pour l'intervention métrologique et
  InstrumentCertification pour le document et sa validité. Les champs
  cible, mesure et conformité structurée ne sont pas présents dans
  le schéma natif d'InstrumentCalibration relu.
- Une extension de schéma dédiée dans l'add-on est préférable à une
  duplication du type. Définir avec le laboratoire les unités, la
  tolérance, les répétitions éventuelles, la règle OK/NOK et les dates
  d'échéance. Une valeur cible seule ne définit pas une tolérance.
  Une donnée absente ne doit jamais produire OK automatiquement.
- Présenter une fiche de vie chronologique en lecture seule à partir
  des événements natifs et des mouvements de stock explicitement liés,
  en conservant les identifiants, dates et sources. Aucun effacement,
  aucune réécriture automatique des historiques.
- Pour les rappels, exploiter les échéances de certificats et les
  seuils de stock existants. Ne pas confondre rappel visible dans le
  LIMS et notification SMTP. La fréquence, les destinataires et
  l'avance du rappel ne sont pas encore déterminés.

## Qualification requise avant activation

Tester l'exactitude des champs et permissions natives sur une fixture,
puis le lien UID, la mesure conforme/non conforme, les champs incomplets,
les dates limites, les rôles, les historiques, la concurrence et la
restauration. Pour les notifications, collecteur SMTP fictif et contrôle
du rejeu avant tout envoi réel. Ne pas bloquer automatiquement une
analyse en fonction d'une nouvelle règle non approuvée.

L'analyse ne constitue ni un développement terminé ni un audit des
instruments réellement configurés en production.
