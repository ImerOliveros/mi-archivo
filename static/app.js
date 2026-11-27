// Reproducción continua: al terminar una canción, suena la siguiente sola.
// Funciona en la lista de reproducción y en el filtro de Música.
(function () {
  var audios = Array.prototype.slice.call(document.querySelectorAll("#grid audio"));
  if (!audios.length) return;

  function marcarActual(audio) {
    document.querySelectorAll(".tarjeta.sonando").forEach(function (t) {
      t.classList.remove("sonando");
    });
    var tarjeta = audio.closest(".tarjeta");
    if (tarjeta) tarjeta.classList.add("sonando");
  }

  audios.forEach(function (audio, i) {
    audio.addEventListener("play", function () {
      // Solo suena una a la vez
      audios.forEach(function (otro) {
        if (otro !== audio && !otro.paused) otro.pause();
      });
      marcarActual(audio);
    });
    audio.addEventListener("ended", function () {
      var siguiente = audios[i + 1];
      if (siguiente) {
        siguiente.play().catch(function () {});
        siguiente.scrollIntoView({ behavior: "smooth", block: "center" });
      }
    });
  });

  var btn = document.getElementById("reproducir-lista");
  if (btn) {
    btn.addEventListener("click", function () {
      audios[0].play().catch(function () {});
      audios[0].scrollIntoView({ behavior: "smooth", block: "center" });
    });
  }
})();
