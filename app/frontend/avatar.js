// MentorBot — avatar 3D articulé (Three.js) avec expressions, gestes, états comportementaux et lip-sync audio.
import * as THREE from './vendor/three.module.js';

const STATE_LABELS = {
  idle: 'veille', thinking: 'réflexion', speaking: 'parole', explaining: 'explication',
  pointing: 'désignation', warning: 'alerte', celebrating: 'félicitations', listening: 'écoute'
};

export class MentorAvatar {
  constructor(canvas) {
    this.canvas = canvas;
    this.container = canvas.parentElement;
    this.clock = new THREE.Clock();
    this.state = 'idle';
    this.emotion = 'neutral';
    this.gestures = [];
    this.gestureIndex = 0;
    this.gestureStart = 0;
    this.speaking = false;
    this.speechStart = 0;
    this.speechDuration = 0;
    this.audio = null;
    this.audioCtx = null;
    this.analyser = null;
    this.dataArray = null;
    this.fallbackTimer = null;
    this.finishTimer = null;
    this.blinkTimer = 2 + Math.random() * 2;
    this.blinkActive = 0;
    this.time = 0;
    this.amp = 0;
    this.onSpeechEnd = null;
    this.pointer = { x: 0, y: 0 };
    this._initRenderer();
    this._initScene();
    this._buildRobot();
    this._bindEvents();
    this._loop = this._loop.bind(this);
    requestAnimationFrame(this._loop);
  }

  _initRenderer() {
    this.renderer = new THREE.WebGLRenderer({ canvas: this.canvas, antialias: true, alpha: true, powerPreference: 'default' });
    this.renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
    this.renderer.outputColorSpace = THREE.SRGBColorSpace;
    this.renderer.toneMapping = THREE.ACESFilmicToneMapping;
    this.renderer.toneMappingExposure = 1.08;
  }

  _initScene() {
    this.scene = new THREE.Scene();
    const w = this.container.clientWidth || 320, h = this.container.clientHeight || 330;
    this.camera = new THREE.PerspectiveCamera(34, w / h, 0.1, 60);
    this.camera.position.set(0, 1.85, 6.4);
    this.camera.lookAt(0, 1.55, 0);
    this.scene.add(new THREE.HemisphereLight(0xbfe4ff, 0x0c1730, 1.25));
    const key = new THREE.DirectionalLight(0xffffff, 2.1); key.position.set(3.5, 6, 4.5); this.scene.add(key);
    const rim = new THREE.PointLight(0x4fd8ff, 18, 12, 2); rim.position.set(-3.2, 2.8, -1.8); this.scene.add(rim);
    const warm = new THREE.PointLight(0xffb74d, 8, 10, 2); warm.position.set(2.6, 1.2, 3.2); this.scene.add(warm);
    this._resize();
  }

  _bindEvents() {
    window.addEventListener('resize', () => this._resize());
    this.container.addEventListener('pointermove', (ev) => {
      const r = this.container.getBoundingClientRect();
      this.pointer.x = ((ev.clientX - r.left) / r.width - 0.5) * 2;
      this.pointer.y = ((ev.clientY - r.top) / r.height - 0.5) * 2;
    });
    this.container.addEventListener('pointerleave', () => { this.pointer.x = 0; this.pointer.y = 0; });
  }

  _resize() {
    const w = this.container.clientWidth || 320, h = this.container.clientHeight || 330;
    if (this.ring) { /* anneaux déjà créés */ }
    this.renderer.setSize(w, h, false);
    this.camera.aspect = w / h;
    this.camera.updateProjectionMatrix();
  }

  _mat(color, opts = {}) {
    return new THREE.MeshStandardMaterial({ color, roughness: 0.42, metalness: 0.18, ...opts });
  }

