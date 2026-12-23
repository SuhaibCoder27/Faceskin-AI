// Multi-step questionnaire. It is one ordinary form: without JavaScript every
// step is shown at once and the form submits normally.
(function () {
  const wizard = document.querySelector("[data-wizard]");
  if (!wizard) return;
  const steps = [...wizard.querySelectorAll(".wizard-step")];
  const prev = wizard.querySelector(".wizard-prev"), next = wizard.querySelector(".wizard-next");
  const label = document.getElementById("wizard-label"), bar = document.getElementById("wizard-bar");
  let index = 0;

  function show(i, back) {
    index = i;
    steps.forEach((step, n) => {
      step.classList.toggle("is-current", n === i);
      step.classList.toggle("is-back", !!back);
    });
    prev.hidden = i === 0;
    wizard.classList.toggle("is-last", i === steps.length - 1);
    label.textContent = __("Step {n} of {m}: {title}").replace("{n}", i + 1).replace("{m}", steps.length).replace("{title}", steps[i].dataset.title);
    bar.style.setProperty("--w", ((i + 1) / steps.length) * 100 + "%");
    bar.parentElement.setAttribute("aria-valuenow", i + 1);
    steps[i].querySelector("h2").focus({ preventScroll: true });
    window.scrollTo({ top: Math.max(0, wizard.getBoundingClientRect().top + window.scrollY - 90), behavior: "smooth" });
  }
  // Required fields of the current step must be filled before moving on.
  function valid() {
    const error = steps[index].querySelector(".step-error");
    error.hidden = true;
    for (const field of steps[index].querySelectorAll("[required]")) {
      if (!field.checkValidity()) {
        error.textContent = __("Please choose an answer for:") + " " + (steps[index].querySelector(`label[for="${field.id}"]`) || { textContent: __("this question") }).textContent + ".";
        error.hidden = false; field.focus(); return false;
      }
    }
    return true;
  }
  next.addEventListener("click", () => { if (valid() && index < steps.length - 1) show(index + 1, false); });
  prev.addEventListener("click", () => { if (index > 0) show(index - 1, true); });
  // Pressing Enter inside a field moves on instead of submitting early.
  wizard.addEventListener("keydown", (event) => {
    if (event.key === "Enter" && event.target.tagName === "INPUT" && index < steps.length - 1) { event.preventDefault(); next.click(); }
  });
  // If the server sends the form back with an error, jump to the step that has it.
  const failed = steps.findIndex((step) => step.querySelector("[aria-invalid='true'], .step-error:not([hidden])"));
  show(failed > 0 ? failed : 0, false);
  window.scrollTo(0, 0);
})();
