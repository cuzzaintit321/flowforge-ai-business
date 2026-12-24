document.querySelectorAll('[data-copyright-year]').forEach(function (el) {
    el.textContent = Math.max(2027, new Date().getFullYear());
});
