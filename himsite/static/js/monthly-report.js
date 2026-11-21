(() => {
  "use strict";
  const control = document.getElementById("him-report-print");
  if (control) {
    control.addEventListener("click", () => window.print());
  }
})();
