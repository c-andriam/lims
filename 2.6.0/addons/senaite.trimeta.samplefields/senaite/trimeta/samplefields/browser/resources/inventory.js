// Keep the complete record visible when scripting is unavailable.
document.querySelectorAll("#trimeta-stock .stock-toggle").forEach(function (button) {
  var panel = document.getElementById(button.getAttribute("aria-controls"));
  if (!panel) return;
  panel.hidden = true;
  button.hidden = false;
  button.setAttribute("aria-expanded", "false");
  button.addEventListener("click", function () {
    panel.hidden = !panel.hidden;
    button.setAttribute("aria-expanded", String(!panel.hidden));
  });
});
