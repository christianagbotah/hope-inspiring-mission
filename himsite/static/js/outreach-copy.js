(() => {
  "use strict";
  const status = document.getElementById("him-outreach-copy-status");
  document.addEventListener("click", async (event) => {
    const button = event.target.closest(".him-copy-link");
    if (!button) return;
    const value = button.dataset.copyUrl || "";
    if (!value || value.length > 2000) return;
    try {
      await navigator.clipboard.writeText(value);
      if (status) status.textContent = "Copied. You can paste it into an approved outreach message.";
    } catch (_err) {
      if (status) status.textContent = "Copy not available. Select the visible link or message instead.";
    }
  });
})();
