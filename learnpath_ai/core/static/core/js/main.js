document.addEventListener('DOMContentLoaded', function () {
  var toggle = document.querySelector('.menu-toggle');
  var sidebar = document.querySelector('.sidebar');
  if (toggle && sidebar) {
    toggle.addEventListener('click', function () {
      sidebar.classList.toggle('open');
    });
  }

  // Auto-dismiss flash messages after a few seconds
  document.querySelectorAll('.alert').forEach(function (el, i) {
    setTimeout(function () {
      el.style.transition = 'opacity 0.4s ease';
      el.style.opacity = '0';
      setTimeout(function () { el.remove(); }, 400);
    }, 5000 + i * 300);
  });
});


// "See it" buttons (home page): open the real screenshot in a popup. Without JavaScript the link opens the image.
(function () {
  var dialog = document.getElementById('shot-dialog');
  if (!dialog || typeof dialog.showModal !== 'function') return;
  document.querySelectorAll('.js-open-shot').forEach(function (link) {
    link.addEventListener('click', function (e) {
      e.preventDefault();
      document.getElementById('shot-title').textContent = link.getAttribute('data-title');
      document.getElementById('shot-tag').textContent = link.getAttribute('data-tag');
      var img = document.getElementById('shot-img');
      img.src = link.getAttribute('href'); img.alt = link.getAttribute('data-title') + ' screen';
      var go = document.getElementById('shot-login');
      go.href = link.getAttribute('data-login'); go.textContent = link.getAttribute('data-cta') + ' →';
      dialog.showModal();
    });
  });
  document.getElementById('shot-close').addEventListener('click', function () { dialog.close(); });
  dialog.addEventListener('click', function (e) { if (e.target === dialog) dialog.close(); });
})();
