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

  let current, dispose;
  function bind(orb) {
    const panel = orb.closest(".studio");
    const audio = byId("player"), clock = byId("clock"), notice = byId("notice");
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
    audio.onplaying = () => {
      panel.classList.add("active");
      orb.textContent = "Pause";
    };
    audio.onpause = () => {
      panel.classList.remove("active");
      orb.textContent = "Play";
    };
    audio.ontimeupdate = audio.ondurationchange = () => {
      const duration = Number.isFinite(audio.duration) ? audio.duration : elapsed;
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
