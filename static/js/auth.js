// Show or hide a password field (the page works without this script).
(() => {
  document.querySelectorAll("[data-pw-toggle]").forEach((button) => {
    const input = document.getElementById(button.dataset.pwToggle);
    if (!input) return;
    button.addEventListener("click", () => {
      const show = input.type === "password";
      input.type = show ? "text" : "password";
      button.textContent = show ? button.dataset.hide : button.dataset.show;
      button.setAttribute("aria-pressed", show ? "true" : "false");
    });
  });
})();
