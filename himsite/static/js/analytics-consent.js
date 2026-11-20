/* Google Analytics is intentionally not requested before explicit opt-in.
 * No measurement ID is shipped unless configured in authorized Wagtail settings.
 */
(() => {
  "use strict";

  const banner = document.getElementById("him-analytics-consent");
  if (!banner) return;
  const measurementId = banner.dataset.measurementId || "";
  if (!/^G-[A-Z0-9]{7,15}$/.test(measurementId)) return;

  const preferences = document.getElementById("him-analytics-preferences");
  const accept = banner.querySelector("[data-him-analytics-accept]");
  const decline = banner.querySelector("[data-him-analytics-decline]");
  const storageKey = "hope-analytics-consent-v1";

  const readChoice = () => {
    try { return localStorage.getItem(storageKey); }
    catch (_) { return null; }
  };

  const saveChoice = (choice) => {
    try { localStorage.setItem(storageKey, choice); }
    catch (_) { /* consent won't persist if storage is blocked */ }
  };

  function loadAnalytics() {
    if (window.himGA4Loaded) return;
    window.himGA4Loaded = true;
    window.dataLayer = window.dataLayer || [];
    window.gtag = function () { window.dataLayer.push(arguments); };
    window.gtag("js", new Date());
    window.gtag("config", measurementId, {
      anonymize_ip: true,
      allow_google_signals: false,
      allow_ad_personalization_signals: false
    });

    const script = document.createElement("script");
    script.async = true;
    script.src = "https://www.googletagmanager.com/gtag/js?id=" + encodeURIComponent(measurementId);
    script.referrerPolicy = "strict-origin-when-cross-origin";
    document.head.appendChild(script);
  }

  function choose(choice) {
    saveChoice(choice);
    banner.hidden = true;
    if (choice === "accepted") {
      loadAnalytics();
    } else if (window.himGA4Loaded) {
      // Unload a previously accepted session. The reload has no new GA call.
      window.location.reload();
    }
  }

  if (preferences) {
    preferences.hidden = false;
    preferences.addEventListener("click", () => {
      banner.hidden = false;
      accept.focus();
    });
  }
  accept.addEventListener("click", () => choose("accepted"));
  decline.addEventListener("click", () => choose("declined"));

  const selected = readChoice();
  if (selected === "accepted") {
    loadAnalytics();
  } else if (selected !== "declined") {
    banner.hidden = false;
  }
})();