  _buildRobot() {
    const cream = this._mat(0xf1f5fc, { roughness: 0.5, metalness: 0.05 });
    const navy = this._mat(0x143c86, { roughness: 0.38, metalness: 0.35 });
    const navyDark = this._mat(0x0c2250, { roughness: 0.42, metalness: 0.35 });
    const teal = this._mat(0x1fb5a6, { roughness: 0.35, metalness: 0.3 });
    const amber = this._mat(0xffb74d, { roughness: 0.3, metalness: 0.25, emissive: 0x6b3d00, emissiveIntensity: 0.5 });
    this.glowMat = new THREE.MeshStandardMaterial({ color: 0x8ef4ff, emissive: 0x37d8ff, emissiveIntensity: 1.6, roughness: 0.25, metalness: 0.1 });
    const visorMat = this._mat(0x07142c, { roughness: 0.12, metalness: 0.65 });

    this.root = new THREE.Group();
    this.root.position.y = 0.18;
    this.scene.add(this.root);

    // anneau de lévitation
    this.ringMat = new THREE.MeshBasicMaterial({ color: 0x35d6ff, transparent: true, opacity: 0.75 });
    const ring = new THREE.Mesh(new THREE.TorusGeometry(0.86, 0.032, 12, 54), this.ringMat);
    ring.rotation.x = Math.PI / 2; ring.position.y = 0.12; this.scene.add(ring); this.ring = ring;
    const ring2 = new THREE.Mesh(new THREE.TorusGeometry(1.08, 0.012, 8, 64),
      new THREE.MeshBasicMaterial({ color: 0x8fb6ff, transparent: true, opacity: 0.32 }));
    ring2.rotation.x = Math.PI / 2; ring2.position.y = 0.12; this.scene.add(ring2); this.ring2 = ring2;

    // torse
    const torso = new THREE.Mesh(new THREE.CapsuleGeometry(0.48, 0.52, 10, 24), navy);
    torso.position.y = 1.18; torso.scale.z = 0.8; this.root.add(torso);
    const belly = new THREE.Mesh(new THREE.SphereGeometry(0.34, 24, 18), navyDark);
    belly.position.set(0, 0.86, 0.06); belly.scale.set(1.0, 0.72, 0.62); this.root.add(belly);
    // col / ceinture
    const collar = new THREE.Mesh(new THREE.CylinderGeometry(0.3, 0.38, 0.16, 24), cream);
    collar.position.y = 1.76; this.root.add(collar);
    const belt = new THREE.Mesh(new THREE.TorusGeometry(0.46, 0.045, 10, 32), teal);
    belt.rotation.x = Math.PI / 2; belt.position.y = 0.84; belt.scale.z = 0.8; this.root.add(belt);
    // emblème poitrine
    const emblem = new THREE.Mesh(new THREE.OctahedronGeometry(0.115, 0), amber);
    emblem.position.set(0, 1.32, 0.44); emblem.scale.z = 0.55; this.root.add(emblem); this.emblem = emblem;
    const badge = new THREE.Mesh(new THREE.TorusGeometry(0.155, 0.022, 8, 24), teal);
    badge.position.set(0, 1.32, 0.425); this.root.add(badge);

    // cou
    const neck = new THREE.Mesh(new THREE.CylinderGeometry(0.15, 0.19, 0.18, 20), navyDark);
    neck.position.y = 1.92; this.root.add(neck);

    // tête
    this.head = new THREE.Group();
    this.head.position.y = 2.42;
    this.root.add(this.head);
    const skull = new THREE.Mesh(new THREE.SphereGeometry(0.6, 40, 30), cream);
    skull.scale.set(1.0, 0.98, 0.93); this.head.add(skull);
    // petits "écouteurs" latéraux
    for (const sx of [-1, 1]) {
      const pod = new THREE.Mesh(new THREE.CylinderGeometry(0.12, 0.12, 0.1, 20), teal);
      pod.rotation.z = Math.PI / 2; pod.position.set(sx * 0.585, 0.02, 0); this.head.add(pod);
      const podGlow = new THREE.Mesh(new THREE.TorusGeometry(0.075, 0.02, 8, 20), this.glowMat);
      podGlow.rotation.y = Math.PI / 2; podGlow.position.set(sx * 0.64, 0.02, 0); this.head.add(podGlow);
    }
    // visière
    const visor = new THREE.Mesh(new THREE.BoxGeometry(0.8, 0.34, 0.07), visorMat);
    visor.position.set(0, 0.05, 0.535); visor.geometry.translate(0, 0, 0); this.head.add(visor);
    // yeux
    this.eyes = [];
    for (const sx of [-1, 1]) {
      const eye = new THREE.Mesh(new THREE.SphereGeometry(0.092, 20, 16), this.glowMat);
      eye.position.set(sx * 0.19, 0.075, 0.605); eye.scale.set(1, 1, 0.5); this.head.add(eye); this.eyes.push(eye);
      const brow = new THREE.Mesh(new THREE.BoxGeometry(0.16, 0.036, 0.03), this.glowMat);
      brow.position.set(sx * 0.19, 0.22, 0.605); this.head.add(brow);
      if (sx < 0) this.browL = brow; else this.browR = brow;
    }
    // bouche
    this.mouth = new THREE.Mesh(new THREE.CapsuleGeometry(0.042, 0.19, 6, 12), this.glowMat);
    this.mouth.rotation.z = Math.PI / 2;
    this.mouth.position.set(0, -0.125, 0.605);
    this.head.add(this.mouth);
    // joues / capteurs
    for (const sx of [-1, 1]) {
      const dot = new THREE.Mesh(new THREE.SphereGeometry(0.025, 10, 8), amber);
      dot.position.set(sx * 0.32, -0.08, 0.53); this.head.add(dot);
    }
    // chapeau de diplômé
    const cap = new THREE.Group();
    const capBase = new THREE.Mesh(new THREE.CylinderGeometry(0.38, 0.43, 0.17, 28), navyDark);
    capBase.position.y = 0.53; cap.add(capBase);
    const board = new THREE.Mesh(new THREE.BoxGeometry(0.96, 0.055, 0.96), navyDark);
    board.position.y = 0.64; board.rotation.y = Math.PI / 4; cap.add(board);
    const capEdge = new THREE.Mesh(new THREE.TorusGeometry(0.46, 0.024, 8, 32), teal);
    capEdge.rotation.x = Math.PI / 2; capEdge.position.y = 0.56; cap.add(capEdge);
    const tassel = new THREE.Mesh(new THREE.CylinderGeometry(0.012, 0.012, 0.34, 8), amber);
    tassel.position.set(0.38, 0.47, 0.22); tassel.rotation.z = 0.25; cap.add(tassel);
    const tasselBall = new THREE.Mesh(new THREE.SphereGeometry(0.055, 14, 12), amber);
    tasselBall.position.set(0.43, 0.30, 0.22); cap.add(tasselBall);
    this.head.add(cap); this.cap = cap;

    // bras (pivots aux épaules)
    const makeArm = (side) => {
      const sx = side === 'L' ? -1 : 1;
      const shoulder = new THREE.Group();
      shoulder.position.set(sx * 0.6, 1.62, 0);
      this.root.add(shoulder);
      shoulder.add(new THREE.Mesh(new THREE.SphereGeometry(0.17, 20, 16), navy));
      const upper = new THREE.Mesh(new THREE.CapsuleGeometry(0.105, 0.3, 8, 16), navy);
      upper.position.y = -0.25; shoulder.add(upper);
      const elbow = new THREE.Group();
      elbow.position.y = -0.5; shoulder.add(elbow);
      elbow.add(new THREE.Mesh(new THREE.SphereGeometry(0.115, 16, 12), teal));
      const fore = new THREE.Mesh(new THREE.CapsuleGeometry(0.09, 0.28, 8, 16), cream);
      fore.position.y = -0.22; elbow.add(fore);
      const hand = new THREE.Mesh(new THREE.SphereGeometry(0.13, 18, 14), teal);
      hand.position.y = -0.42; elbow.add(hand);
      const handCap = new THREE.Mesh(new THREE.SphereGeometry(0.1, 16, 12), navy);
      handCap.position.set(0, -0.42, 0); handCap.scale.set(0.85, 0.85, 0.85); elbow.add(handCap);
      // index tendu (pour le geste de désignation)
      const finger = new THREE.Mesh(new THREE.CapsuleGeometry(0.034, 0.14, 6, 10), cream);
      finger.position.set(0, -0.555, 0.0); elbow.add(finger);
      return { shoulder, elbow, finger };
    };
    const armL = makeArm('L'), armR = makeArm('R');
    this.armL = armL.shoulder; this.elbowL = armL.elbow;
    this.armR = armR.shoulder; this.elbowR = armR.elbow;
    this.fingerL = armL.finger; this.fingerR = armR.finger;
    this.fingerL.visible = false; this.fingerR.visible = false;
    // pose initiale
    this.armL.rotation.set(0, 0, -0.22);
    this.armR.rotation.set(0, 0, 0.22);
    this.elbowL.rotation.set(0, 0, -0.22);
    this.elbowR.rotation.set(0, 0, 0.22);
  }

