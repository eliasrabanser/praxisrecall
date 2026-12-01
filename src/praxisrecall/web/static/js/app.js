/*
 * PraxisRecall: warning before unsaved changes are discarded.
 *
 * Forms with the attribute data-unsaved-warning are watched. A form
 * counts as changed when its values differ from those at page load, or
 * from the start when it carries data-unsaved (the page shows entries
 * that failed validation and are not stored yet). Leaving the page
 * through a link or another form then opens the dialog #ungespeichert;
 * reloading, closing the tab or the back button show the warning of
 * the browser. Forms marked data-download (the export) start a download
 * and leave the page untouched, so they are never intercepted. Without JavaScript all forms work unchanged
 * (progressive enhancement, AE-20).
 */
(() => {
  "use strict";

  const forms = Array.from(
    document.querySelectorAll("form[data-unsaved-warning]")
  );
  const dialog = document.getElementById("ungespeichert");
  if (forms.length === 0 || dialog === null) {
    return;
  }

  /* Serialize the values of a form for comparison. */
  const serialize = (form) =>
    new URLSearchParams(new FormData(form)).toString();

  const initial = new Map(
    forms.map((form) => [
      form,
      form.hasAttribute("data-unsaved") ? null : serialize(form),
    ])
  );
  let leaving = false;
  let pending = null;

  /* True if any watched form holds values that are not saved. */
  const isDirty = () =>
    forms.some((form) => initial.get(form) !== serialize(form));

  /* Open the dialog; proceed() runs if the changes are discarded. */
  const ask = (proceed) => {
    pending = proceed;
    dialog.showModal();
  };

  forms.forEach((form) => {
    form.addEventListener("submit", () => {
      leaving = true;
    });
  });

  window.addEventListener("beforeunload", (event) => {
    if (!leaving && isDirty()) {
      event.preventDefault();
      event.returnValue = "";
    }
  });

  document.addEventListener("click", (event) => {
    const link = event.target.closest("a[href]");
    if (link === null || leaving || event.defaultPrevented) {
      return;
    }
    const opensElsewhere =
      event.button !== 0 ||
      event.ctrlKey ||
      event.metaKey ||
      event.shiftKey ||
      event.altKey ||
      (link.target && link.target !== "_self");
    if (opensElsewhere || link.getAttribute("href").startsWith("#")) {
      return;
    }
    if (isDirty()) {
      event.preventDefault();
      ask(() => window.location.assign(link.href));
    }
  });

  document.addEventListener(
    "submit",
    (event) => {
      const form = event.target;
      const download = form.hasAttribute("data-download");
      if (forms.includes(form) || download || leaving || !isDirty()) {
        return;
      }
      event.preventDefault();
      ask(() => form.submit());
    },
    true
  );

  dialog.addEventListener("click", (event) => {
    const choice = event.target.closest("[data-dialog]");
    if (choice === null) {
      return;
    }
    const proceed = pending;
    pending = null;
    dialog.close();
    if (choice.dataset.dialog === "verwerfen" && proceed !== null) {
      leaving = true;
      proceed();
    }
  });

  dialog.addEventListener("cancel", () => {
    pending = null;
  });
})();
