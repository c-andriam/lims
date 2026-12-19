.DEFAULT_GOAL := auto
.PHONY: help auto repair-https start deploy https-ca down ps logs doctor

help:
	@echo "make : installe ou met a jour Trimeta, puis verifie HTTPS"
	@echo "make repair-https : repare le proxy seul et verifie HTTPS"
	@echo "make start : demarre SENAITE en HTTPS"
	@echo "make deploy CONFIRM=yes : installe Trimeta sur le serveur historique"
	@echo "make down / ps / logs / doctor : exploitation"

auto repair-https start deploy https-ca down ps logs doctor:
	$(MAKE) --no-print-directory -C 2.6.0 $@