  // ------------------------------------------------------------------ //
  // Pilotage public
  // ------------------------------------------------------------------ //
  setState(state, emotion = 'neutral') {
    this.state = state;
    this.emotion = emotion;
    this.canvas.parentElement.dataset.state = state;
  }

  playPlan(plan) {
    this.setState(plan.state || 'explaining', plan.emotion || 'neutral');
    this.gestures = (plan.gestures || []).map(g => ({ ...g }));
    this.gestureIndex = 0;
    this.gestureStart = this.time;
  }

  speak(audioUrl, duration, onEnd) {
    this.stopSpeaking(false);
    this.speaking = true;
    this.speechStart = performance.now();
    this.speechDuration = Math.max(800, (duration || 4) * 1000);
    this.onSpeechEnd = onEnd || null;
    let played = false;
    if (audioUrl) {
      try {
        this.audio = new Audio(audioUrl);
        this.audio.crossOrigin = 'anonymous';
        this.audio.onended = () => this._finishSpeaking();
        this.audio.onerror = () => { /* le minuteur de secours termine la parole */ };
        this._setupAnalyser(this.audio);
        const p = this.audio.play();
        if (p && p.catch) p.catch(() => {});
        played = true;
      } catch (e) { played = false; }
    }
    this.fallbackTimer = setTimeout(() => this._finishSpeaking(), this.speechDuration + 700);
    return played;
  }

