// Canlı mikrofon istemcisi: mikrofon akışını ~5 ms'lik int16 paketlerle /ws/mic'e yollar (sunucu: server/mic.py).
// Hem dikte ekranı ("Canlı mikrofon" hapı) hem ayrı mikrofon uygulaması (/mic) kullanır.
// startLiveMic({ token, ctx, stream, onOpen(info), onEnd(errorText|null), onLevel(peak) }) → stop()
async function startLiveMic({ token, ctx, stream, onOpen, onEnd, onLevel }) {
  await ctx.audioWorklet.addModule("/pcm-worklet.js");
  const node = new AudioWorkletNode(ctx, "pcm-capture", { processorOptions: { size: 256 } });
  const src = ctx.createMediaStreamSource(stream);
  const mute = ctx.createGain(); mute.gain.value = 0;   // çıkışa bağlı olmayan düğüm çalışmıyor
  src.connect(node).connect(mute).connect(ctx.destination);
  const ws = new WebSocket("wss://" + location.host + "/ws/mic?t=" + encodeURIComponent(token));
  ws.binaryType = "arraybuffer";
  let done = false;
  const stop = (err) => {
    if (done) return; done = true;
    node.port.onmessage = null; ws.onclose = null;
    try { src.disconnect(); node.disconnect(); } catch {}
    try { ws.close(); } catch {}
    onEnd && onEnd(err || null);
  };
  ws.onopen = () => ws.send(JSON.stringify({ rate: ctx.sampleRate }));
  ws.onmessage = (e) => {
    const m = JSON.parse(e.data);
    if (m.error) stop(m.error); else if (m.ok) onOpen && onOpen(m);
  };
  ws.onclose = () => stop("bağlantı koptu");
  // Ağ yavaşlarsa birikeni gönderme: gecikme büyümesin, kısa kopukluk olsun
  node.port.onmessage = ({ data }) => {
    if (ws.readyState === 1 && ws.bufferedAmount < 8192) ws.send(data.pcm);
    onLevel && onLevel(data.peak);
  };
  return () => stop(null);
}
