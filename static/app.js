// Reproducción continua: al terminar una canción, suena la siguiente sola.
// Funciona en la lista de reproducción y en el filtro de Música.
// Aleatorio: la siguiente es una al azar. Repetir: al terminar la última,
// vuelve a empezar desde la primera.
(function () {
  var audios = Array.prototype.slice.call(document.querySelectorAll("#grid audio"));
  if (!audios.length) return;

  var aleatorio = false;
  var repetir = false;

  function marcarActual(audio) {
    document.querySelectorAll(".tarjeta.sonando").forEach(function (t) {
      t.classList.remove("sonando");
    });
    var tarjeta = audio.closest(".tarjeta");
    if (tarjeta) tarjeta.classList.add("sonando");
  }

  function siguienteAudio(i) {
    if (aleatorio && audios.length > 1) {
      var j = i;
      while (j === i) j = Math.floor(Math.random() * audios.length);
      return audios[j];
    }
    if (i + 1 < audios.length) return audios[i + 1];
    if (repetir) return audios[0];
    return null;
  }

  function sonar(audio) {
    if (!audio) return;
    audio.play().catch(function () {});
    audio.scrollIntoView({ behavior: "smooth", block: "center" });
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
      sonar(siguienteAudio(i));
    });
  });

  var btn = document.getElementById("reproducir-lista");
  if (btn) {
    btn.addEventListener("click", function () {
      var primero = aleatorio && audios.length > 1
        ? audios[Math.floor(Math.random() * audios.length)]
        : audios[0];
      sonar(primero);
    });
  }

  var btnAleatorio = document.getElementById("btn-aleatorio");
  if (btnAleatorio) {
    btnAleatorio.addEventListener("click", function () {
      aleatorio = !aleatorio;
      btnAleatorio.classList.toggle("activo", aleatorio);
      btnAleatorio.textContent = aleatorio ? "🔀 Aleatorio: sí" : "🔀 Aleatorio";
    });
  }

  var btnRepetir = document.getElementById("btn-repetir");
  if (btnRepetir) {
    btnRepetir.addEventListener("click", function () {
      repetir = !repetir;
      btnRepetir.classList.toggle("activo", repetir);
      btnRepetir.textContent = repetir ? "↻ Repetir: sí" : "↻ Repetir";
    });
  }
})();

// Arrastrar y soltar: suelta archivos sobre la zona de subida y quedan
// listos en el campo de archivos, sin buscarlos uno por uno.
(function () {
  var zona = document.getElementById("zona-subir");
  if (!zona) return;
  var input = document.getElementById("input-archivos");
  var contador = document.getElementById("contador-archivos");
  if (!input) return;

  function mostrarCantidad(n) {
    if (contador) {
      contador.textContent = n ? n + (n === 1 ? " archivo listo para subir" : " archivos listos para subir") : "";
    }
  }

  input.addEventListener("change", function () {
    mostrarCantidad(input.files.length);
  });

  ["dragenter", "dragover"].forEach(function (evento) {
    zona.addEventListener(evento, function (e) {
      e.preventDefault();
      zona.classList.add("arrastrando");
    });
  });
  ["dragleave", "drop"].forEach(function (evento) {
    zona.addEventListener(evento, function (e) {
      e.preventDefault();
      zona.classList.remove("arrastrando");
    });
  });
  zona.addEventListener("drop", function (e) {
    if (!e.dataTransfer || !e.dataTransfer.files.length) return;
    input.files = e.dataTransfer.files;
    mostrarCantidad(input.files.length);
  });
})();
