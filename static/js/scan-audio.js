// Gentle scanning sound, generated in the browser with the Web Audio API (no audio files, no services).
//   ScanAudio.start()     - call from the Analyse click; fades in a soft hum (about 12% volume)
//   ScanAudio.stop()      - fades out and releases every audio resource; safe to call many times
//   ScanAudio.complete()  - stops the hum and plays one short, soft two-note tone
// The sound never blocks or delays analysis: every call is wrapped so a blocked or missing audio device is ignored.
(function () {
  const KEY = "fs-scan-sound";
  const VOLUME = 0.12;                       // master level while scanning
  const reduced = () => window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  const Context = window.AudioContext || window.webkitAudioContext;
  let run = null;                            // the one running hum, or null: this is what prevents overlapping sounds

  function enabled() {
    let saved = null;
    try { saved = localStorage.getItem(KEY); } catch (e) { /* storage blocked */ }
    if (saved === "on") return true;
    if (saved === "off") return false;
    return !reduced();                       // people who asked for less motion get no sound unless they switch it on
  }
  function setEnabled(on) {
    try { localStorage.setItem(KEY, on ? "on" : "off"); } catch (e) { /* ignore */ }
    if (!on) stop();
  }

  function release(r) {
    try { r.nodes.forEach((n) => { try { n.stop && n.stop(); } catch (e) { /* already stopped */ } try { n.disconnect(); } catch (e) { /* ignore */ } }); } catch (e) { /* ignore */ }
    try { r.ctx.close(); } catch (e) { /* ignore */ }
  }

  function start() {
    if (run || !Context || !enabled()) return false;
    try {
      const ctx = new Context();
      if (ctx.state === "suspended" && ctx.resume) ctx.resume().catch(() => {});   // allowed: we are inside a click
      const master = ctx.createGain();
      master.gain.setValueAtTime(0, ctx.currentTime);
      master.gain.linearRampToValueAtTime(VOLUME, ctx.currentTime + 0.5);          // fade in
      const filter = ctx.createBiquadFilter();
      filter.type = "lowpass"; filter.frequency.value = 900; filter.Q.value = 3;
      filter.connect(master); master.connect(ctx.destination);
      // two soft, slightly detuned tones, a slow filter sweep and a gentle pulse: a quiet "scanner" hum
      const a = ctx.createOscillator(), b = ctx.createOscillator();
      a.type = "sine"; a.frequency.value = 196; b.type = "triangle"; b.frequency.value = 294.6;
      const mix = ctx.createGain(); mix.gain.value = 0.7;
      a.connect(mix); b.connect(mix); mix.connect(filter);
      const sweep = ctx.createOscillator(), sweepDepth = ctx.createGain();
      sweep.frequency.value = 0.42; sweepDepth.gain.value = 420;                     // follows the moving scan line
      sweep.connect(sweepDepth); sweepDepth.connect(filter.frequency);
      const pulse = ctx.createOscillator(), pulseDepth = ctx.createGain();
      pulse.frequency.value = 2.4; pulseDepth.gain.value = 0.12;
      pulse.connect(pulseDepth); pulseDepth.connect(mix.gain);
      [a, b, sweep, pulse].forEach((o) => o.start());
      run = { ctx, master, nodes: [a, b, sweep, pulse, sweepDepth, pulseDepth, mix, filter, master] };
      return true;
    } catch (e) { run = null; return false; }     // audio failed: analysis carries on silently
  }

  function stop(fade) {
    const r = run;
    if (!r) return;
    run = null;                                    // a new scan may start straight away
    const seconds = fade === undefined ? 0.25 : fade;
    try {
      const t = r.ctx.currentTime;
      r.master.gain.cancelScheduledValues(t);
      r.master.gain.setValueAtTime(r.master.gain.value, t);
      r.master.gain.linearRampToValueAtTime(0, t + seconds);                           // fade out
    } catch (e) { /* ignore */ }
    setTimeout(() => release(r), seconds * 1000 + 60);
  }

  function complete() {
    const r = run;
    const wasPlaying = !!r;
    if (!r) return false;
    run = null;
    try {
      const ctx = r.ctx, t = ctx.currentTime;
      r.master.gain.cancelScheduledValues(t);
      r.master.gain.setValueAtTime(r.master.gain.value, t);
      r.master.gain.linearRampToValueAtTime(0, t + 0.15);
      [[659.25, 0.02], [880, 0.15]].forEach(([hz, at]) => {                            // two soft notes: E5 then A5
        const o = ctx.createOscillator(), g = ctx.createGain();
        o.type = "sine"; o.frequency.value = hz;
        g.gain.setValueAtTime(0, t + at);
        g.gain.linearRampToValueAtTime(0.1, t + at + 0.04);
        g.gain.exponentialRampToValueAtTime(0.0008, t + at + 0.2);
        o.connect(g); g.connect(ctx.destination); o.start(t + at); o.stop(t + at + 0.22);
        r.nodes.push(g, o);
      });
    } catch (e) { /* ignore */ }
    setTimeout(() => release(r), 900);
    return wasPlaying;
  }

  // The speaker button on the scanning screen.
  function bindButton(button) {
    if (!button) return;
    const text = typeof __ === "function" ? __ : (s) => s;
    const paint = () => {
      const on = enabled();
      button.setAttribute("aria-pressed", on ? "true" : "false");
      button.setAttribute("aria-label", on ? text("Scanning sound is on. Press to turn it off.") : text("Scanning sound is off. Press to turn it on."));
      button.classList.toggle("is-muted", !on);
    };
    button.addEventListener("click", (event) => { event.preventDefault(); event.stopPropagation(); setEnabled(!enabled()); paint(); });
    paint();
  }
  document.addEventListener("DOMContentLoaded", () => bindButton(document.getElementById("scan-sound")));
  window.addEventListener("pagehide", () => stop(0));

  window.ScanAudio = { start, stop, complete, enabled, setEnabled, isPlaying: () => !!run };
})();
