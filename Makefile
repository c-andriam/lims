.DEFAULT_GOAL := auto
.PHONY: help auto repair-https lock-status fix-perms start deploy https-ca down ps logs doctor recette

help:
	@echo "make recette : verifie le deploiement et les ecrans avec un compte administrateur"
	@echo "make fix-perms : restaure les droits du depot avant git pull"
	@echo "make lock-status : diagnostic du verrou de stockage"
	@echo "make : installe ou met a jour Trimeta, puis verifie HTTPS"
	@echo "make repair-https : repare le proxy seul et verifie HTTPS"
	@echo "make start : demarre SENAITE en HTTPS"
	@echo "make deploy CONFIRM=yes : installe Trimeta sur le serveur historique"
	@echo "make down / ps / logs / doctor : exploitation"

auto repair-https lock-status fix-perms start deploy https-ca down ps logs doctor recette:
	$(MAKE) --no-print-directory -C 2.6.0 $@
