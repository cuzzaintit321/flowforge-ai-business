"use strict";

document.addEventListener("DOMContentLoaded", () => {
  document.querySelectorAll(".clickable-workflow").forEach((card) => {
    const openWorkflow = () => {
      const targetUrl = card.dataset.url;
      if (targetUrl && targetUrl.startsWith("/")) {
        window.location.assign(targetUrl);
      }
    };

    card.addEventListener("click", openWorkflow);
    card.addEventListener("keydown", (event) => {
      if (event.key === "Enter" || event.key === " ") {
        event.preventDefault();
        openWorkflow();
      }
    });
  });
});
