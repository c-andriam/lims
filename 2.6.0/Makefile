.DEFAULT_GOAL := auto

# Un client Compose seul (par exemple podman-compose installe par pip)
# ne suffit pas. Conserver la priorite du serveur Docker historique.
COMPOSE := $(shell \
	if docker compose version >/dev/null 2>&1 && docker container inspect senaite >/dev/null 2>&1; then echo "docker compose"; \
	elif command -v podman >/dev/null 2>&1 && command -v podman-compose >/dev/null 2>&1; then echo "podman-compose"; \
	elif docker compose version >/dev/null 2>&1; then echo "docker compose"; \
	elif command -v docker >/dev/null 2>&1 && command -v docker-compose >/dev/null 2>&1; then echo "docker-compose"; \
	fi)

# Fichiers explicites : podman-compose 1.0.6 ne connait pas --profile.
COMPOSE_HTTPS = $(COMPOSE) -f compose.yml -f compose.https.yml
# Le serveur historique appartient a un autre projet Compose. Ne jamais
# le recreer avec le projet 260 du depot.
COMPOSE_EXISTING_HTTPS = $(COMPOSE) -p lims-existing-https -f compose.existing-https.yml
EXISTING = ENGINE="$(ENGINE)" sh scripts/existing-senaite.sh

# Le moteur doit correspondre a Compose (machines avec Docker ET Podman).
ENGINE := $(if $(filter podman-compose,$(firstword $(COMPOSE))),podman,$(if $(COMPOSE),docker,))

# Interpreteur de l'HOTE, pour les tests qui ne passent pas par le
# container. Les distributions recentes ne fournissent plus de commande
# `python` tout court: on cherche python3 d'abord.
PYTHON        := $(shell command -v python3 2>/dev/null || command -v python 2>/dev/null)

SERVICE       := senaite
# Configuration propre a cette machine, lue depuis 2.6.0/.env
# (non versionne, voir .env.example). Ordre de priorite:
#   1. la ligne de commande   make up PORT=8081
#   2. le fichier .env        SENAITE_PORT=8081
#   3. la valeur par defaut   8080
#
# ATTENTION: SENAITE_PORT doit etre exporte APRES la lecture de .env.
# Exporte inconditionnellement a 8080, il ecraserait le .env, puisque
# l'environnement l'emporte sur le fichier pour compose.
ENV_PORT      := $(shell sed -n 's/^SENAITE_PORT=//p' .env 2>/dev/null | tail -1)
ENV_HOST      := $(shell sed -n 's/^SENAITE_HOST=//p' .env 2>/dev/null | tail -1)

PORT          ?= $(if $(ENV_PORT),$(ENV_PORT),8080)
HOST          ?= $(if $(ENV_HOST),$(ENV_HOST),localhost)

export SENAITE_PORT := $(PORT)
SITE_URL      := http://$(HOST):$(PORT)/senaite

# Adresse LAN par defaut, surchargeable via .env ou la ligne de commande.
ENV_HTTPS_HOST := $(shell sed -n 's/^LIMS_HTTPS_HOST=//p' .env 2>/dev/null | tail -1)
ENV_HTTPS_PORT := $(shell sed -n 's/^LIMS_HTTPS_PORT=//p' .env 2>/dev/null | tail -1)
HTTPS_HOST ?= $(if $(ENV_HTTPS_HOST),$(ENV_HTTPS_HOST),192.168.4.233)
HTTPS_PORT ?= $(if $(ENV_HTTPS_PORT),$(ENV_HTTPS_PORT),8443)
export LIMS_HTTPS_HOST := $(HTTPS_HOST)
export LIMS_HTTPS_PORT := $(HTTPS_PORT)
IMAGE         := docker.io/senaite/senaite:v2.6.0
INSTANCE_DIR  := /home/senaite/senaitelims
ADDON         := senaite.trimeta.samplefields
ADDON_SRC     := $(INSTANCE_DIR)/src/$(ADDON)
ADDON_DIR     := addons/$(ADDON)

