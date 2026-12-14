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
 * and leave the page untouched, so they are never intercepted. Without
 * JavaScript all forms work unchanged (progressive enhancement, AE-20).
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

/*
 * PraxisRecall: automatic update of the calendar (US-13 AK 3 and 4).
 *
 * Every 15 seconds the calendar table is requested again and replaced
 * if it changed, so changes of other workstations appear within 30
 * seconds. The server treats the request as passive: it does not count
 * as activity and does not extend the session (NFA-05). If the session
 * has ended, the server answers with the login page, which is shown.
 */
(() => {
  "use strict";

  const INTERVAL = 15000;
  const find = () => document.getElementById("kalender-raster");
  if (find() === null) {
    return;
  }

  const refresh = async () => {
    const current = find();
    if (current === null || document.hidden) {
      return;
    }
    try {
      const response = await fetch(current.dataset.refreshUrl, {
        credentials: "same-origin",
        headers: { "X-Requested-With": "fetch" },
      });
      if (response.redirected) {
        window.location.assign(response.url);
        return;
      }
      if (!response.ok) {
        return;
      }
      const page = new DOMParser().parseFromString(
        await response.text(),
        "text/html"
      );
      const next = page.getElementById("kalender-raster");
      if (next !== null && next.innerHTML !== current.innerHTML) {
        current.replaceWith(next);
      }
    } catch (error) {
      /* Network problems: the next attempt follows in 15 seconds. */
    }
  };

  window.setInterval(refresh, INTERVAL);
})();

/*
 * PraxisRecall: keyboard support of the side panels (D08).
 *
 * Escape closes an open side panel through its close link, so that the
 * warning before unsaved changes still applies. Enter in a field with
 * data-enter clicks the button named there, e.g. the patient search.
 * The first form field of a side panel receives the focus.
 */
(() => {
  "use strict";

  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape" && !document.querySelector("dialog[open]")) {
      const close = document.querySelector("[data-panel-close]");
      if (close !== null) {
        event.preventDefault();
        close.click();
      }
    }
    if (event.key === "Enter" && event.target.matches("[data-enter]")) {
      const button = document.getElementById(event.target.dataset.enter);
      if (button !== null) {
        event.preventDefault();
        button.click();
      }
    }
  });

  const panel = document.querySelector(".side-panel");
  if (panel !== null && !panel.contains(document.activeElement)) {
    const target =
      panel.querySelector("[aria-invalid='true']") ||
      panel.querySelector(
        "input:not([type='hidden']):not([tabindex='-1']), select, textarea"
      ) ||
      panel.querySelector("button:not([tabindex='-1']), a[href]");
    if (target !== null) {
      target.focus();
    }
  }
})();

/*
 * PraxisRecall: proposed duration of an appointment (D08, AE-26).
 *
 * Choosing a kind of appointment sets the duration proposed for it,
 * unless the person has already chosen a different duration herself.
 */
(() => {
  "use strict";

  const form = document.querySelector("form[data-kind-minutes]");
  const kind = form && form.querySelector("select[name='kind']");
  const minutes = form && form.querySelector("select[name='minutes']");
  if (kind === null || minutes === null) {
    return;
  }
  const proposed = JSON.parse(form.dataset.kindMinutes);
  let previous = kind.value;
  let chosen = false;

  minutes.addEventListener("change", () => {
    chosen = true;
  });
  kind.addEventListener("change", () => {
    const untouched =
      previous === "" || minutes.value === String(proposed[previous]);
    if (!chosen && untouched && proposed[kind.value] !== undefined) {
      minutes.value = String(proposed[kind.value]);
    }
    previous = kind.value;
  });
})();

/*
 * PraxisRecall: filters that apply at once (D07).
 *
 * In forms with data-auto-submit, choosing another entry of a list
 * shows the result directly, so the page never shows a selection that
 * differs from the content below it. The button marked
 * data-auto-submit-button is then not needed and hidden; without
 * JavaScript it remains (AE-20). If the entry was chosen with the
 * keyboard, the list has the focus again after the new page has
 * loaded, so work with the keyboard can go on.
 */
(() => {
  "use strict";

  const KEY = "praxisrecall-filter-focus";
  const forms = document.querySelectorAll("form[data-auto-submit]");

  forms.forEach((form) => {
    form.querySelectorAll("[data-auto-submit-button]").forEach((button) => {
      button.hidden = true;
    });
    form.querySelectorAll("select").forEach((select) => {
      const shown = select.value;
      let pointer = false;
      select.addEventListener("pointerdown", () => {
        pointer = true;
      });
      select.addEventListener("keydown", () => {
        pointer = false;
      });
      select.addEventListener("change", () => form.requestSubmit());
      form.addEventListener("submit", (event) => {
        if (event.defaultPrevented || pointer) {
          return;
        }
        try {
          window.sessionStorage.setItem(KEY, select.id);
        } catch (error) {
          /* The focus is a convenience; without storage it is lost. */
        }
      });
      /* If the person keeps unsaved changes instead, the list shows
         the entry of the page again. */
      const dialog = document.getElementById("ungespeichert");
      if (dialog !== null) {
        dialog.addEventListener("close", () => {
          select.value = shown;
        });
      }
    });
  });

  try {
    const id = window.sessionStorage.getItem(KEY);
    window.sessionStorage.removeItem(KEY);
    const element = id ? document.getElementById(id) : null;
    if (element !== null) {
      element.focus();
    }
  } catch (error) {
    /* Without storage the focus stays at the beginning of the page. */
  }
})();

