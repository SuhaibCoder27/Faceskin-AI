// Runs in <head> so the page never flashes the wrong theme.
(function () {
  var root = document.documentElement;
  var saved = localStorage.getItem("fs-theme");
  var dark = saved ? saved === "dark" : window.matchMedia("(prefers-color-scheme: dark)").matches;
  root.setAttribute("data-theme", dark ? "dark" : "light");
  root.classList.add("js");
})();