  stopSpeaking(notify = true) {
    if (this.audio) { try { this.audio.pause(); this.audio.src = ''; } catch (e) {} this.audio = null; }
    if (this.fallbackTimer) { clearTimeout(this.fallbackTimer); this.fallbackTimer = null; }
    if (this.finishTimer) { clearTimeout(this.finishTimer); this.finishTimer = null; }
    this.speaking = false;
    if (notify && this.onSpeechEnd) { const cb = this.onSpeechEnd; this.onSpeechEnd = null; cb(); }
  }

  _finishSpeaking() {
    if (!this.speaking) return;
    this.speaking = false;
    if (this.fallbackTimer) { clearTimeout(this.fallbackTimer); this.fallbackTimer = null; }
    const cb = this.onSpeechEnd; this.onSpeechEnd = null;
    if (cb) cb();
  }

  _setupAnalyser(audio) {
    try {
      const Ctx = window.AudioContext || window.webkitAudioContext;
      if (!Ctx) return;
      if (!this.audioCtx) { this.audioCtx = new Ctx(); this.analyser = this.audioCtx.createAnalyser(); this.analyser.fftSize = 256; this.dataArray = new Uint8Array(this.analyser.fftSize); }
      if (this._mediaSource) { try { this._mediaSource.disconnect(); } catch (e) {} }
      this._mediaSource = this.audioCtx.createMediaElementSource(audio);
      this._mediaSource.connect(this.analyser);
      this.analyser.connect(this.audioCtx.destination);
      if (this.audioCtx.state === 'suspended') this.audioCtx.resume().catch(() => {});
    } catch (e) { this.analyser = null; }
  }