# ARGS permet de passer des options au testrunner :
#   make test ARGS="-t test_sample_is_findable_by_code"
ARGS ?=

.PHONY: help debug up down restart logs ps pull shell status start deploy https-ca check-compose \
        clean fclean re install backup restore redeploy-addon \
        first-setup redeploy-instance test test-list test-pure check-engine fix-perms doctor require-running test-env impress-info dashboard-info sync \
        audit-listes i18n wait-ready test-setup stop test-backup

.PHONY: prepare-bootstrap test-auto-deploy

test-auto-deploy: ## Teste make avec un moteur simule
	@python3 scripts/test-auto-deploy.py
	@python3 scripts/test-recette.py
	@sh scripts/test-fix-perms.sh

.PHONY: recette
recette: check-engine ## Controle local des ecrans sans redeploiement
	@ENGINE="$(ENGINE)" python3 scripts/recette.py

prepare-bootstrap: ## Prepare le secret local
	@python3 scripts/prepare-bootstrap.py

check-engine:
	@if [ -z "$(ENGINE)" ]; then \
		if command -v docker >/dev/null 2>&1; then echo "ERREUR: Docker detecte, installer Docker Compose v2 (docker compose version)."; \
		elif command -v podman >/dev/null 2>&1; then echo "ERREUR: Podman detecte, installer podman-compose."; \
		elif command -v podman-compose >/dev/null 2>&1; then echo "ERREUR: podman-compose present mais podman absent. Installer Podman ou Docker avec Compose v2."; \
		else echo "ERREUR: installer Docker avec Compose v2 ou Podman avec podman-compose."; fi; exit 1; fi
	@command -v "$(ENGINE)" >/dev/null 2>&1 || { echo "ERREUR: moteur $(ENGINE) introuvable dans PATH."; exit 1; }

check-compose: check-engine
	@test -n "$(COMPOSE)" || { echo "ERREUR: Compose est requis."; exit 1; }
	@$(ENGINE) info >/dev/null || { echo "ERREUR: moteur $(ENGINE) inaccessible. Verifier avec $(ENGINE) info."; exit 1; }
	@command -v curl >/dev/null || { echo "ERREUR: curl est requis."; exit 1; }

debug: ## Affiche les outils detectes
	@echo "Outil compose  : $(COMPOSE)"
	@echo "Moteur conteneur: $(if $(ENGINE),$(ENGINE),AUCUN)"
	@echo "Python hote     : $(if $(PYTHON),$(PYTHON),AUCUN)"
	@echo "Adresse publiee : $(SITE_URL)"
	@echo "Source du port  : $(if $(ENV_PORT),.env,defaut)"

