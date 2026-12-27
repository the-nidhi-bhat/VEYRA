const systemLight = matchMedia("(prefers-color-scheme: light)");
let preference;
try { preference = localStorage.getItem("veyra-theme"); }
catch { preference = null; }
function paintTheme() {
  const light = preference ? preference === "light" : systemLight.matches;
  document.documentElement.dataset.theme = light ? "light" : "dark";
  window.dispatchEvent(new Event("veyra-theme"));
  const control = document.getElementById("theme");
  if (control) control.textContent = light ? "Dark mode" : "Light mode";
}
paintTheme();
systemLight.addEventListener("change", paintTheme);
document.addEventListener("DOMContentLoaded", () => {
  paintTheme();
  document.getElementById("theme").onclick = () => {
    preference = document.documentElement.dataset.theme === "light" ? "dark" : "light";
    paintTheme();
    try { localStorage.setItem("veyra-theme", preference); }
    catch { document.getElementById("theme").title = "Preference applies to this tab only"; }
  };
});
