// Mikrofon sesini 2048 karelik 16-bit paketlere böler. Her paket, AudioContext kare sayacındaki
// başlangıç indeksini taşır; sunucu zaman hizalamasını bu indeksle yapar. Ses thread'i duraklarsa
// currentFrame ileri sıçrar ve sunucu boşluğu görür (sessizce kaydırmaz).
class PcmCapture extends AudioWorkletProcessor {
  constructor(opts) {
    super();
    // Canlı mikrofon küçük paket ister (256 kare ≈ 5 ms); stüdyo varsayılanı 2048
    this.size = (opts && opts.processorOptions && opts.processorOptions.size) || 2048;
    this.buf = new Int16Array(this.size);
    this.n = 0;
    this.start = 0;
    this.peak = 0;
  }

  flush() {
    const pcm = this.n === this.size ? this.buf.buffer : this.buf.slice(0, this.n).buffer;
    this.port.postMessage({ start: this.start, pcm, peak: this.peak }, [pcm]);
    this.buf = new Int16Array(this.size);
    this.n = 0;
    this.peak = 0;
  }

  process(inputs) {
    const ch = inputs[0] && inputs[0][0];
    const len = ch ? ch.length : 128;
    // Kare sayacı atladıysa yarım paketi hemen gönder: atlama bir paketin içinde kalırsa
    // paketin geri kalanı yanlış zamana yerleşirdi. Sunucu atlamayı boşluk olarak görür.
    if (this.n > 0 && currentFrame !== this.start + this.n) this.flush();
    for (let i = 0; i < len; i++) {
      if (this.n === 0) this.start = currentFrame + i;
      const v = ch ? Math.max(-1, Math.min(1, ch[i])) : 0;
      const a = v < 0 ? -v : v;
      if (a > this.peak) this.peak = a;
      this.buf[this.n++] = v < 0 ? v * 32768 : v * 32767;
      if (this.n === this.size) this.flush();
    }
    return true;
  }
}

registerProcessor("pcm-capture", PcmCapture);
