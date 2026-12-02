export function createEditionMotion({ gsap, caseCue, title, metadata, onStateChange } = {}) {
  let activeTimeline = null;
  const targets = [caseCue, title, metadata].filter(Boolean);

  function cancel() {
    if (!activeTimeline) return;
    const timeline = activeTimeline;
    activeTimeline = null;
    timeline.revert();
    for (const element of targets) {
      if (element.getAttribute("style") === "") element.removeAttribute("style");
    }
    onStateChange?.("idle");
  }

  function play({ mode = "flat", direction = 1 } = {}) {
    cancel();
    if (typeof gsap?.timeline !== "function" || !caseCue || !title) return false;

    const dir = direction < 0 ? -1 : 1;
    const isVolume = mode === "volume";

    const timeline = gsap.timeline({
      defaults: { overwrite: "auto", lazy: false },
      onComplete() {
        if (activeTimeline === timeline) cancel();
      },
    });

    if (isVolume) {
      timeline.fromTo(
        caseCue,
        { y: 10, scale: 0.965, rotationY: dir * 9 },
        { y: 0, scale: 1, rotationY: 0, duration: 0.28, ease: "power3.out", force3D: true },
        0
      );
    } else {
      timeline.fromTo(
        caseCue,
        { y: 8, scale: 0.975 },
        { y: 0, scale: 1, duration: 0.24, ease: "power3.out", force3D: false },
        0
      );
    }

    timeline.fromTo(
      title,
      { y: 4, opacity: 0.72 },
      { y: 0, opacity: 1, duration: 0.2, ease: "power2.out" },
      0.015
    );

    if (metadata) {
      timeline.fromTo(
        metadata,
        { x: dir * 5, opacity: 0.78 },
        { x: 0, opacity: 1, duration: 0.26, ease: "power2.out" },
        0.025
      );
    }

    activeTimeline = timeline;
    onStateChange?.("running");
    return true;
  }

  return { play, cancel };
}