help: ## Affiche cette aide
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | sed 's/^_locked-//' | \
		awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-16s\033[0m %s\n", $$1, $$2}'

# ---------------------------------------------------------------------
# Cycle de vie
# ---------------------------------------------------------------------

pull: ## Telecharge l'image senaite v2.6.0
	$(COMPOSE) pull

# Le verrou couvre aussi les sous-make et sauvegardes des migrations.
.PHONY: lock-status
lock-status: ## Affiche les processus visibles ayant ouvert le verrou
	@python3 scripts/lock-status.py

STORAGE_OPERATIONS := auto repair-https start deploy up stop down restart redeploy-addon redeploy-instance first-setup test-setup clean fclean
.PHONY: $(STORAGE_OPERATIONS) $(addprefix _locked-,$(STORAGE_OPERATIONS)) require-storage-lock
$(addprefix _locked-,$(STORAGE_OPERATIONS)): | require-storage-lock
require-storage-lock:
	@sh scripts/with-storage-lock.sh --assert-held
$(STORAGE_OPERATIONS):
	+@sh scripts/with-storage-lock.sh $(MAKE) _locked-$@

_locked-auto: check-compose ## Deploie Trimeta et controle HTTPS, sans arret si deja a jour
_locked-repair-https: check-compose ## Repare seulement Caddy sur une instance active
_locked-auto _locked-repair-https:
	@command -v timeout >/dev/null || { echo "Installer GNU coreutils (timeout)."; exit 1; }
	@ENGINE="$(ENGINE)" COMPOSE="$(COMPOSE)" SENAITE_PORT="$(PORT)" \
	  TRIMETA_EXPLICIT_HOST="$(if $(or $(ENV_HTTPS_HOST),$(filter command line environment,$(origin HTTPS_HOST))),yes,no)" \
	  python3 scripts/auto-deploy.py $(patsubst _locked-%,%,$@)

_locked-start: check-compose ## Demarre SENAITE et HTTPS, attend une vraie reponse
	@test "$(PORT)" != "$(HTTPS_PORT)" || { echo "ERREUR: ports HTTP et HTTPS identiques; modifier PORT."; exit 1; }
	@if $(EXISTING) detect; then \
		$(EXISTING) start && $(COMPOSE_EXISTING_HTTPS) up -d; \
	else \
		python3 scripts/prepare-bootstrap.py && $(COMPOSE_HTTPS) up -d; \
	fi
	@ENGINE="$(ENGINE)" HTTPS_HOST="$(HTTPS_HOST)" HTTPS_PORT="$(HTTPS_PORT)" sh scripts/wait-https.sh

_locked-deploy: check-compose ## Installe les ameliorations Trimeta sur le serveur historique (CONFIRM=yes)
	@test "$(ENGINE)" = docker || { echo "ERREUR: cette migration est reservee au serveur Docker historique."; exit 1; }
	@test "$(PORT)" = 8080 || { echo "ERREUR: le serveur historique utilise le port 8080."; exit 1; }
	@CONFIRM="$(CONFIRM)" sh scripts/deploy-trimeta.sh
	$(MAKE) start

https-ca: check-engine ## Affiche le certificat CA public a importer sur les clients
	@$(ENGINE) exec senaite-https cat /data/caddy/pki/authorities/local/root.crt

_locked-up: ## Demarre SENAITE en arriere-plan
	@if $(EXISTING) detect; then $(EXISTING) start; else python3 scripts/prepare-bootstrap.py && $(COMPOSE) up -d; fi
	@ENGINE=$(ENGINE) SERVICE=$(SERVICE) PORT=$(PORT) sh scripts/require-running.sh
	@echo "SENAITE demarre -> $(SITE_URL)"

install: pull up ## Pull + up en une commande

_locked-stop: check-engine ## Arrete le serveur en gardant le conteneur (restauration)
	@if $(EXISTING) detect; then $(ENGINE) stop $(SERVICE); else $(COMPOSE) stop $(SERVICE); fi

_locked-down: ## Arrete et supprime les containers (garde les volumes)
	@if $(EXISTING) detect; then \
		$(COMPOSE_EXISTING_HTTPS) stop && $(ENGINE) stop $(SERVICE); \
	else $(COMPOSE_HTTPS) down; fi

_locked-restart: check-engine ## Redemarre proprement en conservant le mode HTTPS
	+@set -e; if $(EXISTING) detect; then $(EXISTING) check; fi; if $(ENGINE) container inspect senaite-https >/dev/null 2>&1; then \
		$(MAKE) down; $(MAKE) start; \
	else \
		$(MAKE) down; $(MAKE) up; \
	fi

logs: check-engine ## Suit les logs en direct
	$(ENGINE) logs -f $(SERVICE)

ps: ## Liste les containers du projet
	@if $(EXISTING) detect; then \
		$(ENGINE) ps -a --filter name=senaite; \
	else $(COMPOSE_HTTPS) ps; fi

status: check-engine ## Verifie l'etat du container
	@$(ENGINE) inspect --format='{{.State.Status}}' $(SERVICE) 2>/dev/null \
		|| echo "Container non lance"

shell: check-engine ## Ouvre un shell dans le container
	$(ENGINE) exec -it $(SERVICE) /bin/bash

# ---------------------------------------------------------------------
# Add-on
# ---------------------------------------------------------------------

_locked-redeploy-addon: require-running ## Recharge l'add-on apres modification dans addons/
	@# Le script repare les droits MEME si buildout echoue: c'est
	@# justement dans ce cas que la reparation manquait.
	@ENGINE=$(ENGINE) SERVICE=$(SERVICE) INSTANCE_DIR=$(INSTANCE_DIR) sh scripts/redeploy.sh
	$(MAKE) restart
	@ENGINE=$(ENGINE) TARGET=addons QUIET=1 sh scripts/fix-perms.sh
	@echo ""
	@echo "Add-on redeploye. Verifie les logs avec: make logs"
	@echo ""
	@echo "IMPORTANT si le profil n'est pas encore installe :"
	@echo "  $(SITE_URL)/prefs_install_products_form"
	@echo "  -> installer 'SENAITE Trimeta - champs personnalises'"
	@echo "Si l'add-on etait deja installe dans une version anterieure :"
	@echo "  $(SITE_URL)/portal_setup/manage_upgrades"
	@echo "  -> jouer les etapes de mise a jour de $(ADDON)"

_locked-redeploy-instance: require-running ## Alias de redeploy-addon (joue 'buildout install instance')
	@ENGINE=$(ENGINE) SERVICE=$(SERVICE) INSTANCE_DIR=$(INSTANCE_DIR) PARTS=instance sh scripts/redeploy.sh
	$(MAKE) restart

_locked-first-setup: check-compose ## Installe et active Trimeta, sauvegarde et verification HTTP incluses
	@if $(EXISTING) detect; then echo "ERREUR: instance historique; migration explicite requise."; exit 1; fi
	@ENGINE="$(ENGINE)" COMPOSE="$(COMPOSE)" SERVICE="$(SERVICE)" INSTANCE_DIR="$(INSTANCE_DIR)" PORT="$(PORT)" SITE_URL="$(SITE_URL)" sh scripts/install.sh

wait-ready: ## Attend que le site reponde en HTTP (READY_TIMEOUT=600 par defaut)
	@PORT="$(PORT)" SITE_URL="$(SITE_URL)" sh scripts/wait-ready.sh

# ---------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------

_locked-test-setup: require-running ## Installe le lanceur des tests Plone dans le conteneur
	@ENGINE=$(ENGINE) SERVICE=$(SERVICE) INSTANCE_DIR=$(INSTANCE_DIR) PARTS=test BUILDOUT_CONFIG=/opt/trimeta-test.cfg sh scripts/redeploy.sh

test: require-running ## Lance les tests de l'add-on dans le container
	@echo "Tests de $(ADDON)..."
	@$(ENGINE) exec -i $(SERVICE) bash -c '\
	  cd $(INSTANCE_DIR); \
	  if [ -x /opt/bin/test ]; then \
	    RUNNER="/opt/bin/test"; \
	  elif [ -x bin/test ]; then \
	    RUNNER="bin/test"; \
	  elif [ -x bin/zope-testrunner ]; then \
	    RUNNER="bin/zope-testrunner"; \
	  else \
	    echo "ERREUR: aucun testrunner dans $(INSTANCE_DIR)/bin."; \
	    echo "Lance '"'"'make test-env'"'"' pour inventorier ce qui"; \
	    echo "est disponible dans le container."; \
	    echo ""; \
	    echo "En attendant, '"'"'make test-pure'"'"' tourne sans container"; \
	    echo "et couvre 134 tests de logique pure."; \
	    exit 1; \
	  fi; \
	  echo "Runner: $$RUNNER"; \
	  $$RUNNER --test-path=$(ADDON_SRC) -s $(ADDON) $(ARGS)'

impress-info: require-running ## Inventorie senaite.impress (prepare le gabarit COA)
	@ENGINE=$(ENGINE) SERVICE=$(SERVICE) INSTANCE_DIR=$(INSTANCE_DIR) sh scripts/impress-info.sh

dashboard-info: require-running ## Inventorie l'API de listing (prepare le tableau de bord)
	@ENGINE=$(ENGINE) SERVICE=$(SERVICE) INSTANCE_DIR=$(INSTANCE_DIR) sh scripts/dashboard-info.sh

audit-listes: ## Colonnes vides des tableaux (SENAITE_PASSWORD=... requis)
	@SENAITE_URL=$${SENAITE_URL:-$(SITE_URL)} $(PYTHON) scripts/audit-listes.py $(PAGES)

i18n: ## Compile les traductions de l'add-on (.po -> .mo), puis redeployer
	@$(PYTHON) scripts/compile-mo.py

test-env: require-running ## Inventorie ce qui permet de lancer les tests
	@ENGINE=$(ENGINE) SERVICE=$(SERVICE) INSTANCE_DIR=$(INSTANCE_DIR) sh scripts/test-env.sh

test-list: require-running ## Liste les tests sans les executer
	$(MAKE) test ARGS="--list-tests"

test-backup: ## Verifie le refus des archives incompletes ou corrompues
	@$(PYTHON) scripts/test-backup.py

test-pure: ## Tests de logique pure, sans container (instantane)
	@if [ -z "$(PYTHON)" ]; then \
	  echo "ERREUR: aucun interpreteur python sur l'hote."; \
	  echo "Installe python3, ou lance les tests dans le"; \
	  echo "container avec 'make test'."; \
	  exit 1; \
	fi
	@# PYTHONDONTWRITEBYTECODE: run_pure.py charge les modules PAR
	@# CHEMIN (importlib.util.spec_from_file_location). Un
	@# __pycache__ laisse par une execution precedente est alors
	@# relu tel quel, et la suite teste l'ANCIEN code -- on croit
	@# un correctif inoperant alors qu'il n'a jamais ete execute.
	@# Le container se protege deja ainsi (voir compose.yml); il
	@# manquait la meme protection cote hote.
	@PYTHONDONTWRITEBYTECODE=1 $(PYTHON) $(ADDON_DIR)/senaite/trimeta/samplefields/tests/run_pure.py

require-running: check-engine
	@ENGINE=$(ENGINE) SERVICE=$(SERVICE) PORT=$(PORT) sh scripts/require-running.sh

doctor: ## Etat des lieux: containers, ports, volumes, droits, add-on
	@ENGINE=$(ENGINE) SERVICE=$(SERVICE) PORT=$(PORT) ADDON_DIR=addons sh scripts/doctor.sh

sync: ## Recupere les dernieres modifications, droits d'abord
	@# L'ordre compte: un git pull bute sur les fichiers que le
	@# container s'est appropries. On reprend la main avant.
	@ENGINE=$(ENGINE) TARGET=addons sh scripts/fix-perms.sh
	@git -C .. pull

fix-perms: ## Repare les droits sur addons/ apres un buildout en container
	@ENGINE=$(ENGINE) TARGET=addons sh scripts/fix-perms.sh

# ---------------------------------------------------------------------
# Sauvegarde / restauration
# ---------------------------------------------------------------------

backup: check-engine ## Sauvegarde le volume de donnees
	@ENGINE=$(ENGINE) SERVICE=$(SERVICE) sh scripts/backup.sh

restore: check-engine ## Restaure (FILE=backups/x.tar.gz CONFIRM=yes)
	@ENGINE=$(ENGINE) SERVICE=$(SERVICE) FILE="$(FILE)" CONFIRM="$(CONFIRM)" sh scripts/restore.sh

# ---------------------------------------------------------------------
# Nettoyage
# ---------------------------------------------------------------------

_locked-clean: check-compose ## Supprime containers ET volumes (perte de donnees !)
	@if $(EXISTING) detect; then \
		echo "ERREUR: nettoyage interdit sur le serveur historique."; exit 1; \
	fi
	$(COMPOSE_HTTPS) down -v

_locked-fclean: clean check-engine ## Nettoyage complet : containers, volumes, image locale
	-$(ENGINE) rmi $(IMAGE)

re: fclean install ## Reconstruction complete depuis zero