  // ------------------------------------------------------------------ //
  // Boucle d'animation
  // ------------------------------------------------------------------ //
  _loop() {
    requestAnimationFrame(this._loop);
    const dt = Math.min(this.clock.getDelta(), 0.05);
    this.time += dt;
    this._update(dt);
    this.renderer.render(this.scene, this.camera);
  }

  _basePose() {
    const t = this.time;
    const p = {
      armLz: -0.22, armLx: 0.0, armLy: 0.0, elbLz: -0.22, elbLx: 0.0,
      armRz: 0.22, armRx: 0.0, armRy: 0.0, elbRz: 0.22, elbRx: 0.0,
      headX: 0.0, headY: 0.0, headZ: 0.0, rootRotZ: 0.0, hop: 0.0,
      mouthW: 1.0, mouthH: 0.75, browTilt: 0.0, browY: 0.0, eyeScale: 1.0,
      fingerL: false, fingerR: false, emblemGlow: 0.5
    };
    const emotion = this.emotion;
    if (emotion === 'concerned' || emotion === 'serious') { p.browTilt = 0.36; p.browY = -0.02; p.mouthH = 0.55; p.mouthW = 0.9; }
    if (emotion === 'surprised') { p.browTilt = -0.1; p.browY = 0.035; p.eyeScale = 1.12; p.mouthH = 1.5; p.mouthW = 0.85; }
    if (emotion === 'happy' || emotion === 'encouraging') { p.browTilt = -0.12; p.browY = 0.02; p.eyeScale = 0.86; p.mouthW = 1.35; p.mouthH = 1.05; }
    if (emotion === 'surprised') p.browTilt = -0.12;

    const state = this.state;
    if (state === 'idle') {
      p.armLz = -0.22 + Math.sin(t * 1.5) * 0.03;
      p.armRz = 0.22 - Math.sin(t * 1.5) * 0.03;
      p.headX = Math.sin(t * 1.1) * 0.035;
      p.headY = Math.sin(t * 0.7) * 0.05;
    } else if (state === 'listening') {
      p.headZ = 0.08; p.headX = 0.04 + Math.sin(t * 2) * 0.02; p.eyeScale = 1.08;
      p.armLz = -0.18; p.armRz = 0.32; p.elbRz = 0.9; p.armRx = -0.35;
    } else if (state === 'thinking') {
      p.armRz = -0.62; p.armRx = -0.95; p.armRy = 0.25; p.elbRz = -1.72; p.elbRx = -0.25;
      p.armLz = -0.28; p.elbLz = -0.55;
      p.headZ = 0.1 + Math.sin(t * 1.6) * 0.025; p.headX = -0.06; p.headY = 0.18;
      p.eyeScale = 0.9; p.mouthH = 0.42; p.mouthW = 0.75; p.browTilt = 0.12;
    } else if (state === 'pointing') {
      p.armRz = 1.5; p.armRx = -0.22; p.armRy = 0.05; p.elbRz = 0.04; p.elbRx = 0.0; p.fingerR = true;
      p.armLz = -0.3; p.elbLz = -0.35;
      p.headY = 0.3; p.headX = 0.02; p.rootRotZ = -0.02;
    } else if (state === 'warning') {
      p.armRz = 0.7; p.armRx = -1.28; p.armRy = -0.15; p.elbRz = 0.85; p.elbRx = 0.0; p.fingerR = false;
      p.armLz = -0.35; p.elbLz = -0.55;
      p.headX = -0.04; p.headY = -0.04 + Math.sin(t * 1.8) * 0.03;
    } else if (state === 'celebrating') {
      const w = Math.sin(t * 5.2);
      p.armLz = -2.28 + w * 0.12; p.elbLz = -0.35; p.armRz = 2.28 + w * 0.12; p.elbRz = 0.35;
      p.hop = Math.abs(Math.sin(t * 3.4)) * 0.09;
      p.headZ = Math.sin(t * 3.4) * 0.05; p.headX = -0.04;
    } else if (state === 'explaining' || state === 'speaking') {
      const w = Math.sin(t * 3.2);
      p.armRz = 0.75 + 0.22 * w; p.armRx = -0.72; p.elbRz = 0.95 + 0.18 * Math.sin(t * 3.2 + 0.7);
      p.armLz = -0.42 - 0.1 * Math.sin(t * 3.2 + 1.2); p.elbLz = -0.6;
      p.headX = Math.sin(t * 2.3) * 0.045; p.headY = Math.sin(t * 1.3) * 0.08; p.rootRotZ = 0.015 * Math.sin(t * 2.1);
    }
    // suivi léger du pointeur
    if (state === 'idle' || state === 'explaining' || state === 'speaking') {
      p.headY += this.pointer.x * 0.08;
      p.headX += this.pointer.y * 0.04;
    }
    return p;
  }

