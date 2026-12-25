/* Day / Night lighting for the stand-alone pages. Shares the dashboard's
   saved choice, and is loaded in <head> so the page never flashes. */
(function () {
  "use strict";
  const KEY = "truepanel-theme";
  const root = document.documentElement;
  const dark = window.matchMedia("(prefers-color-scheme: dark)");
  function apply() {
    let saved = null;
    try { saved = localStorage.getItem(KEY); } catch (error) { saved = null; }
    root.dataset.theme = saved === "dark" || saved === "light" ? saved : dark.matches ? "dark" : "light";
    const key = document.getElementById("lighting");
    if (key) key.textContent = `Lighting · ${root.dataset.theme === "dark" ? "Night" : "Day"}`;
  }
  apply();
  dark.addEventListener("change", apply);
  document.addEventListener("DOMContentLoaded", () => {
    apply();
    const key = document.getElementById("lighting");
    if (!key) return;
    key.addEventListener("click", () => {
      try { localStorage.setItem(KEY, root.dataset.theme === "dark" ? "light" : "dark"); } catch (error) { /* this visit only */ }
      apply();
    });
  });
})();
