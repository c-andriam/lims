/* Tableau de bord Trimeta: entree de barre laterale et infobulles.
 *
 * Deux traitements, dans le meme fichier parce qu'ils partagent la meme
 * configuration (window.TRIMETA_DASHBOARD, posee par le viewlet) :
 *
 *   1. ENTREE DE BARRE LATERALE, sur toutes les pages.
 *   2. INFOBULLES D'EN-TETE, sur la seule page du tableau de bord.
 *
 * Pourquoi du JavaScript pour la barre laterale
 * ---------------------------------------------
 * Sa construction appartient a senaite.core et n'est pas un point
 * d'extension documente. Plutot que de parier sur son gabarit, on CLONE
 * une entree existante et on n'en change que le lien, le libelle et
 * l'icone. Le clone herite du balisage, des classes et du style exacts
 * de SENAITE : il ne peut pas detonner, meme si le theme change.
 *
 * Tout est enveloppe de try/catch : une icone manquante est un
 * desagrement, une page qui ne s'affiche plus est un arret de travail.
 */
(function () {
  "use strict";

  var CONFIG = window.TRIMETA_DASHBOARD || {};
  var MARKER = "trimeta-dashboard-link";

  /* Marque de version, pour repondre depuis la console a la question
   * "le correctif est-il charge, ou le navigateur sert-il encore
   * l'ancien fichier ?" :
   *     window.TRIMETA_DASHBOARD_VERSION
   * Doit rester en accord avec SCRIPT_VERSION dans viewlets.py, qui la
   * reporte en parametre d'URL. Un test verifie cette concordance.
   */
  var VERSION = 8;
  window.TRIMETA_DASHBOARD_VERSION = VERSION;

  /* Dimensions maximales d'une entree de barre laterale.
   *
   * C'est la contrainte qui manquait, et son absence a produit deux
   * defauts successifs a l'ecran: d'abord la barre entiere clonee,
   * puis la PAGE entiere. La cause etait la meme dans les deux cas --
   * une remontee dans l'arbre que rien n'arretait.
   *
   * Une entree de navigation est petite. On le dit, plutot que de
   * l'esperer. */
  var MAX_ITEM_WIDTH = 300;
  var MAX_ITEM_HEIGHT = 120;

  /* Elements qu'une entree de navigation ne contient jamais. Test
   * complementaire du precedent: il aurait suffi a lui seul a rejeter
   * le bloc de page clone par erreur, qui portait un titre, un
   * formulaire et un tableau. */
  var FOREIGN_TO_AN_ENTRY = "table, form, h1, h2, input, select";

  // Nombre minimal d'entrees pour qu'une liste soit une barre de
  // navigation. Ecarte le pied de page et les liens isoles.
  var MIN_ENTRIES = 3;

  function log(message, detail) {
    if (window.console && window.console.debug) {
      window.console.debug("[trimeta] " + message, detail || "");
    }
  }

  // ------------------------------------------------------------------
  // 1. Entree de barre laterale
  // ------------------------------------------------------------------

  /* Un lien de barre laterale est visible, etroit et colle a gauche,
   * sous le bandeau superieur. Ecarte le menu horizontal du haut et la
   * plupart des liens de pied de page. */
  function isSidebarCandidate(link) {
    try {
      var box = link.getBoundingClientRect();
      if (!box.width || !box.height) {
        return false;                    // masque
      }
      return box.left < 260 && box.top > 40;
    } catch (error) {
      return false;
    }
  }

  function isSmallEnough(node) {
    try {
      var box = node.getBoundingClientRect();
      return box.width <= MAX_ITEM_WIDTH && box.height <= MAX_ITEM_HEIGHT;
    } catch (error) {
      return false;
    }
  }

  function looksLikeEntry(node) {
    if (!node || !node.querySelector) {
      return false;
    }
    return !node.querySelector(FOREIGN_TO_AN_ENTRY);
  }

  /* L'entree complete: le plus grand ancetre du lien qui reste UNE
   * entree. Trois conditions, chacune necessaire:
   *
   *   - il ne porte qu'un seul lien (au-dela, c'est une liste);
   *   - il reste petit (au-dela, c'est une region de page);
   *   - il ne contient ni titre, ni formulaire, ni tableau.
   *
   * La premiere seule ne suffisait pas: une region ne contenant qu'un
   * lien la satisfait, et c'est ainsi que le contenu entier de la page
   * s'est retrouve clone. */
  function climbToEntry(link) {
    var node = link;
    while (node.parentNode &&
           node.parentNode !== document.body &&
           node.parentNode.querySelectorAll("a[href]").length === 1 &&
           isSmallEnough(node.parentNode) &&
           looksLikeEntry(node.parentNode)) {
      node = node.parentNode;
    }
    return node;
  }

  function countEntries(list) {
    var links = list.querySelectorAll("a[href]");
    var count = 0;
    for (var i = 0; i < links.length; i++) {
      if (isSidebarCandidate(links[i])) {
        count++;
      }
    }
    return count;
  }

  /* La liste retenue est celle qui porte le plus d'entrees repondant
   * aux criteres de la barre laterale. */
  function findItemAndList() {
    var links = document.querySelectorAll("a[href]");
    var best = null;

    for (var i = 0; i < links.length; i++) {
      var link = links[i];
      if (!isSidebarCandidate(link)) {
        continue;
      }
      var item = climbToEntry(link);
      var list = item.parentNode;
      if (!list || !list.querySelectorAll) {
        continue;
      }
      var entries = countEntries(list);
      if (entries < MIN_ENTRIES) {
        continue;
      }
      if (!best || entries > best.entries) {
        best = {item: item, link: link, list: list, entries: entries};
      }
    }
    return best;
  }

  function setLabel(clone, label) {
    var link = clone.matches && clone.matches("a[href]")
      ? clone : clone.querySelector("a[href]");
    if (!link) {
      return null;
    }
    link.setAttribute("href", CONFIG.url);
    link.setAttribute("title", label);
    link.setAttribute("aria-label", label);

    // Les libelles textuels sont remplaces; l'icone est un element et
    // n'est pas concernee ici.
    var walker = document.createTreeWalker(
      link, NodeFilter.SHOW_TEXT, null, false);
    var replaced = false;
    var node;
    while ((node = walker.nextNode())) {
      if (node.nodeValue && node.nodeValue.trim()) {
        node.nodeValue = replaced ? "" : label;
        replaced = true;
      }
    }
    return link;
  }

  /* Meme image et meme taille que les entrees natives. "report" est
   * une icone effectivement livree par SENAITE 2.6.0. On conserve le
   * conteneur, les classes et la largeur du clone (16 px dans le theme).
   * Un SVG dessine a part en 24 px decalait la hauteur de cette entree. */
  function setIcon(link) {
    var img = link.querySelector("img");
    if (!img) {
      return;
    }
    var source = img.getAttribute("src") || "";
    var marker = "/senaite_theme/icon/";
    var index = source.indexOf(marker);
    if (index === -1) {
      return;
    }
    img.setAttribute("src", source.slice(0, index + marker.length) + "report");
    img.setAttribute("title", CONFIG.label || "Dashboard");
    img.setAttribute("alt", CONFIG.label || "Dashboard");
  }

  function addSidebarEntry() {
    if (!CONFIG.url || document.getElementById(MARKER)) {
      return;
    }
    var found = findItemAndList();
    if (!found) {
      return;                            // pas de barre sur cette page
    }

    /* Repli: si le noeud retenu n'a pas l'allure d'une entree, on prend
     * le lien seul, qui en est une a coup sur. */
    var source = found.item;
    if (!isSmallEnough(source) || !looksLikeEntry(source) ||
        source.querySelectorAll("a[href]").length > 1) {
      source = found.link;
    }

    var clone = source.cloneNode(true);

    /* Derniere barriere, avant insertion. Les deux defauts observes --
     * barre dupliquee, puis page dupliquee -- auraient ete arretes
     * ici. */
    if (clone.querySelectorAll &&
        (clone.querySelectorAll("a[href]").length > 1 ||
         clone.querySelector(FOREIGN_TO_AN_ENTRY))) {
      log("entree non clonable: le noeud retenu n'est pas une entree");
      return;
    }

    clone.id = MARKER;
    // Un etat "actif" herite du clone allumerait deux entrees.
    clone.className = (clone.className || "").replace(/(^|\s)active(\s|$)/g, " ");
    if (clone.removeAttribute) {
      clone.removeAttribute("aria-current");
    }

    var link = setLabel(clone, CONFIG.label || "Dashboard");
    if (!link) {
      return;
    }
    setIcon(link);
    found.list.appendChild(clone);
  }

  // Native SENAITE 2.6 navigation markup, including its minimized layout.
  function addInventoryEntry() {
    if (!CONFIG.inventory || document.getElementById("trimeta-inventory-link")) return;
    var list = document.querySelector("#sidebar ul.nav.navbar-nav");
    if (!list) return;
    var active = window.location.pathname.replace(/\/$/, "") ===
      new URL(CONFIG.inventory, window.location.href).pathname;
    var stock = document.createElement("li");
    stock.id = "trimeta-inventory-link";
    stock.className = "nav-item section-trimeta-inventory" + (active ? " active" : "");
    var link = document.createElement("a");
    link.className = "nav-link" + (active ? " active" : "");
    link.href = CONFIG.inventory;
    link.title = "Stock et inventaire";
    link.setAttribute("aria-label", link.title);
    if (active) link.setAttribute("aria-current", "page");
    link.innerHTML = '<span class="node-icon" aria-hidden="true">' +
      '<svg width="16" height="16" viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-linejoin="round">' +
      '<path d="M5 1h6v6H5z M1 9h6v6H1z M9 9h6v6H9z"/>' +
      '<path d="M8 1v2.5M4 9v2.5M12 9v2.5" stroke-width="2"/></svg></span>' +
      '<span class="node-title">Stock et inventaire</span>';
    stock.appendChild(link);
    var dashboard = document.getElementById(MARKER);
    if (dashboard && dashboard.parentNode === list) {
      list.insertBefore(stock, dashboard.nextSibling);
    } else {
      list.appendChild(stock);
    }
  }

  // ------------------------------------------------------------------
  // 2. Infobulles d'en-tete
  // ------------------------------------------------------------------

  /* Les en-tetes sont courts par necessite; le sens complet est rendu
   * au survol, par un attribut `title` natif -- aucune dependance a une
   * bibliotheque, et lisible aussi par un lecteur d'ecran.
   *
   * L'appariement se fait sur le TEXTE affiche: le viewlet fournit la
   * table {intitule court: intitule complet}, les deux issus du meme
   * catalogue de traduction au meme instant. */
  function addHeaderTooltips() {
    var help = CONFIG.help;
    if (!help) {
      return;
    }
    var headers = document.querySelectorAll("thead th");
    for (var i = 0; i < headers.length; i++) {
      var th = headers[i];
      var text = (th.textContent || "").trim();
      // Le tri ajoute une fleche au libelle: on la retire.
      text = text.replace(/[▲▼↑↓]/g, "").trim();
      var full = help[text];
      if (full && full !== text && th.getAttribute("title") !== full) {
        th.setAttribute("title", full);
        th.style.cursor = "help";
      }
    }
  }

  // ------------------------------------------------------------------
  // Application, et re-application apres les rendus AJAX
  // ------------------------------------------------------------------

  function migrateColumnOrder() {
    var root = document.querySelector("#trimeta_dashboard [data-listing_identifier]");
    if (!root) { return; }
    var identifier = root.getAttribute("data-listing_identifier");
    if (!identifier) { return; }
    var storageKey = "columns-" + identifier;
    var saved = JSON.parse(window.localStorage.getItem(storageKey) || "[]");
    if (!Array.isArray(saved) || !saved.length) { return; }
    var desired = Object.keys(JSON.parse(root.getAttribute("data-columns") || "{}"));
    var operators = ["HPLCOperator", "MoistureOperator", "WaterActivityOperator"];
    if (desired.length !== 20 || operators.some(function (key) { return desired.indexOf(key) < 0; })) { return; }
    var legacy = desired.filter(function (key) { return operators.indexOf(key) < 0; }).concat(operators);
    var previous = saved.map(function (entry) { return entry && entry.key; });
    // Seul l'ancien ordre par defaut est migre; les autres choix restent intacts.
    if (JSON.stringify(previous) !== JSON.stringify(legacy)) { return; }
    var byKey = {};
    saved.forEach(function (entry) { byKey[entry.key] = entry; });
    window.localStorage.setItem(storageKey, JSON.stringify(desired.map(function (key) { return byKey[key]; })));
  }

  function apply() {
    try {
      migrateColumnOrder();
    } catch (error) {
      log("ordre des colonnes enregistre non migre", error);
    }
    try {
      addSidebarEntry();
    } catch (error) {
      log("entree de barre laterale non ajoutee", error);
    }
    try {
      addInventoryEntry();
    } catch (error) {
      log("entree de stock non ajoutee", error);
    }
    try {
      addHeaderTooltips();
    } catch (error) {
      log("infobulles non posees", error);
    }
  }

  function start() {
    apply();

    /* senaite.app.listing redessine son tableau en AJAX: les attributs
     * poses sur les anciens en-tetes disparaissent avec eux.
     *
     * Une page React emet beaucoup de mutations. Sans temporisation,
     * `apply` reinterrogerait le DOM a chacune d'elles. On regroupe
     * donc les rafales en un seul passage. */
    if (!window.MutationObserver) {
      return;
    }
    var pending = null;
    var observer = new MutationObserver(function () {
      if (pending) {
        return;
      }
      pending = window.setTimeout(function () {
        pending = null;
        // On suspend l'observation le temps d'agir: `apply` ajoute
        // lui-meme un noeud, qu'il est inutile de se voir notifier.
        observer.disconnect();
        apply();
        observer.observe(document.body, {childList: true, subtree: true});
      }, 150);
    });
    observer.observe(document.body, {childList: true, subtree: true});
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", start);
  } else {
    start();
  }
})();
