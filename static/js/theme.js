// Runs in <head> so the page does not flash the wrong theme.
(function () {
  var saved = localStorage.getItem("fs-theme");
  var dark = saved ? saved === "dark" : window.matchMedia("(prefers-color-scheme: dark)").matches;
  document.documentElement.setAttribute("data-bs-theme", dark ? "dark" : "light");
})();
