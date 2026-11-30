.DEFAULT_GOAL := help
.PHONY: help start deploy https-ca down ps logs doctor

help:
	@echo "make start : demarre SENAITE en HTTPS"
	@echo "make deploy CONFIRM=yes : installe Trimeta sur le serveur historique"
	@echo "make down / ps / logs / doctor : exploitation"

start deploy https-ca down ps logs doctor:
	$(MAKE) --no-print-directory -C 2.6.0 $@
