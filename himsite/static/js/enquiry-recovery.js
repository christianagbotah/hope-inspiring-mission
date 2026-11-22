/* Bring keyboard and mobile visitors to the original form's error summary.
   Runs only on invalid form responses; never reads, stores or sends field values. */
(() => {
  const summary = document.getElementById("enquiry-errors");
  if (!summary) return;
  summary.focus({ preventScroll: true });
  summary.scrollIntoView({ behavior: "auto", block: "center" });
})();