/*
 * PraxisRecall: separators in date and time fields (Ä-31).
 *
 * In fields with data-format="date" or data-format="time", the dots of
 * a date (TT.MM.JJJJ) and the colon of a time (HH:MM) appear while the
 * digits are typed: 09122026 becomes 09.12.2026 and 0830 becomes 08:30.
 * A first digit that can only begin a one-digit day, month or hour
 * gets a leading zero (4 becomes 04.), and so does a part that is
 * closed early with a separator (1. becomes 01.). Typed separators are
 * accepted, also as comma, hyphen, slash or space; a pasted date such
 * as 2026-12-09 is turned around. Deleting is never undone, and typing
 * inside the text is left as it is. Without JavaScript the fields work
 * as before, and the server checks every value (AE-20).
 */
(() => {
  "use strict";

  /* Parts of a value: its digits and the largest first digit of a
     two-digit part that may be closed early (day 0-3, month 0-1, hour
     0-2). Year and minutes are the last parts and never padded. */
  const FORMATS = {
    date: {
      separator: ".",
      accepted: /[.,\-/\s]/,
      parts: [
        { length: 2, highestFirst: "3" },
        { length: 2, highestFirst: "1" },
        { length: 4 },
      ],
    },
    time: {
      separator: ":",
      accepted: /[:.,\s]/,
      parts: [{ length: 2, highestFirst: "2" }, { length: 2 }],
    },
  };
  const ISO_DATE = /^(\d{4})-(\d{2})-(\d{2})$/;
  const FORMATTABLE = /^[\d\s.,:/-]*$/;

  /* Return the value with separators; other text stays as typed. */
  const format = (kind, value) => {
    const spec = FORMATS[kind];
    const iso = kind === "date" ? ISO_DATE.exec(value) : null;
    if (iso !== null) {
      return `${iso[3]}.${iso[2]}.${iso[1]}`;
    }
    if (!FORMATTABLE.test(value)) {
      return value;
    }
    const last = spec.parts.length - 1;
    let result = "";
    let digits = "";
    let index = 0;
    for (const char of value) {
      if (index > last) {
        break;
      }
      const part = spec.parts[index];
      const early = Boolean(part.highestFirst);
      if (char >= "0" && char <= "9") {
        digits += char;
        if (early && digits.length === 1 && char > part.highestFirst) {
          digits = `0${char}`;
        }
        if (digits.length === part.length) {
          result += index < last ? digits + spec.separator : digits;
          digits = "";
          index += 1;
        }
      } else if (early && digits !== "" && spec.accepted.test(char)) {
        result += digits.padStart(part.length, "0") + spec.separator;
        digits = "";
        index += 1;
      }
    }
    return result + digits;
  };

  document.addEventListener("input", (event) => {
    const input = event.target;
    if (
      !(input instanceof HTMLInputElement) ||
      !(input.dataset.format in FORMATS) ||
      !(event.inputType || "").startsWith("insert") ||
      input.selectionStart !== input.value.length
    ) {
      return;
    }
    const formatted = format(input.dataset.format, input.value);
    if (formatted !== input.value) {
      input.value = formatted;
      input.setSelectionRange(formatted.length, formatted.length);
    }
  });
})();

/*
 * PraxisRecall: printing the medication plan (US-26).
 *
 * Buttons with data-print are hidden without JavaScript, because only a
 * script can open the print dialog; the page names the keyboard
 * shortcut instead (AE-20). In the dialog the browser offers paper or
 * saving as PDF (AE-37).
 */
(() => {
  "use strict";

  document.querySelectorAll("button[data-print]").forEach((button) => {
    button.hidden = false;
    button.addEventListener("click", () => window.print());
  });
})();

/*
 * PraxisRecall: keyboard shortcuts of the navigation (Ä-05, AE-38).
 *
 * Elements with data-shortcut open on their key, e.g. K the calendar.
 * A key counts as shortcut only if no field or list has the focus, no
 * dialog is open and neither Ctrl, Alt nor the Windows key is held, so
 * typing and the shortcuts of Windows and the browser stay unchanged.
 * Escape leaves a field and keeps its text, e.g. the search field that
 * has the focus when the patient search opens; then the keys work
 * again. In a side panel Escape still closes the panel. The shortcut
 * clicks the link, so the warning before unsaved changes applies as
 * with the mouse. The server writes data-shortcut only for persons who
 * keep the shortcuts switched on (WCAG 2.2, 2.1.4).
 */
(() => {
  "use strict";

  const targets = new Map(
    Array.from(document.querySelectorAll("[data-shortcut]")).map(
      (element) => [element.dataset.shortcut, element]
    )
  );
  if (targets.size === 0) {
    return;
  }

  /* True if the element itself takes the typed characters. */
  const takesKeys = (element) =>
    element instanceof HTMLElement &&
    (element.isContentEditable ||
      element.matches("input, select, textarea"));

  document.addEventListener("keydown", (event) => {
    if (
      event.key === "Escape" &&
      takesKeys(event.target) &&
      document.querySelector("[data-panel-close], dialog[open]") === null
    ) {
      event.preventDefault();
      event.target.blur();
      return;
    }
    if (
      event.defaultPrevented ||
      event.repeat ||
      event.isComposing ||
      event.ctrlKey ||
      event.altKey ||
      event.metaKey ||
      takesKeys(event.target) ||
      document.querySelector("dialog[open]") !== null
    ) {
      return;
    }
    const target = targets.get(event.key.toLowerCase());
    if (target !== undefined) {
      event.preventDefault();
      target.click();
    }
  });
})();
