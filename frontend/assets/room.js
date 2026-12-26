(() => {
  if (window.hearuInstalled) return;
  window.hearuInstalled = true;
  const reduced = matchMedia("(prefers-reduced-motion: reduce)");
  const byId = id => document.getElementById(id);
  function wavPreview(samples, rate) {
    // Keep fallback WAV recordings small enough for the 5 MB upload limit.
    const outputRate = Math.min(rate, 32000);
    const input = new Int16Array(samples.reduce((total, chunk) => total + chunk.length, 0));
    let offset = 0;
    for (const chunk of samples) {
      input.set(chunk, offset);
      offset += chunk.length;
    }
    const output = new Int16Array(Math.floor(input.length * outputRate / rate));
    for (let i = 0; i < output.length; i++) {
      const sourcePosition = i * rate / outputRate;
      const left = Math.floor(sourcePosition);
      const fraction = sourcePosition - left;
      const right = Math.min(left + 1, input.length - 1);
      output[i] = Math.round(input[left] * (1 - fraction) + input[right] * fraction);
    }
    const size = output.byteLength;
    const header = new DataView(new ArrayBuffer(44));
    function tag(offset, value) {
      Array.from(value).forEach((c, i) => header.setUint8(offset + i, c.charCodeAt(0)));
    }
    tag(0,"RIFF");
    header.setUint32(4, size + 36, true);
    tag(8,"WAVEfmt ");
    header.setUint32(16,16,true);
    header.setUint16(20,1,true);
    header.setUint16(22,1,true);
    header.setUint32(24,outputRate,true);
    header.setUint32(28,outputRate*2,true);
    header.setUint16(32,2,true);
    header.setUint16(34,16,true);
    tag(36,"data");
    header.setUint32(40,size,true);
    return new Blob([header,output], {type:"audio/wav"});
  }
  function shoot() {
    const star = byId("meteor");
    if (!star || reduced.matches) return;
    const x = .08 + Math.random() * .84;
    const y = .06 + Math.random() * .88;
    star.style.left = "calc(" + x * 100 + "% - 115px)";
    star.style.top = y * 100 + "%";
    const angle = (x > .5 ? 180 : 0) + (x > .5 !== (y > .5) ? -1 : 1) * (22 + Math.random()*26);
    const distance = Math.min(innerWidth*.55, 480) * (.65 + Math.random()*.35);
    const move = d => "rotate(" + angle + "deg) translateX(" + d + "px)";
    const duration = 1450 + Math.random()*1250;
    star.getAnimations().forEach(a => a.cancel());
    star.animate([{transform:move(0)}, {transform:move(distance)}], duration);
    star.animate([{opacity:0},{opacity:1,offset:.16},{opacity:.85,offset:.75},{opacity:0}],duration);
  }
  setTimeout(() => {
    shoot();
    setInterval(shoot, 3000);
  }, 800);
  reduced.onchange = () => byId("meteor")?.getAnimations().forEach(a => a.cancel());
  // J2000: https://github.com/ofrohn/d3-celestial/blob/master/data/constellations.lines.json
  // Olaf Frohn, BSD-3-Clause (d3-celestial-LICENSE.txt). Orthographic projection
  // centered on each figure's mean unit vector, north up, east left, uniform scale.
  const zodiac = [
    "9.56,4.00 69.87,29.90 88.55,46.45 90.44,56.00", // Ari
    "21.26,17.06 46.87,26.96 50.06,28.19 53.98,28.66 52.61,25.13 50.16,22.10 27.58,4.00|53.98,28.66 62.55,34.36 77.65,38.86 61.57,46.29|77.65,38.86 78.74,40.09 73.60,56.00", // Tau
    "77.74,28.85 72.73,29.20 59.38,22.71 42.82,8.92 29.37,4.00 22.26,14.04 27.63,17.48 36.76,31.31 46.88,35.34 64.11,46.36 59.35,56.00|36.76,31.31 37.70,46.17", // Gem
    "36.17,49.05 45.28,32.30 46.19,23.42 44.26,4.00|45.28,32.30 63.83,56.00", // Cnc
    "80.94,52.63 81.34,37.34 71.53,27.77 31.15,24.73 4.00,41.42 30.14,40.97 80.94,52.63|71.53,27.77 73.70,16.30 90.52,7.37 96.00,14.15", // Leo
    "96.00,16.16 93.92,26.13 79.34,31.20 68.14,32.83 53.34,41.40 45.44,53.09 19.18,42.39 5.74,41.71|57.30,6.91 60.86,22.65 68.14,32.83|53.34,41.40 40.37,31.03 26.36,26.55 4.00,25.86", // Vir
    "55.45,44.56 64.09,21.25 48.14,4.00 36.67,17.77 36.66,51.82 35.91,56.00|64.09,21.25 36.67,17.77", // Lib
    "75.12,18.32 75.07,10.48 72.89,4.00|75.07,10.48 64.02,16.10 59.78,17.75 56.41,21.63 49.35,35.24 48.62,43.72 47.58,53.42 40.40,55.63 30.10,56.00 24.88,50.20 26.64,47.46 29.93,42.69", // Sco
    "66.21,42.84 64.27,38.30 66.29,30.05 64.13,21.72 70.63,14.24|43.06,56.00 42.23,49.16 49.73,29.40 56.71,24.21 64.13,21.72|31.72,52.19 28.39,40.52 27.91,23.93 35.53,20.64 40.25,19.69 44.36,20.93 52.79,22.82 56.71,24.21 66.29,30.05 72.09,31.76 64.27,38.30 49.73,29.40 47.97,25.33 52.79,22.82 48.88,14.40 46.69,13.10 43.22,9.38 41.42,7.43 41.31,4.00|48.88,14.40 51.87,13.25 53.35,16.28 52.79,22.82", // Sgr
    "89.74,4.00 86.41,12.18 79.05,23.02 63.32,50.04 58.44,56.00 28.98,39.79 10.26,17.50 16.42,19.10 32.09,19.06 46.49,20.26 89.74,4.00", // Cap
    "96.00,30.57 93.55,29.27 73.38,20.71 54.65,8.63 45.80,10.94 41.80,7.92 38.16,8.15 28.71,24.87 15.08,28.81 21.03,55.17|73.38,20.71 54.01,38.79|54.65,8.63 48.46,25.18|41.80,7.92 43.78,4.83|13.96,53.07 15.08,28.81 4.00,48.49", // Aqr
    "32.83,13.71 34.39,4.00 30.84,8.87 32.83,13.71 33.42,20.14 24.14,30.29 17.42,41.48 9.76,52.89 13.47,52.33 18.92,48.36 23.98,47.37 31.49,44.95 36.41,44.48 42.95,45.13 65.61,46.24 74.39,48.22 79.67,46.57 83.07,48.23 84.55,52.02 80.32,56.00 73.57,55.36 71.57,52.29 74.39,48.22|84.55,52.02 90.24,50.65", // Psc
  ];
  let sign = Math.floor(Math.random() * zodiac.length);
  function drawSign() {
    const sky = byId("meteor")?.parentElement;
    if (!sky || reduced.matches) return;
    const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
    svg.setAttribute("viewBox", "0 0 100 60");
    svg.classList.add("zodiac");
    const index = sign++ % zodiac.length;
    const narrow = sky.clientWidth <= 700;
    svg.style.right = (3 + Math.random() * (narrow ? 3 : 14)) + "%";
    svg.style.top = (narrow ? [13, 75] : [15, 65, 39])[index % (narrow ? 2 : 3)] + "%";
    for (const branch of zodiac[index].split("|")) {
      const line = document.createElementNS(svg.namespaceURI, "polyline");
      line.setAttribute("points", branch);
      line.setAttribute("pathLength", "1");
      svg.append(line);
    }
    for (const point of new Set(zodiac[index].split(/[ |]/))) {
      const [x, y] = point.split(",");
      const dot = document.createElementNS(svg.namespaceURI, "circle");
      dot.setAttribute("cx", x);
      dot.setAttribute("cy", y);
      dot.setAttribute("r", 0.95);
      svg.append(dot);
    }
    sky.append(svg);
    setTimeout(() => svg.remove(), 8000);
  }
  drawSign();
  setInterval(drawSign, 9500);

  let current, dispose;
  function bind(orb) {
    const panel = orb.closest(".studio");
    const audio = byId("player"), clock = byId("clock"), notice = byId("notice");
    const progress = byId("playback-progress");
    const consent = byId("share-consent"), share = byId("share");
    const bars = [...panel.querySelectorAll("#wave i")];
    const record = !!orb.closest(".record");
    if (record && consent && share) {
      const updateConsent = () => { share.disabled = !consent.checked; };
      consent.addEventListener("change", updateConsent);
      updateConsent();
      window.hearuConsentChecked = () => consent.checked;
    }
    function labelOrb() {
      const label = orb.textContent;
      const target = label === "Tap to speak" || label === "Stop" ? "recording" : "audio";
      orb.setAttribute("aria-label", label + " · " + target);
    }
    labelOrb();
    new MutationObserver(labelOrb).observe(orb, {childList:true});
    audio.onerror = () => {
      if (audio.hasAttribute("src")) notice.textContent = "This browser couldn’t play the recording. Check the connection or try another browser.";
    };
    audio.onloadedmetadata = () => {
      // Streaming WebM files may not contain duration metadata.
      if (audio.duration === Infinity) {
        audio.addEventListener("seeked", () => { audio.currentTime = 0; }, {once:true});
        audio.currentTime = 1e6;
      }
    };
    let stream, recorder, context, tick, limit, url, data, elapsed = 0;
    const time = seconds => new Date(seconds*1000).toISOString().slice(14,19);
    const draw = samples => bars.forEach((bar,i) => {
      bar.style.setProperty("--level", (4 + (samples ? samples[i]/8 : 28*Math.sin(i*13)**2))+"px");
      bar.style.animationDelay = -i*.08+"s";
    });
    draw();
    function release() {
      clearInterval(tick);
      clearTimeout(limit);
      stream?.getTracks().forEach(t => t.stop());
      context?.close();
      context = null;
      panel.classList.remove("active","live");
    }
    function reset() {
      if (recorder?.state === "recording") recorder.stop();
      recorder = null;
      release();
      audio.pause();
      if (url) URL.revokeObjectURL(url);
      url = data = null;
      if (!record) return;
      audio.removeAttribute("src");
      audio.load();
      progress.value = 0;
      panel.classList.remove("ready");
      orb.disabled = false;
      orb.textContent = "Tap to speak";
      clock.textContent = "00:00";
      notice.textContent = "";
    }
    dispose = reset;
    window.hearuAgain = () => { reset(); orb.focus(); };
    window.hearuTake = () => {
      if (!data) return "";
      byId("share").disabled = true;
      const payload = data;
      data = null;
      return payload;
    };
    if (!record) {
      audio.addEventListener("playing", () => {
        if (!audio.isConnected) return;
        byId("heard")?.click();
      }, {once: true});
      audio.addEventListener("ended", () => {
        if (!audio.played.length) return;
        orb.disabled = true;
        orb.textContent = "Heard";
        notice.textContent = "Choose Next voice to continue.";
      });
    }
    audio.onplaying = () => {
      panel.classList.add("active");
      orb.textContent = "Pause";
    };
    audio.onpause = () => {
      panel.classList.remove("active");
      orb.textContent = "Play";
    };
    audio.ontimeupdate = audio.ondurationchange = () => {
      if (record && !url) return;
      const duration = Number.isFinite(audio.duration) ? audio.duration : elapsed;
      progress.value = duration > 0 ? Math.min(audio.currentTime / duration, 1) : 0;
      clock.textContent = time(audio.currentTime) + " / " + time(duration);
    };
    function stop() {
      orb.disabled = true;
      recorder.stop();
      release();
    }
    orb.onclick = async () => {
      if (!record || url) {
        if (audio.paused) audio.play().catch(() => notice.textContent = "Playback unavailable. Please try again.");
        else audio.pause();
        return;
      }
      if (recorder?.state === "recording") return stop();
      orb.disabled = true;
      try {
        if (!window.isSecureContext) {
          notice.textContent = "Microphone access requires HTTPS or localhost.";
          return;
        }
        const mimeType = ["audio/webm;codecs=opus", "audio/webm", "audio/mp4"]
          .find(type => window.MediaRecorder?.isTypeSupported(type));
        if (!mimeType || !navigator.mediaDevices?.getUserMedia) {
          notice.textContent = "Recording is unavailable in this browser. Check site permissions or update your browser.";
          return;
        }
        notice.textContent = "Waiting for microphone access…";
        stream = await navigator.mediaDevices.getUserMedia({audio:true});
        if (!orb.isConnected) return release();
        notice.textContent = "";
        const session = recorder = new MediaRecorder(stream,{mimeType});
        session.onerror = () => {
          reset();
          notice.textContent = "Recording stopped unexpectedly. Please try again.";
        };
        const chunks = [];
        const pcm = [];
        let rate;
        session.ondataavailable = e => { if (e.data.size) chunks.push(e.data); };
        session.onstop = () => {
          if (session !== recorder) return;
          release();
          const blob = new Blob(chunks,{type:mimeType.split(";")[0]});
          if (!blob.size) {
            reset();
            notice.textContent = "No audio captured. Please try again.";
            return;
          }
          const reader = new FileReader();
          reader.onload = () => {
            if (session !== recorder) return;
            data = reader.result.split(",")[1];
            const preview = pcm.length ? wavPreview(pcm, rate) : blob;
            audio.src = url = URL.createObjectURL(preview);
            panel.classList.add("ready");
            orb.disabled = false;
            orb.textContent = "Play";
          };
          reader.readAsDataURL(pcm.length ? wavPreview(pcm, rate) : blob);
        };
        let analyser, samples;
        try {
          context = new AudioContext();
          analyser = context.createAnalyser();
          analyser.fftSize = 128;
          const input = context.createMediaStreamSource(stream);
          input.connect(analyser);
          const playbackType = mimeType.startsWith("audio/webm")
            ? "audio/webm; codecs=opus" : "audio/mp4; codecs=mp4a.40.2";
          if (!audio.canPlayType(playbackType) && context.audioWorklet) {
            rate = context.sampleRate;
            await context.audioWorklet.addModule("/preview-worklet.js");
            const capture = new AudioWorkletNode(context, "preview-capture");
            capture.port.onmessage = e => pcm.push(e.data);
            input.connect(capture);
            capture.connect(context.destination);
          }
          samples = new Uint8Array(64);
          panel.classList.add("live");
        } catch { analyser = null; }
        if (session !== recorder || !orb.isConnected) return release();
        session.start(100);
        const start = performance.now();
        panel.classList.add("active");
        orb.textContent = "Stop";
        elapsed = 0;
        tick = setInterval(() => {
          elapsed = (performance.now()-start)/1000;
          clock.textContent = time(elapsed);
          if (analyser && !reduced.matches) {
            analyser.getByteFrequencyData(samples);
            draw(samples);
          }
        }, 75);
        limit = setTimeout(stop,60000);
      } catch (error) {
        reset();
        notice.textContent = ({
          NotAllowedError: "Allow microphone access in this site's settings and your system privacy settings, then try again.",
          NotFoundError: "No microphone found. Connect a microphone and try again.",
          NotReadableError: "Microphone busy or unavailable. Close other recording apps and try again."
        })[error.name] || "Could not start recording. Check your microphone and try again.";
      } finally { orb.disabled = false; }
    };
  }
  function sync() {
    const orb = byId("orb");
    if (current === orb) return;
    dispose?.();
    dispose = null;
    current = orb;
    if (orb) bind(orb);
  }
  new MutationObserver(sync).observe(document.body,{subtree:true,childList:true});
  window.addEventListener("pagehide", () => dispose?.());
  sync();
})();
