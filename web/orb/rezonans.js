/* Rezonans Küresi — motor
   Sıvı yüzeyi gerçek bir 2B dalga denklemiyle çözer (512² ızgara, dairesel kap, serbest kenar);
   desenler çizilmez, sesin sürdüğü dalgaların girişiminden kendiliğinden oluşur.
   İki bant (A: kaba biçim, B: ince işleme) + kilitli yükselteç: hızlı taşıyıcı titreşim
   stroboskop gibi yavaşlatılıp gösterilir, geri kalan geçici dalgalar (damla, oluşum) canlı kalır. */
"use strict";
(function (global) {
  const N0 = 512;   // ızgara (varsayılan)
  const ALT0 = 16;  // kare başına alt adım (varsayılan); dalga hızı 0.5 hücre/adım

  const VS = `#version 300 es
  in vec2 aPos; out vec2 vUv;
  void main(){ vUv = aPos*.5+.5; gl_Position = vec4(aPos,0.,1.); }`;

  const SIM = `#version 300 es
  precision highp float;
  in vec2 vUv;
  uniform sampler2D uS, uL;
  uniform float uPx, uKind, uDamp, uVisc, uSeed;
  uniform vec4 uPh;            // cos φA, sin φA, cos φB, sin φB
  uniform vec2 uF, uPar, uOrd, uRot;
  uniform vec4 uDrop;          // x, y, güç, yarıçap
  layout(location=0) out vec4 oS;
  layout(location=1) out vec4 oL;
  const float R = 0.47;
  // serbest kenar (Neumann): kabın dışına düşen komşu, hücrenin kendi değerini alır
  vec2 T(vec2 uv, vec2 c){ vec2 d = uv - .5; return dot(d,d) > R*R ? c : texture(uS, uv).rg; }
  float hash(vec2 p){ return fract(sin(dot(p, vec2(127.1,311.7)) + uSeed) * 43758.5453); }
  void main(){
    vec2 d = vUv - .5; float r = length(d);
    if (r > R) { oS = vec4(0.); oL = vec4(0.); return; }
    vec2 s = texture(uS, vUv).rg; float u = s.r, v = s.g, p = uPx;
    // 9 noktalı eşyönlü Laplace: desen ızgara yönüne yapışmaz
    vec2 lap = (4.*(T(vUv+vec2(p,0.),s)+T(vUv-vec2(p,0.),s)+T(vUv+vec2(0.,p),s)+T(vUv-vec2(0.,p),s))
              + T(vUv+vec2(p,p),s)+T(vUv-vec2(p,p),s)+T(vUv+vec2(p,-p),s)+T(vUv+vec2(-p,p),s) - 20.*s)/6.;
    float th = atan(d.y, d.x), rn = r/R;
    float rim = exp(-pow((rn-.95)/.045, 2.));
    vec2 a = uOrd*th + uRot;
    vec2 lobe = pow(.5+.5*cos(a), vec2(6.));   // kenarda N nokta kaynak
    vec2 osc = uF * uPh.yw;
    float F, par = 0.;
    if (uKind < .5)       F = rim * dot(osc, lobe);                       // mandala
    else if (uKind < 1.5) F = rim * dot(osc, cos(a));                     // Chladni: saf açısal mod
    else if (uKind < 2.5) F = exp(-pow(rn/.08, 2.)) * (osc.x + osc.y);    // merkez
    else {                                                                // Faraday: kap sarsılır, desen kendiliğinden doğar
      par = clamp(dot(uPar, uPh.xz*uPh.xz - uPh.yw*uPh.yw), -.9, .9);
      F = rim * dot(osc, lobe) * .12 + (hash(vUv*913.) - .5) * 2e-4;
    }
    v += .25*lap.x*(1.+par) + uVisc*lap.y + F - uDamp*v - .1*u*u*v;
    u += v;
    vec2 dd = vUv - uDrop.xy;
    u += uDrop.z * exp(-dot(dd,dd)/(uDrop.w*uDrop.w));
    u = clamp(u, -3., 3.);
    oS = vec4(u, v, 0., 1.);
    vec4 L = texture(uL, vUv);
    L.xy += (u*uPh.xy - L.xy) * (1./128.);
    L.zw += (u*uPh.zw - L.zw) * (1./64.);
    oL = L;
  }`;

  const ORB = `#version 300 es
  precision highp float;
  out vec4 o;
  uniform sampler2D uS, uL, uRef;
  uniform vec4 uRect, uPhN, uPsi;
  uniform vec3 uDark, uCM, uCH, uWM, uWH, uShape;
  uniform float uBump, uRaw, uIrid, uRain, uGlow, uDisp, uFacet, uChrome, uWarm, uLevel, uScale, uTime, uEdge, uRefMix;
  const float R = 0.47;
  const vec3 KEY = vec3(-.42,.60,.68);
  float H(vec2 q){
    vec2 uv = .5 + q*R*.98;
    vec4 L = texture(uL, uv);
    float h = (texture(uS, uv).r - 2.*(dot(L.xy,uPhN.xy)+dot(L.zw,uPhN.zw)))*uRaw
            + 2.*(dot(L.xy,uPsi.xy)+dot(L.zw,uPsi.zw));
    return mix(h, abs(h)*1.6, uFacet);   // kristal: düğüm çizgileri keskin kırığa döner
  }
  vec3 ramp(float t){
    t = fract(t)*4.;
    return t<1. ? mix(uCM,uCH,t) : t<2. ? mix(uCH,uWM,t-1.) : t<3. ? mix(uWM,uWH,t-2.) : mix(uWH,uCM,t-3.);
  }
  vec3 isik(vec3 n){   // n normalinden yansıyan ortam: üstte soğuk gök, altta koyu zemin, arada sıcak ufuk çizgisi
    vec3 r = vec3(2.*n.z*n.xy, 2.*n.z*n.z - 1.);
    float y = r.y + .12*r.x;
    vec3 gok = mix(uCM, uCH, smoothstep(0.,1.,y)) * (.35 + .9*smoothstep(0.,.9,y));
    vec3 yer = mix(uDark, mix(uWM,uDark,.55), smoothstep(-1.,-.05,y));
    vec3 ufuk = mix(uWM,uWH,.45) * exp(-pow((y+.03)/.085, 2.)) * 1.25;
    return (mix(yer, gok, smoothstep(-.06,.14,y)) * (.8+.2*sin(y*13.+1.)) + ufuk) * uChrome   // ince şeritler: dalga her yerde okunur
         + uCH * pow(max(dot(r,normalize(KEY)),0.), 60.) * 2.2;
  }
  vec3 film(vec2 dn){   // dalga eğimi → renk: ışığa bakan yamaç soğuk, öbür yamaç sıcak (termal kutup)
    float x = dot(dn, normalize(vec2(-.5,.75))) * 2.2, k = length(dn);
    vec3 iki = mix(mix(uCM,uWM,.5)*.3, x > 0. ? mix(uCM,uCH,clamp(x,0.,1.)) : mix(uWM,uWH,clamp(-x,0.,1.)), smoothstep(0.,.5,abs(x))) * smoothstep(0.,.12,k);
    float t = x*.9 + k*1.4 + uWarm*.5 + uTime*.015;
    vec3 cok = mix(ramp(t), .5+.5*cos(6.2832*(t+vec3(0.,.33,.67))), .45) * (.2+.8*smoothstep(-.3,.6,sin(9.42*t+1.))) * smoothstep(0.,.18,k);   // parlak bantların arası koyu kalır
    return mix(iki, cok, uRain);
  }
  void main(){
    float S = .5*min(uRect.z,uRect.w)*.78*uScale;
    vec2 p = (gl_FragCoord.xy - uRect.xy - .5*uRect.zw) / S;
    float th = atan(p.y,p.x);
    // kabuk yok: sıvının kenarı, o yöndeki dalga yüksekliğiyle birlikte oynar
    p /= 1. + uShape.x*cos(uShape.y*th + uShape.z) + clamp(H(vec2(cos(th),sin(th))*.9)*uEdge, -.07, .07);
    float rs = length(p);
    vec3 tint = mix(uCM, uWM, uWarm);
    float halo = exp(-max(rs-1.,0.)*4.5) * max(.30 + .6*uLevel, 0.) * (1.-smoothstep(1.,1.24,rs));
    vec3 col = tint*halo; float al = halo;
    if (rs < 1.) {
      float rr = min(rs,.999);
      vec3 n0 = vec3(p*(rr/max(rs,1e-4)), sqrt(1.-rr*rr));
      vec2 q = rs > 1e-4 ? p/rs * mix(rr, asin(rr)/1.5708, .75) : vec2(0.);   // desen küreye sarılır
      const float h = .0085;
      vec2 g = vec2(H(q+vec2(h,0.))-H(q-vec2(h,0.)), H(q+vec2(0.,h))-H(q-vec2(0.,h)))/(2.*h);
      vec4 L = texture(uL, .5+q*R*.98);
      float e = 4.*dot(L,L);                       // yerel titreşim enerjisi
      vec2 dn = -g*uBump; dn /= 1. + .6*length(dn);   // dik yamaçta yumuşak sınır: parıltı kumlanmaz
      vec3 nG = normalize(n0 + vec3(dn,0.));
      vec3 nR = normalize(n0 + vec3(dn*(1.-uDisp),0.));
      vec3 nB = normalize(n0 + vec3(dn*(1.+uDisp),0.));
      vec3 refl = vec3(isik(nR).r, isik(nG).g, isik(nB).b);
      float fr = pow(1.-clamp(nG.z,0.,1.), 3.);
      vec3 renk = vec3(film(dn*(1.-uDisp)).r, film(dn).g, film(dn*(1.+uDisp)).b);
      vec3 body = mix(uDark*1.6, tint*.30, n0.z*n0.z) + mix(uWM,uWH,.4)*.14*(1.-smoothstep(-1.,.2,p.y))*n0.z;
      vec3 liq = body*(1.-.6*uChrome) + refl*(.8+.5*fr) + renk*uIrid + ramp(.1+e*.45+uWarm*.5)*e*uGlow*1.6;
      if (uRefMix > 0.) {   // referans görsel sıvının içinde: dalga eğimi görüntüyü kırar
        vec2 ruv = .5 + p*.36 + dn*.10 + vec2(.03*sin(uTime*.11), .04*cos(uTime*.09));
        vec2 ka = dn*uDisp*.05;
        liq = vec3(texture(uRef, ruv+ka).r, texture(uRef, ruv).g, texture(uRef, ruv-ka).b)*1.15 + refl*.3;
      }
      liq *= mix(.6, 1.1, smoothstep(-.7,.9,dot(n0,normalize(KEY))));   // küre hacmi: ışığa bakan yüz aydınlık
      float frs = pow(1.-n0.z, 3.6);
      vec3 c = liq + tint*frs*.5;                   // kenara doğru kendi rengine erir
      c += vec3(1.)*pow(max(dot(vec3(2.*n0.z*n0.xy, 2.*n0.z*n0.z-1.),normalize(KEY)),0.),90.)*.9;
      c = 1. - exp(-c*1.3);
      float m = 1.-smoothstep(.90, 1., rs);        // bulut gibi yumuşak kenar
      col = mix(col, c, m); al = max(al, m);
    }
    o = vec4(col, al);
  }`;

  /* sec (isteğe bağlı): {n, alt} hafif kip, telefonda ısınmayı keser (ör. {n: 256, alt: 8} sekizde bir yük, aynı dalga hızı).
     Verilmezse 512 / 16: davranış aynı. Dalga boyları hücre cinsinden olduğu için süren taraf lam değerlerini n/512 ile ölçekler. */
  function Rezonans(canvas, sec) {
    const N = (sec && sec.n) || N0, ALT = (sec && sec.alt) || ALT0;
    const gl = canvas.getContext("webgl2", { alpha: true, premultipliedAlpha: true, antialias: false });
    if (!gl || !gl.getExtension("EXT_color_buffer_float")) throw new Error("Bu tarayıcıda WebGL2 kayan nokta hedefi yok");
    const f32 = !!gl.getExtension("OES_texture_float_linear");

    function prog(fsSrc) {
      const p = gl.createProgram();
      for (const [type, src] of [[gl.VERTEX_SHADER, VS], [gl.FRAGMENT_SHADER, fsSrc]]) {
        const s = gl.createShader(type);
        gl.shaderSource(s, src); gl.compileShader(s);
        if (!gl.getShaderParameter(s, gl.COMPILE_STATUS)) throw new Error("Shader: " + gl.getShaderInfoLog(s));
        gl.attachShader(p, s);
      }
      gl.bindAttribLocation(p, 0, "aPos");
      gl.linkProgram(p);
      if (!gl.getProgramParameter(p, gl.LINK_STATUS)) throw new Error("Link: " + gl.getProgramInfoLog(p));
      const u = {};
      for (let i = 0; i < gl.getProgramParameter(p, gl.ACTIVE_UNIFORMS); i++) {
        const name = gl.getActiveUniform(p, i).name;
        u[name] = gl.getUniformLocation(p, name);
      }
      return { p, u };
    }
    const sim = prog(SIM), orb = prog(ORB);

    gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer());
    gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 1, -1, -1, 1, 1, 1]), gl.STATIC_DRAW);
    gl.enableVertexAttribArray(0);
    gl.vertexAttribPointer(0, 2, gl.FLOAT, false, 0, 0);

    function hedef() {
      const fb = gl.createFramebuffer(), tex = [];
      gl.bindFramebuffer(gl.FRAMEBUFFER, fb);
      for (let i = 0; i < 2; i++) {
        const t = gl.createTexture();
        gl.bindTexture(gl.TEXTURE_2D, t);
        gl.texImage2D(gl.TEXTURE_2D, 0, f32 ? gl.RGBA32F : gl.RGBA16F, N, N, 0, gl.RGBA, f32 ? gl.FLOAT : gl.HALF_FLOAT, null);
        gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR);
        gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.LINEAR);
        gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE);
        gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
        gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0 + i, gl.TEXTURE_2D, t, 0);
        tex.push(t);
      }
      gl.drawBuffers([gl.COLOR_ATTACHMENT0, gl.COLOR_ATTACHMENT1]);
      gl.clearColor(0, 0, 0, 0); gl.clear(gl.COLOR_BUFFER_BIT);
      return { fb, tex };
    }
    let a = hedef(), b = hedef();
    function doku(kaynak) {   // referans görseli (ya da boş 1×1) dokuya yükler
      const t = gl.createTexture();
      gl.bindTexture(gl.TEXTURE_2D, t);
      gl.pixelStorei(gl.UNPACK_FLIP_Y_WEBGL, true);
      if (kaynak) gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, kaynak);
      else gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, 1, 1, 0, gl.RGBA, gl.UNSIGNED_BYTE, new Uint8Array(4));
      gl.pixelStorei(gl.UNPACK_FLIP_Y_WEBGL, false);
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR);
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.MIRRORED_REPEAT);
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.MIRRORED_REPEAT);
      return t;
    }
    const bosDoku = doku(null);
    let fazA = 0, fazB = 0, psiA = 0, psiB = 0, seed = 0;
    const damlalar = [];
    const ph = [1, 0, 1, 0];

    function bagla(t) {
      gl.activeTexture(gl.TEXTURE0); gl.bindTexture(gl.TEXTURE_2D, t[0]);
      gl.activeTexture(gl.TEXTURE1); gl.bindTexture(gl.TEXTURE_2D, t[1]);
    }

    /* d: {lamA, ampA, nA, rotA, lamB, ampB, nB, rotB, tur 0..3, kivam 0..1, hiz, dt}
       lam = dalga boyu (hücre), amp = 0..~1.5 sürüş gücü */
    function adim(d) {
      const wA = Math.PI / d.lamA, wB = Math.PI / d.lamB;   // ω = 2π·c/λ, c = 0.5
      gl.useProgram(sim.p);
      gl.viewport(0, 0, N, N); gl.disable(gl.SCISSOR_TEST);
      const u = sim.u;
      gl.uniform1i(u.uS, 0); gl.uniform1i(u.uL, 1);
      gl.uniform1f(u.uPx, 1 / N);
      gl.uniform1f(u.uKind, d.tur);
      gl.uniform1f(u.uDamp, .0015 + .01 * d.kivam);
      gl.uniform1f(u.uVisc, .02 + .1 * d.kivam);
      gl.uniform2f(u.uF, d.ampA * wA * .06, d.ampB * wB * .06);   // kuvvet ω ile ölçeklenir: her frekansta benzer genlik
      gl.uniform2f(u.uPar, d.ampA * .6, d.ampB * .6);
      gl.uniform2f(u.uOrd, d.nA, d.nB);
      gl.uniform2f(u.uRot, d.rotA || 0, d.rotB || 0);
      for (let i = 0; i < ALT; i++) {
        fazA += wA; fazB += wB;
        ph[0] = Math.cos(fazA); ph[1] = Math.sin(fazA); ph[2] = Math.cos(fazB); ph[3] = Math.sin(fazB);
        gl.uniform4fv(u.uPh, ph);
        gl.uniform1f(u.uSeed, seed = (seed + 1.37) % 1000);
        const dr = damlalar.shift();
        gl.uniform4f(u.uDrop, dr ? dr[0] : 0, dr ? dr[1] : 0, dr ? dr[2] : 0, dr ? dr[3] : 1);
        gl.bindFramebuffer(gl.FRAMEBUFFER, b.fb);
        bagla(a.tex);
        gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4);
        const t = a; a = b; b = t;
      }
      // gösterim fazı: taşıyıcının stroboskopla yavaşlatılmış hali (Hz)
      psiA += 2 * Math.PI * d.hiz * 1.1 * d.dt;
      psiB += 2 * Math.PI * d.hiz * 1.9 * d.dt;
    }

    /* x,y: -1..1 (kap içi), guc: ~0.5..2.5, yaricap: 0.02..0.08 */
    function damla(x, y, guc, yaricap) { damlalar.push([.5 + x * .47, .5 + y * .47, guc, yaricap || .035]); }

    function temizle() {
      gl.bindFramebuffer(gl.FRAMEBUFFER, null);
      gl.disable(gl.SCISSOR_TEST);
      gl.viewport(0, 0, canvas.width, canvas.height);
      gl.clearColor(0, 0, 0, 0); gl.clear(gl.COLOR_BUFFER_BIT);
    }

    /* rect: [x,y,w,h] tuval pikseli (alt-sol köken); g: görünüm
       {palet:{dark,coolMid,coolHi,warmMid,warmHi}, krom, film, gokkusagi, isima, ayrisma, kristal,
        kabarti, canli, isi, seviye, boy, sekil:[genlik, mertebe, açı], kenar, doku, t} */
    function ciz(rect, g) {
      gl.bindFramebuffer(gl.FRAMEBUFFER, null);
      gl.enable(gl.SCISSOR_TEST);
      gl.viewport(rect[0], rect[1], rect[2], rect[3]); gl.scissor(rect[0], rect[1], rect[2], rect[3]);
      gl.useProgram(orb.p);
      const u = orb.u, P = g.palet;
      bagla(a.tex);
      gl.activeTexture(gl.TEXTURE2); gl.bindTexture(gl.TEXTURE_2D, g.doku || bosDoku);
      gl.uniform1i(u.uS, 0); gl.uniform1i(u.uL, 1); gl.uniform1i(u.uRef, 2);
      gl.uniform1f(u.uRefMix, g.doku ? 1 : 0); gl.uniform1f(u.uEdge, g.kenar);
      gl.uniform4fv(u.uRect, rect);
      gl.uniform4fv(u.uPhN, ph);
      gl.uniform4f(u.uPsi, Math.cos(psiA), Math.sin(psiA), Math.cos(psiB), Math.sin(psiB));
      gl.uniform3fv(u.uDark, P.dark); gl.uniform3fv(u.uCM, P.coolMid); gl.uniform3fv(u.uCH, P.coolHi);
      gl.uniform3fv(u.uWM, P.warmMid); gl.uniform3fv(u.uWH, P.warmHi);
      gl.uniform3fv(u.uShape, g.sekil);
      gl.uniform1f(u.uBump, g.kabarti * .3);
      gl.uniform1f(u.uRaw, g.canli);
      gl.uniform1f(u.uIrid, g.film); gl.uniform1f(u.uRain, g.gokkusagi);
      gl.uniform1f(u.uGlow, g.isima); gl.uniform1f(u.uDisp, g.ayrisma);
      gl.uniform1f(u.uFacet, g.kristal); gl.uniform1f(u.uChrome, g.krom);
      gl.uniform1f(u.uWarm, g.isi); gl.uniform1f(u.uLevel, g.seviye);
      gl.uniform1f(u.uScale, g.boy); gl.uniform1f(u.uTime, g.t);
      gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4);
    }

    /* kendi kendini sınama için: yüzeyin orta satırındaki ortalama |u| */
    function olc() {
      const px = new Float32Array(N * 4);
      gl.bindFramebuffer(gl.FRAMEBUFFER, a.fb);
      gl.readBuffer(gl.COLOR_ATTACHMENT0);
      gl.readPixels(0, N / 2, N, 1, gl.RGBA, gl.FLOAT, px);
      let s = 0;
      for (let i = 0; i < N; i++) s += Math.abs(px[i * 4]);
      return s / N;
    }

    return { adim, damla, ciz, temizle, olc, doku, n: N, alt: ALT };
  }

  global.Rezonans = Rezonans;
})(window);
