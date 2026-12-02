(() => {
  const panel = document.querySelector("[data-inventory-camera]");
  if (!panel || !navigator.mediaDevices?.getUserMedia) return;

  const input = document.querySelector("#scan-code");
  const start = panel.querySelector("[data-camera-start]");
  const stopButton = panel.querySelector("[data-camera-stop]");
  const status = panel.querySelector("[data-camera-status]");
  const video = panel.querySelector("video");
  const codeShape = /^(?:(?:CINEVAULT:COPY:)?[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}|[0-9]{13})$/i;
  let generation = 0;
  let stream;
  let controls;
  let timer;
  let loading;

  function stop(message = "") {
    const restoreFocus = Boolean(message) && document.activeElement === stopButton;
    generation += 1;
    clearTimeout(timer);
    controls?.stop();
    controls = undefined;
    stream?.getTracks().forEach(track => track.stop());
    stream = undefined;
    video.srcObject = null;
    video.hidden = true;
    stopButton.hidden = true;
    start.disabled = false;
    status.textContent = message;
    if (restoreFocus) start.focus();
  }

  function accept(value, current) {
    if (current !== generation || typeof value !== "string") return;
    if (!codeShape.test(value)) {
      status.textContent = "Ce code ne correspond pas à une copie CineVault ou à un EAN-13.";
      return;
    }
    input.value = value;
    stop("Code lu. Vérifiez-le et validez l’identification.");
    input.focus();
  }

  function loadReader() {
    if (!loading) {
      loading = new Promise((resolve, reject) => {
        const script = document.createElement("script");
        script.src = panel.dataset.reader;
        script.onload = () => {
          const Reader = globalThis.ZXingBrowser?.BrowserMultiFormatReader;
          if (Reader) resolve(Reader);
          else reject(new Error("Lecteur indisponible."));
        };
        script.onerror = () => reject(new Error("Lecteur indisponible."));
        document.head.append(script);
      }).catch(error => {
        loading = undefined;
        throw error;
      });
    }
    return loading;
  }

  async function nativeFormats() {
    try {
      return globalThis.BarcodeDetector ? await BarcodeDetector.getSupportedFormats() : [];
    } catch {
      return [];
    }
  }

  async function readNative(detector, current) {
    if (current !== generation) return;
    try {
      const results = await detector.detect(video);
      for (const result of results) {
        accept(result.rawValue, current);
        if (current !== generation) return;
      }
    } catch {
      if (current === generation) stop("Lecture caméra indisponible. Saisissez le code.");
      return;
    }
    if (current === generation) timer = setTimeout(() => readNative(detector, current), 140);
  }

  async function startCamera() {
    const current = ++generation;
    start.disabled = true;
    stopButton.hidden = false;
    status.textContent = "Autorisez la caméra pour lire le code.";
    try {
      const acquired = await navigator.mediaDevices.getUserMedia({
        audio: false, video: {facingMode: {ideal: "environment"}},
      });
      if (current !== generation) {
        acquired.getTracks().forEach(track => track.stop());
        return;
      }
      stream = acquired;
      acquired.getVideoTracks().forEach(track => track.addEventListener("ended", () => {
        if (current === generation) stop("Caméra arrêtée. Vous pouvez saisir le code.");
      }, {once: true}));
      const formats = await nativeFormats();
      if (current !== generation) return;
      video.hidden = false;
      status.textContent = "Placez le code dans le cadre.";
      if (formats.includes("qr_code") && formats.includes("ean_13")) {
        video.srcObject = acquired;
        await video.play();
        await readNative(new BarcodeDetector({formats: ["qr_code", "ean_13"]}), current);
      } else {
        const Reader = await loadReader();
        if (current !== generation) return;
        const reader = new Reader(undefined, {delayBetweenScanAttempts: 160});
        const running = await reader.decodeFromStream(acquired, video, (result, _error, active) => {
          if (current !== generation) {
            active.stop();
          } else if (result) {
            accept(result.getText(), current);
          }
        });
        if (current === generation) controls = running;
        else running.stop();
      }
    } catch (error) {
      if (current === generation) {
        stop(error.name === "NotAllowedError"
          ? "Autorisation caméra refusée. Vous pouvez saisir le code."
          : "Caméra indisponible. Vous pouvez saisir le code.");
      }
    }
  }

  panel.hidden = false;
  start.addEventListener("click", startCamera);
  stopButton.addEventListener("click", () => {
    stop("Caméra arrêtée.");
    start.focus();
  });
  window.addEventListener("pagehide", () => stop());
})();
