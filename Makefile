.DEFAULT_GOAL := help
.PHONY: help start https-ca down ps logs doctor

help:
	@echo "make start : demarre SENAITE en HTTPS"
	@echo "make down / ps / logs / doctor : exploitation"

start https-ca down ps logs doctor:
	$(MAKE) --no-print-directory -C 2.6.0 $@
