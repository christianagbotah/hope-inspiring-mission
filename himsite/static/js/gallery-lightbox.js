(function () {
  'use strict';
  var gallery = document.getElementById('gallery-lightbox');
  var links = Array.prototype.slice.call(document.querySelectorAll('[data-gallery-open]'));
  if (!gallery || !links.length || typeof gallery.showModal !== 'function') return;
  var image = gallery.querySelector('.gallery-lightbox-image');
  var caption = gallery.querySelector('.gallery-lightbox-caption');
  var count = gallery.querySelector('.gallery-lightbox-count');
  var prev = gallery.querySelector('[data-gallery-prev]');
  var next = gallery.querySelector('[data-gallery-next]');
  var close = gallery.querySelector('[data-gallery-close]');
  var index = 0;
  var startX = null;
  var opener = null;
  var loaded = Object.create(null);
  function render(n) {
    index = (n + links.length) % links.length;
    var link = links[index];
    var label = link.getAttribute('data-gallery-caption') || '';
    image.alt = label;
    image.src = link.href;
    caption.textContent = label;
    count.textContent = 'Photograph ' + (index + 1) + ' of ' + links.length;
    if (links.length === 1) {
      prev.hidden = true;
      next.hidden = true;
    }
    loaded[index] = true;
    // Warm the next image only after an intentional opening.
    var nextIndex = (index + 1) % links.length;
    if (links.length > 1 && !loaded[nextIndex]) {
      var warming = new Image();
      warming.src = links[nextIndex].href;
      loaded[nextIndex] = true;
    }
  }
  links.forEach(function (link, n) {
    link.addEventListener('click', function (event) {
      event.preventDefault();
      opener = link;
      render(n);
      if (!gallery.open) gallery.showModal();
      close.focus();
      document.body.classList.add('gallery-dialog-open');
    });
  });
  prev.addEventListener('click', function () { render(index - 1); });
  next.addEventListener('click', function () { render(index + 1); });
  close.addEventListener('click', function () { gallery.close(); });
  gallery.addEventListener('close', function () {
    document.body.classList.remove('gallery-dialog-open');
    image.removeAttribute('src');
    if (opener) opener.focus();
  });
  gallery.addEventListener('click', function (event) {
    if (event.target === gallery) gallery.close();
  });
  gallery.addEventListener('keydown', function (event) {
    if (event.key === 'ArrowLeft') { event.preventDefault(); render(index - 1); }
    if (event.key === 'ArrowRight') { event.preventDefault(); render(index + 1); }
  });
  image.addEventListener('touchstart', function (event) {
    if (event.touches.length === 1) startX = event.touches[0].clientX;
  }, {passive: true});
  image.addEventListener('touchend', function (event) {
    if (startX === null || !event.changedTouches.length) return;
    var delta = event.changedTouches[0].clientX - startX;
    startX = null;
    if (Math.abs(delta) > 55) render(index + (delta < 0 ? 1 : -1));
  }, {passive: true});
})();