  _applyGesture(p) {
    const t = this.time;
    if (!this.gestures.length) return p;
    const g = this.gestures[this.gestureIndex];
    if (!g) return p;
    const local = t - this.gestureStart;
    if (local > (g.duration || 2.0)) {
      this.gestureIndex += 1;
      this.gestureStart = t;
      if (this.gestureIndex >= this.gestures.length) { this.gestures = []; this.gestureIndex = 0; }
      return this._applyGesture(p);
    }
    const type = g.type;
    if (type === 'point') {
      p.armRz = 1.52; p.armRx = -0.25; p.armRy = 0.06; p.elbRz = 0.04; p.elbRx = 0.0; p.fingerR = true;
      p.headY = 0.3; p.headX = 0.02; p.rootRotZ = -0.025;
      p.armLz = -0.32; p.elbLz = -0.45;
    } else if (type === 'warn_shake') {
      p.headY = Math.sin(local * 13) * 0.3; p.headZ = Math.sin(local * 13) * 0.06;
      p.browTilt = 0.42; p.mouthH = 0.5; p.mouthW = 0.82;
      p.armRz = 0.72; p.armRx = -1.25; p.elbRz = 0.8;
    } else if (type === 'nod') {
      p.headX = Math.sin(local * 10) * 0.17; p.headY *= 0.4;
    } else if (type === 'celebrate') {
      const w = Math.sin(local * 8);
      p.armLz = -2.35 + w * 0.18; p.elbLz = -0.3; p.armRz = 2.35 + w * 0.18; p.elbRz = 0.3;
      p.hop = Math.abs(Math.sin(local * 7)) * 0.13; p.browTilt = -0.2; p.mouthW = 1.4; p.mouthH = 1.4;
      p.eyeScale = 0.82;
    } else if (type === 'explain') {
      const w = Math.sin(local * 4.4);
      p.armRz = 0.78 + 0.28 * w; p.armRx = -0.78; p.elbRz = 0.95 + 0.22 * Math.sin(local * 4.4 + 0.8);
      p.armLz = -0.42 - 0.12 * Math.sin(local * 4.4 + 1.4); p.elbLz = -0.6;
      p.headX = Math.sin(local * 3.1) * 0.06;
    }
    return p;
  }

