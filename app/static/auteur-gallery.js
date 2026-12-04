(() => {
  const gallery = document.querySelector("[data-auteur-gallery]");
  if (!gallery) return;

  const stage = gallery.querySelector("[data-auteur-gallery-stage]");
  const strip = gallery.querySelector("[data-auteur-gallery-strip]");
  const sound = gallery.querySelector("[data-auteur-gallery-sound]");
  const status = gallery.querySelector("[data-auteur-gallery-status]");
  const choices = [...gallery.querySelectorAll("[data-auteur-gallery-choice]")];
  const templates = new Map(
    [...gallery.querySelectorAll("[data-auteur-gallery-template]")]
      .map(template => [template.dataset.auteurGalleryTemplate, template])
  );
  const reduced = matchMedia("(prefers-reduced-motion: reduce)");
  const forcedColors = matchMedia("(forced-colors: active)");
  const supportsMask = globalThis.CSS?.supports("clip-path", "polygon(0 0, 100% 0, 100% 100%)");
  let running = [];
  let outgoing = null;
  let audio = null;

  function stopMotion() {
    for (const animation of running) animation.cancel();
    running = [];
    outgoing?.remove();
    outgoing = null;
  }

  function play(element, frames, duration) {
    if (!element?.animate) return null;
    const animation = element.animate(frames, {
      duration,
      easing: "cubic-bezier(.2,.75,.2,1)",
      fill: "backwards",
    });
    running.push(animation);
    return animation;
  }

  function projectorTick() {
    if (!sound || sound.getAttribute("aria-pressed") !== "true" || audio?.state !== "running" || document.hidden) return;
    const oscillator = audio.createOscillator();
    const volume = audio.createGain();
    const now = audio.currentTime;
    oscillator.type = "triangle";
    oscillator.frequency.setValueAtTime(158, now);
    oscillator.frequency.exponentialRampToValueAtTime(59, now + .065);
    volume.gain.setValueAtTime(.001, now);
    volume.gain.linearRampToValueAtTime(.047, now + .007);
    volume.gain.exponentialRampToValueAtTime(.001, now + .075);
    oscillator.connect(volume);
    volume.connect(audio.destination);
    oscillator.onended = () => {
      oscillator.disconnect();
      volume.disconnect();
    };
    oscillator.start(now);
    oscillator.stop(now + .08);
  }

  async function uncover(visual, panel) {
    const image = visual.querySelector("img");
    try {
      await image.decode();
    } catch {
      if (stage.firstElementChild === panel) {
        visual.hidden = true;
        stopMotion();
      }
      return;
    }
    if (stage.firstElementChild !== panel) return;
    delete visual.dataset.auteurGalleryDecoding;
    if (reduced.matches || forcedColors.matches || document.hidden) {
      stopMotion();
      return;
    }
    const cut = supportsMask && outgoing
      ? play(visual, [
          {
            clipPath: "polygon(46% 41%, 54% 41%, 59% 46%, 59% 54%, 54% 59%, 46% 59%, 41% 54%, 41% 46%)",
            transform: "scale(1.035)",
          },
          {clipPath: "polygon(0 0, 100% 0, 100% 0, 100% 100%, 100% 100%, 0 100%, 0 100%, 0 0)", transform: "none"},
        ], 430)
      : play(visual, [{opacity: .6, transform: "scale(1.018)"}, {opacity: 1, transform: "none"}], 320);
    const carried = outgoing;
    if (cut && carried) {
      const clear = () => {
        carried.remove();
        if (outgoing === carried) outgoing = null;
      };
      cut.finished.then(clear, clear);
    } else if (carried) {
      carried.remove();
      outgoing = null;
    }
  }

  function project(choice) {
    const id = choice.dataset.auteurGalleryChoice;
    const current = stage.firstElementChild;
    const template = templates.get(id);
    if (!template || current.dataset.filmId === id) return;

    const panel = document.importNode(template.content.firstElementChild, true);
    const visual = panel.querySelector("[data-auteur-gallery-visual]");
    const nextImage = visual?.querySelector("img");
    if (nextImage) {
      nextImage.loading = "eager";
      nextImage.fetchPriority = "high";
    }
    const previous = current.querySelector("[data-auteur-gallery-visual] img");
    const usable = visual && previous?.complete && previous.naturalWidth;
    const carried = usable ? previous : outgoing?.querySelector("img");
    const canAnimate = !reduced.matches && !forcedColors.matches && !document.hidden;
    stopMotion();
    stage.replaceChildren(panel);

    for (const button of choices) button.setAttribute("aria-pressed", String(button === choice));
    status.textContent = panel.querySelector("h3").textContent;
    projectorTick();

    if (visual && canAnimate && carried) {
      outgoing = document.createElement("div");
      outgoing.className = "auteur-gallery-visual auteur-gallery-visual--outgoing";
      outgoing.append(carried);
      visual.dataset.auteurGalleryDecoding = "";
      visual.before(outgoing);
    }
    if (visual) void uncover(visual, panel);
    if (canAnimate) {
      play(panel.querySelector(".auteur-gallery-cartel h3"), [
        {opacity: .64, transform: "translateY(7px)"},
        {opacity: 1, transform: "none"},
      ], 335);
    }
  }

  if (strip && choices.length > 1 && choices.every(choice => templates.has(choice.dataset.auteurGalleryChoice))) {
    for (const choice of choices) choice.addEventListener("click", () => project(choice));
    strip.hidden = false;
  }

  const Audio = globalThis.AudioContext ?? globalThis.webkitAudioContext;
  if (Audio && sound && !strip.hidden) {
    sound.hidden = false;
    sound.addEventListener("click", async () => {
      if (sound.getAttribute("aria-pressed") === "true") {
        sound.setAttribute("aria-pressed", "false");
        return;
      }
      sound.disabled = true;
      try {
        audio ??= new Audio();
        await audio.resume();
        sound.setAttribute("aria-pressed", String(audio.state === "running"));
        projectorTick();
      } catch {
        sound.setAttribute("aria-pressed", "false");
      } finally {
        sound.disabled = false;
      }
    });
  }

  const firstFrame = stage.querySelector("[data-auteur-gallery-visual] img");
  if (firstFrame) {
    const hideFrame = () => { firstFrame.closest("[data-auteur-gallery-visual]").hidden = true; };
    if (firstFrame.complete && !firstFrame.naturalWidth) hideFrame();
    else firstFrame.addEventListener("error", hideFrame, {once: true});
  }
  document.addEventListener("visibilitychange", () => { if (document.hidden) stopMotion(); });
  window.addEventListener("pagehide", stopMotion);
  reduced.addEventListener("change", stopMotion);
  forcedColors.addEventListener("change", stopMotion);
})();
