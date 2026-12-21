// Local preview for browsers that can record but cannot decode the chosen codec.
class PreviewCapture extends AudioWorkletProcessor {
  process([input]) {
    if (input[0]) {
      const samples = Int16Array.from(input[0], v => Math.max(-1, Math.min(1, v)) * 32767);
      this.port.postMessage(samples, [samples.buffer]);
    }
    return true;
  }
}
registerProcessor("preview-capture", PreviewCapture);
