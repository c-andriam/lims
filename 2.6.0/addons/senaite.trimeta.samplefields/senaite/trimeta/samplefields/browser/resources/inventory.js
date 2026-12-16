// Use the site's autocomplete widget. Keep datalists as a no-script fallback.
(function ($) {
  "use strict";
  if (!$ || !$.fn.autocomplete) return;
  $(function () {
    $("#trimeta-stock input[list]").each(function () {
      var input = this;
      if (!input.list) return;
      var values = Array.from(input.list.options, function (option) {
        return option.value;
      });
      var field = $(input);
      field.autocomplete({
        source: values,
        minLength: 0,
        delay: 60,
        position: {collision: "flipfit"},
        open: function () {
          field.autocomplete("widget").outerWidth(field.outerWidth());
          field.attr("aria-expanded", "true");
        },
        close: function () { field.attr("aria-expanded", "false"); }
      });
      var menu = field.autocomplete("widget").addClass("trimeta-stock-options");
      field.removeAttr("list").addClass("stock-combo").attr({
        "role": "combobox",
        "aria-autocomplete": "list",
        "aria-expanded": "false",
        "aria-controls": menu.attr("id")
      });
      field.on("click", function () {
        field.autocomplete("search", "");
      });
    });
  });
})(window.jQuery);