  _update(dt) {
    const k = 1 - Math.exp(-dt * 9.5);
    const pose = this._applyGesture(this._basePose());

    this.armL.rotation.x += (pose.armLx - this.armL.rotation.x) * k;
    this.armL.rotation.y += (pose.armLy - this.armL.rotation.y) * k;
    this.armL.rotation.z += (pose.armLz - this.armL.rotation.z) * k;
    this.armR.rotation.x += (pose.armRx - this.armR.rotation.x) * k;
    this.armR.rotation.y += (pose.armRy - this.armR.rotation.y) * k;
    this.armR.rotation.z += (pose.armRz - this.armR.rotation.z) * k;
    this.elbowL.rotation.z += (pose.elbLz - this.elbowL.rotation.z) * k;
    this.elbowR.rotation.z += (pose.elbRz - this.elbowR.rotation.z) * k;
    this.fingerL.visible = pose.fingerL;
    this.fingerR.visible = pose.fingerR;

    this.head.rotation.x += (pose.headX - this.head.rotation.x) * k;
    this.head.rotation.y += (pose.headY - this.head.rotation.y) * k;
    this.head.rotation.z += (pose.headZ - this.head.rotation.z) * k;
    this.root.rotation.z += (pose.rootRotZ - this.root.rotation.z) * k;
    this.root.position.y = 0.18 + Math.sin(this.time * 1.7) * 0.035 + pose.hop;
    this.emblem.rotation.y = this.time * 1.2;
    this.ring.rotation.z = this.time * 0.35;
    this.ring2.rotation.z = -this.time * 0.22;
    this.ringMat.opacity = 0.55 + 0.25 * Math.sin(this.time * 2.4);

    // sourcils
    const browTarget = pose.browTilt;
    if (this.browL) this.browL.rotation.z += (browTarget - this.browL.rotation.z) * k;
    if (this.browR) this.browR.rotation.z += (-browTarget - this.browR.rotation.z) * k;
    if (this.browL) this.browL.position.y += ((0.205 + pose.browY) - this.browL.position.y) * k;
    if (this.browR) this.browR.position.y += ((0.205 + pose.browY) - this.browR.position.y) * k;

    // clignements + regard
    this.blinkTimer -= dt;
    if (this.blinkTimer <= 0 && this.blinkActive <= 0) { this.blinkActive = 0.13; this.blinkTimer = 2.2 + Math.random() * 3.2; }
    let eyeY = pose.eyeScale;
    if (this.blinkActive > 0) { this.blinkActive -= dt; eyeY *= 0.12; }
    for (const eye of this.eyes) {
      eye.scale.y += ((eyeY * 1.0) - eye.scale.y) * Math.min(1, dt * 22);
    }

    // bouche + lip-sync
    let mouthH = pose.mouthH, mouthW = pose.mouthW;
    if (this.speaking) {
      const elapsed = performance.now() - this.speechStart;
      if (elapsed > this.speechDuration) { this._finishSpeaking(); }
      let amp = 0;
      if (this.analyser && this.audioCtx && this.audioCtx.state === 'running') {
        try {
          this.analyser.getByteTimeDomainData(this.dataArray);
          let sum = 0;
          for (let i = 0; i < this.dataArray.length; i++) { const v = (this.dataArray[i] - 128) / 128; sum += v * v; }
          amp = Math.min(1, Math.sqrt(sum / this.dataArray.length) * 5.2);
        } catch (e) { amp = 0; }
      }
      const pseudo = Math.abs(Math.sin(this.time * 11.3) * Math.sin(this.time * 5.1)) * 0.85;
      if (amp < 0.06) amp = pseudo;
      this.amp = this.amp * 0.55 + amp * 0.45;
      mouthH = 0.45 + this.amp * 2.5;
      mouthW = 0.95 + this.amp * 0.28;
      for (const eye of this.eyes) { eye.scale.y += ((pose.eyeScale * 1.02) - eye.scale.y) * k; }
    } else {
      this.amp *= 0.8;
    }
    this.mouth.scale.x += (mouthW - this.mouth.scale.x) * Math.min(1, dt * 18);
    this.mouth.scale.y += (mouthH - this.mouth.scale.y) * Math.min(1, dt * 22);
    this.mouth.position.y += ((-0.115 - Math.min(0.03, (mouthH - 0.75) * 0.015)) - this.mouth.position.y) * k;
    this.head.position.y = 2.42 + Math.sin(this.time * 1.7) * 0.012;

    // intensité lumineuse selon l'état
    const glow = this.state === 'celebrating' ? 1.9 : this.state === 'warning' ? 1.35 : this.speaking ? 1.75 : 1.5;
    this.glowMat.emissiveIntensity += (glow - this.glowMat.emissiveIntensity) * Math.min(1, dt * 5);
  }
}

export { STATE_LABELS };
