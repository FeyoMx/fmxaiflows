/**
 * WEB-001-NEON — FMX Evolution Experience
 * Realtime Three.js (WebGL2) + GSAP ScrollTrigger hero choreography.
 *
 * Original Maxi mascot procedural rig (faithful to Alfredo's authorized references):
 * - Act 01 (0.00–0.33): WhatsApp — Ceramic toy Maxi greeting, green/cyan incoming signal pulses.
 * - Act 02 (0.33–0.68): IA — Morphs to advanced metallic armor + holographic hexagonal FMX core.
 * - Act 03 (0.68–1.00): Sistemas Conectados — 5-node 3D constellation with live data packets.
 *
 * Colab GLB slot: reads assets/3d/manifest.json and only loads glbPath when glbReady === true.
 */

const THREE_CDN = 'three';
const GLTF_LOADER_CDN = 'three/addons/loaders/GLTFLoader.js';
const DRACO_LOADER_CDN = 'three/addons/loaders/DRACOLoader.js';
const DRACO_DECODER_PATH = 'https://www.gstatic.com/draco/versioned/decoders/1.5.7/';

const ACTS = [
    {
        id: 1,
        progress: 0.08,
        code: 'ACT 01 // WHATSAPP',
        tag: 'ENTRADA 24/7',
        title: 'De caos de mensajes a recepción inteligente',
        desc: 'Maxi atiende cada conversación en WhatsApp Business Cloud API al instante para calificar leads y dar seguimiento oportuno.',
        chip: 'whatsapp',
    },
    {
        id: 2,
        progress: 0.50,
        code: 'ACT 02 // INTELIGENCIA IA',
        tag: 'EVOLUCIÓN NEURAL',
        title: 'Núcleo holográfico que entiende y califica',
        desc: 'Modelos de IA integrados interpretan pedidos, citas y objeciones en tiempo real, escalando a tu equipo solo cuando aporta valor.',
        chip: 'ai',
    },
    {
        id: 3,
        progress: 0.92,
        code: 'ACT 03 // SISTEMAS CONECTADOS',
        tag: 'ORQUESTACIÓN FMX',
        title: 'WhatsApp, IA, n8n, CRM y pagos en un solo flujo',
        desc: 'Soluciones integrales de automatización, IA y sistemas. Esta experiencia es una muestra viva de nuestra ingeniería.',
        chip: 'systems',
    },
];

const clamp01 = (v) => Math.max(0, Math.min(1, v));
const lerp = (a, b, t) => a + (b - a) * t;
const smoothstep = (e0, e1, x) => {
    const t = clamp01((x - e0) / (e1 - e0));
    return t * t * (3 - 2 * t);
};

function hasWebGL() {
    try {
        const c = document.createElement('canvas');
        return !!(c.getContext('webgl2') || c.getContext('webgl'));
    } catch {
        return false;
    }
}

function getStageFromProgress(p) {
    if (p < 0.34) return 1;
    if (p < 0.69) return 2;
    return 3;
}

function initHeroEvolution() {
    const section = document.getElementById('inicio');
    const stageEl = section?.querySelector('.hero-evo-stage');
    const canvas = section?.querySelector('.hero-evo-canvas');
    if (!section || !stageEl || !canvas) return;

    const actCard = section.querySelector('.hero-evo-act-card');
    const actCode = section.querySelector('.hero-evo-act-code');
    const actTag = section.querySelector('.hero-evo-act-tag');
    const actTitle = section.querySelector('.hero-evo-act-title');
    const actDesc = section.querySelector('.hero-evo-act-desc');
    const progressBar = section.querySelector('.hero-evo-progress-bar');
    const progressLabel = section.querySelector('.hero-evo-progress-label');
    const stepBtns = Array.from(section.querySelectorAll('.hero-evo-step'));
    const nodeChips = Array.from(section.querySelectorAll('.hero-evo-node-chip'));

    const params = new URLSearchParams(window.location.search);
    const forceFallback = params.get('fallback') === '1';
    const reducedMotion = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    const isMobileQuery = window.matchMedia && window.matchMedia('(max-width: 768px)');

    const state = {
        webglReady: false,
        fallbackActive: true,
        glbLoaded: false,
        stage: 1,
        progress: 0.08,
        targetProgress: 0.08,
        manualMode: false,
        visible: true,
        mode: 'fallback-colab-media',
        pointerX: 0,
        pointerY: 0,
        pointerTargetX: 0,
        pointerTargetY: 0,
        renderNow: null,
    };

    const setRenderMode = (mode, glbLoaded = false) => {
        state.mode = mode;
        state.glbLoaded = glbLoaded;
        section.dataset.renderMode = mode;
        section.dataset.glbLoaded = String(glbLoaded);
    };

    setRenderMode('fallback-colab-media', false);

    // Gracefully hide Colab fallback media container if poster fails to load (reveals SVG fallback)
    const fallbackMedia = section.querySelector('.hero-evo-fallback-media');
    const fallbackImg = section.querySelector('.hero-evo-fallback-img');
    const fallbackVideo = section.querySelector('.hero-evo-fallback-video');
    if (fallbackImg && fallbackMedia) {
        fallbackImg.addEventListener('error', () => {
            fallbackMedia.classList.add('is-media-missing');
        });
    }
    if (fallbackVideo && reducedMotion) {
        fallbackVideo.pause();
    }

    function updateHUD(progress) {
        const p = clamp01(progress);
        const stageNum = getStageFromProgress(p);
        const act = ACTS[stageNum - 1];

        if (progressBar) {
            progressBar.style.transform = `scaleX(${Math.max(0.06, p).toFixed(4)})`;
        }
        if (progressLabel) {
            progressLabel.textContent = `EVO ${String(Math.round(p * 100)).padStart(2, '0')}%`;
        }

        if (stageNum !== state.stage || !actCard?.dataset.stage) {
            state.stage = stageNum;
            if (actCard) actCard.dataset.stage = String(stageNum);
            if (actCode) actCode.textContent = act.code;
            if (actTag) actTag.textContent = act.tag;
            if (actTitle) actTitle.textContent = act.title;
            if (actDesc) actDesc.textContent = act.desc;

            stepBtns.forEach((btn) => {
                const active = Number(btn.dataset.stage) === stageNum;
                btn.classList.toggle('is-active', active);
                btn.setAttribute('aria-pressed', String(active));
            });

            nodeChips.forEach((chip) => {
                chip.classList.toggle('is-active', chip.dataset.node === act.chip);
            });

            section.dataset.stage = String(stageNum);
        }
    }

    function setStage(stageNum, { scroll = true } = {}) {
        const act = ACTS[Math.max(0, Math.min(2, Number(stageNum) - 1))];
        if (!act) return;
        const isMobile = isMobileQuery ? isMobileQuery.matches : window.innerWidth <= 768;

        if (!scroll || isMobile || forceFallback || reducedMotion) {
            state.manualMode = true;
            if (window.gsap && !reducedMotion) {
                window.gsap.to(state, {
                    targetProgress: act.progress,
                    duration: 0.9,
                    ease: 'power3.out',
                    overwrite: true,
                    onUpdate: () => updateHUD(state.targetProgress),
                });
            } else {
                state.targetProgress = act.progress;
                state.progress = act.progress;
                updateHUD(act.progress);
                if (typeof state.renderNow === 'function') state.renderNow();
            }
            return;
        }

        const totalScrollable = section.offsetHeight - window.innerHeight;
        if (totalScrollable > 100) {
            const targetY = section.offsetTop + totalScrollable * act.progress;
            window.scrollTo({ top: targetY, behavior: 'smooth' });
        } else {
            state.targetProgress = act.progress;
            updateHUD(act.progress);
            if (typeof state.renderNow === 'function') state.renderNow();
        }
    }

    stepBtns.forEach((btn) => {
        btn.addEventListener('click', () => {
            setStage(Number(btn.dataset.stage), { scroll: true });
        });
    });

    // Expose read-only / inspection hook for verification & Astra integration
    window.__FMX_HERO__ = {
        get webglReady() { return state.webglReady; },
        get fallbackActive() { return state.fallbackActive; },
        get glbLoaded() { return state.glbLoaded; },
        get stage() { return state.stage; },
        get progress() { return Number(state.progress.toFixed(3)); },
        get mode() { return state.mode; },
        setStage,
    };

    updateHUD(0.08);

    // Always try real WebGL unless explicitly forced to ?fallback=1 or WebGL is unavailable.
    // Under prefers-reduced-motion: render real static WebGL on-demand (no continuous loop).
    const canTryWebGL = !forceFallback && hasWebGL();
    if (!canTryWebGL) {
        if (forceFallback) section.classList.add('is-fallback-forced');
        setRenderMode(forceFallback ? 'fallback-colab-media' : 'no-webgl-fallback', false);
        return;
    }

    // Bind scroll progress via GSAP ScrollTrigger (desktop) with native fallback
    let scrollTriggerInstance = null;
    function setupScrollChoreography() {
        const isMobile = isMobileQuery ? isMobileQuery.matches : window.innerWidth <= 768;
        if (scrollTriggerInstance) {
            scrollTriggerInstance.kill();
            scrollTriggerInstance = null;
        }

        if (isMobile) {
            state.manualMode = true;
            return;
        }
        state.manualMode = false;

        if (window.gsap && window.ScrollTrigger) {
            window.gsap.registerPlugin(window.ScrollTrigger);
            scrollTriggerInstance = window.ScrollTrigger.create({
                trigger: section,
                start: 'top top',
                end: 'bottom bottom',
                scrub: 0.75,
                onUpdate: (self) => {
                    state.targetProgress = self.progress;
                    updateHUD(self.progress);
                },
            });
            state.targetProgress = scrollTriggerInstance.progress || 0.08;
            updateHUD(state.targetProgress);
        } else {
            const onScroll = () => {
                const rect = section.getBoundingClientRect();
                const total = Math.max(1, section.offsetHeight - window.innerHeight);
                const p = clamp01(-rect.top / total);
                state.targetProgress = p;
                updateHUD(p);
            };
            window.addEventListener('scroll', onScroll, { passive: true });
            onScroll();
        }
    }

    setupScrollChoreography();
    if (isMobileQuery && isMobileQuery.addEventListener) {
        isMobileQuery.addEventListener('change', setupScrollChoreography);
    }

    // Subtle pointer parallax (desktop only)
    const onPointerMove = (e) => {
        if (isMobileQuery && isMobileQuery.matches) return;
        state.pointerTargetX = (e.clientX / window.innerWidth - 0.5) * 2;
        state.pointerTargetY = (e.clientY / window.innerHeight - 0.5) * 2;
    };
    window.addEventListener('pointermove', onPointerMove, { passive: true });

    // Defer Three.js import until after first paint for snappy FCP
    const scheduleBoot = window.requestIdleCallback
        ? (cb) => window.requestIdleCallback(cb, { timeout: 220 })
        : (cb) => setTimeout(cb, 60);

    scheduleBoot(() => {
        bootThreeScene({ THREE_CDN, section, stageEl, canvas, state, setRenderMode, reducedMotion, updateHUD }).catch((err) => {
            console.warn('[FMX Hero] Fallback activo (WebGL/CDN):', err?.message || err);
            state.webglReady = false;
            state.fallbackActive = true;
            setRenderMode('fallback-colab-media', false);
        });
    });
}

async function checkColabManifest() {
    try {
        const res = await fetch('assets/3d/manifest.json', { cache: 'no-store' });
        if (!res.ok) return null;
        return await res.json();
    } catch {
        return null;
    }
}

async function bootThreeScene({ THREE_CDN, section, stageEl, canvas, state, setRenderMode, reducedMotion }) {
    const [THREE, manifest] = await Promise.all([
        import(THREE_CDN),
        checkColabManifest(),
    ]);

    const renderer = new THREE.WebGLRenderer({
        canvas,
        antialias: true,
        alpha: true,
        powerPreference: 'high-performance',
    });

    const getIsMobile = () => window.innerWidth <= 768;
    const setSize = () => {
        const w = stageEl.clientWidth || window.innerWidth;
        const h = stageEl.clientHeight || window.innerHeight;
        renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, getIsMobile() ? 1.5 : 2));
        renderer.setSize(w, h, false);
        return { w, h };
    };

    const { w: initW, h: initH } = setSize();
    renderer.outputColorSpace = THREE.SRGBColorSpace;
    renderer.toneMapping = THREE.ACESFilmicToneMapping;
    renderer.toneMappingExposure = 1.18;

    const scene = new THREE.Scene();
    scene.fog = new THREE.FogExp2(0x060a1e, 0.068);

    const camera = new THREE.PerspectiveCamera(36, initW / Math.max(1, initH), 0.1, 60);
    camera.position.set(0, 0.55, 6.2);

    // Procedural PBR Studio Environment (zero external HDR download)
    const pmrem = new THREE.PMREMGenerator(renderer);
    const envScene = new THREE.Scene();
    envScene.background = new THREE.Color(0x050814);

    const panelGeo = new THREE.PlaneGeometry(8, 5);
    const makePanel = (color, intensity, pos, lookAt) => {
        const m = new THREE.Mesh(
            panelGeo,
            new THREE.MeshBasicMaterial({ color: new THREE.Color(color).multiplyScalar(intensity), side: THREE.DoubleSide })
        );
        m.position.set(...pos);
        m.lookAt(...lookAt);
        envScene.add(m);
    };
    makePanel(0xffffff, 2.2, [4, 5, 5], [0, 0, 0]);
    makePanel(0x00d9ff, 3.4, [-6, 2, 2], [0, 0, 0]);
    makePanel(0x8b5cf6, 3.0, [6, 1.5, -3], [0, 0, 0]);
    makePanel(0x0066ff, 1.8, [0, -5, 3], [0, 0, 0]);
    const envRT = pmrem.fromScene(envScene, 0.035);
    scene.environment = envRT.texture;
    pmrem.dispose();

    // Cinematic 3-point lighting
    scene.add(new THREE.HemisphereLight(0x6bb8ff, 0x1e0e3a, 0.72));

    const keyLight = new THREE.DirectionalLight(0xeef6ff, 2.2);
    keyLight.position.set(3.5, 5.2, 4.8);
    scene.add(keyLight);

    const blueRim = new THREE.PointLight(0x00d9ff, 18, 16, 1.6);
    blueRim.position.set(-3.2, 1.8, 1.8);
    scene.add(blueRim);

    const violetRim = new THREE.PointLight(0x9333ea, 22, 18, 1.5);
    violetRim.position.set(3.4, 1.2, -2.0);
    scene.add(violetRim);

    const coreLight = new THREE.PointLight(0x00d9ff, 0, 6, 1.8);
    coreLight.position.set(0, 0.12, 0.85);
    scene.add(coreLight);

    // Master hero group (shifted right on desktop so left editorial copy stays uncluttered)
    const worldGroup = new THREE.Group();
    scene.add(worldGroup);

    // =============================================
    // Dynamic LED Visor Eye CanvasTexture (Canonical Maxi)
    // =============================================
    const eyeCanvas = document.createElement('canvas');
    eyeCanvas.width = 512;
    eyeCanvas.height = 256;
    const eyeCtx = eyeCanvas.getContext('2d');
    const eyeTexture = new THREE.CanvasTexture(eyeCanvas);
    eyeTexture.colorSpace = THREE.SRGBColorSpace;
    let lastEyeKey = '';

    function drawMaxiEyes(stage, blink = 0, time = 0) {
        const key = `${stage}-${Math.round(blink * 10)}-${Math.round((time * 4) % 12)}`;
        if (key === lastEyeKey) return;
        lastEyeKey = key;

        const w = 512, h = 256;
        eyeCtx.clearRect(0, 0, w, h);

        // Obsidian screen backdrop with faint micro-grid
        eyeCtx.fillStyle = '#03060f';
        eyeCtx.fillRect(0, 0, w, h);
        eyeCtx.strokeStyle = 'rgba(0, 217, 255, 0.05)';
        eyeCtx.lineWidth = 1;
        for (let y = 0; y < h; y += 12) {
            eyeCtx.beginPath();
            eyeCtx.moveTo(0, y);
            eyeCtx.lineTo(w, y);
            eyeCtx.stroke();
        }

        const scaleY = Math.max(0.12, 1 - blink);
        eyeCtx.save();
        eyeCtx.translate(0, h / 2);
        eyeCtx.scale(1, scaleY);
        eyeCtx.translate(0, -h / 2);

        const glow = '#00E5FF';
        eyeCtx.shadowColor = '#00C8FF';
        eyeCtx.shadowBlur = 24;

        const centers = [166, 346];
        const cy = 128;

        if (stage === 1) {
            // Canonical happy LED arcs (Extract-the-cute-robot-mascot-from-the-r.png)
            eyeCtx.strokeStyle = glow;
            eyeCtx.lineWidth = 24;
            eyeCtx.lineCap = 'round';
            centers.forEach((cx) => {
                eyeCtx.beginPath();
                eyeCtx.arc(cx, cy + 28, 52, Math.PI * 1.15, Math.PI * 1.85);
                eyeCtx.stroke();
                // Crisp inner LED highlight
                eyeCtx.strokeStyle = '#B8F7FF';
                eyeCtx.lineWidth = 9;
                eyeCtx.beginPath();
                eyeCtx.arc(cx, cy + 28, 52, Math.PI * 1.18, Math.PI * 1.82);
                eyeCtx.stroke();
                eyeCtx.strokeStyle = glow;
                eyeCtx.lineWidth = 24;
            });
        } else if (stage === 2) {
            // Analytical glowing AI optical lenses (FMX-Maxi-Escena-02-Mensaje.jpg)
            centers.forEach((cx) => {
                const grad = eyeCtx.createRadialGradient(cx, cy, 8, cx, cy, 48);
                grad.addColorStop(0, '#E0FFFF');
                grad.addColorStop(0.55, '#00D9FF');
                grad.addColorStop(1, 'rgba(0, 102, 255, 0.25)');
                eyeCtx.fillStyle = grad;
                eyeCtx.beginPath();
                eyeCtx.arc(cx, cy, 44, 0, Math.PI * 2);
                eyeCtx.fill();

                eyeCtx.strokeStyle = '#A855F7';
                eyeCtx.lineWidth = 5;
                eyeCtx.beginPath();
                eyeCtx.arc(cx, cy, 56, time * 1.8, time * 1.8 + Math.PI * 1.25);
                eyeCtx.stroke();
            });
        } else {
            // Connected orchestration optics — sharp rounded tech eyes + telemetry rings
            centers.forEach((cx) => {
                eyeCtx.fillStyle = '#00E5FF';
                eyeCtx.beginPath();
                eyeCtx.roundRect(cx - 42, cy - 30, 84, 60, 26);
                eyeCtx.fill();

                eyeCtx.fillStyle = '#FFFFFF';
                eyeCtx.beginPath();
                eyeCtx.roundRect(cx - 18, cy - 12, 36, 24, 12);
                eyeCtx.fill();

                eyeCtx.strokeStyle = '#8B5CF6';
                eyeCtx.lineWidth = 4;
                eyeCtx.beginPath();
                eyeCtx.arc(cx, cy, 56, -time * 1.4, -time * 1.4 + Math.PI * 0.9);
                eyeCtx.stroke();
            });
        }

        eyeCtx.restore();
        eyeTexture.needsUpdate = true;
    }

    drawMaxiEyes(1, 0, 0);

    // =============================================
    // Canonical Maxi Procedural Rig
    // =============================================
    const maxi = new THREE.Group();
    worldGroup.add(maxi);

    // Materials that morph continuously: ceramic toy -> metallic titanium advanced
    const matShell = new THREE.MeshPhysicalMaterial({
        color: 0xf4f7ff,
        metalness: 0.14,
        roughness: 0.22,
        clearcoat: 1.0,
        clearcoatRoughness: 0.08,
    });
    const matArmorTrim = new THREE.MeshPhysicalMaterial({
        color: 0xdbeafe,
        metalness: 0.45,
        roughness: 0.24,
        clearcoat: 0.85,
    });
    const matJoint = new THREE.MeshStandardMaterial({
        color: 0x4c1d95,
        metalness: 0.78,
        roughness: 0.26,
    });
    const matInner = new THREE.MeshStandardMaterial({
        color: 0x0b1026,
        metalness: 0.85,
        roughness: 0.35,
    });
    const matVisorFrame = new THREE.MeshPhysicalMaterial({
        color: 0x070b18,
        metalness: 0.65,
        roughness: 0.12,
        clearcoat: 1.0,
    });
    const matVisorScreen = new THREE.MeshBasicMaterial({
        map: eyeTexture,
    });
    const matNeonCyan = new THREE.MeshStandardMaterial({
        color: 0x00d9ff,
        emissive: 0x00d9ff,
        emissiveIntensity: 2.2,
        metalness: 0.2,
        roughness: 0.15,
    });
    const matNeonViolet = new THREE.MeshStandardMaterial({
        color: 0x8b5cf6,
        emissive: 0x7c3aed,
        emissiveIntensity: 1.7,
        metalness: 0.3,
        roughness: 0.2,
    });
    const matNeonGreen = new THREE.MeshStandardMaterial({
        color: 0x25d366,
        emissive: 0x25d366,
        emissiveIntensity: 1.9,
        metalness: 0.1,
        roughness: 0.2,
    });

    // Helper: rounded box shape
    function roundedRectGeo(width, height, radius, depth) {
        const s = new THREE.Shape();
        const x = -width / 2, y = -height / 2;
        s.moveTo(x + radius, y);
        s.lineTo(x + width - radius, y);
        s.quadraticCurveTo(x + width, y, x + width, y + radius);
        s.lineTo(x + width, y + height - radius);
        s.quadraticCurveTo(x + width, y + height, x + width - radius, y + height);
        s.lineTo(x + radius, y + height);
        s.quadraticCurveTo(x, y + height, x, y + height - radius);
        s.lineTo(x, y + radius);
        s.quadraticCurveTo(x, y, x + radius, y);
        const geo = new THREE.ExtrudeGeometry(s, {
            depth,
            bevelEnabled: true,
            bevelSegments: 4,
            steps: 1,
            bevelSize: 0.045,
            bevelThickness: 0.045,
        });
        geo.center();
        return geo;
    }

    // HEAD GROUP
    const head = new THREE.Group();
    head.position.set(0, 1.02, 0);
    maxi.add(head);

    // Helmet (chibi rounded proportions matching authorized Maxi; Z kept behind visor plane)
    const helmet = new THREE.Mesh(new THREE.SphereGeometry(0.84, 48, 36), matShell);
    helmet.scale.set(1.12, 0.94, 0.84);
    head.add(helmet);

    // Helmet side armor plates (slide outward slightly during evolution)
    const cheekL = new THREE.Mesh(new THREE.SphereGeometry(0.42, 24, 18), matArmorTrim);
    cheekL.position.set(-0.62, -0.1, 0.18);
    cheekL.scale.set(0.55, 0.8, 0.9);
    head.add(cheekL);
    const cheekR = cheekL.clone();
    cheekR.position.x = 0.62;
    head.add(cheekR);

    // Canonical purple top crest + glowing glyph
    const crest = new THREE.Mesh(roundedRectGeo(0.32, 0.42, 0.08, 0.12), matJoint);
    crest.position.set(0, 0.72, 0.16);
    crest.rotation.x = -0.32;
    head.add(crest);

    const crestGlyph = new THREE.Mesh(roundedRectGeo(0.15, 0.17, 0.04, 0.03), matNeonCyan);
    crestGlyph.position.set(0, 0.76, 0.22);
    crestGlyph.rotation.x = -0.32;
    head.add(crestGlyph);

    // Headband arch
    const band = new THREE.Mesh(new THREE.TorusGeometry(0.88, 0.068, 16, 48, Math.PI), matJoint);
    band.position.set(0, 0.0, 0.0);
    band.scale.set(1.04, 0.96, 1.0);
    head.add(band);

    // Obsidian Visor Frame (proud of helmet front so eyes never clip)
    const visorFrame = new THREE.Mesh(roundedRectGeo(1.26, 0.80, 0.22, 0.26), matVisorFrame);
    visorFrame.position.set(0, -0.02, 0.60);
    head.add(visorFrame);

    // Glossy Visor Rim Glow
    const visorRim = new THREE.Mesh(roundedRectGeo(1.31, 0.85, 0.23, 0.02), matNeonViolet);
    visorRim.position.set(0, -0.02, 0.50);
    head.add(visorRim);

    // Dynamic LED Screen Plane (cleanly in front of visorFrame)
    const visorScreen = new THREE.Mesh(new THREE.PlaneGeometry(1.16, 0.64), matVisorScreen);
    visorScreen.position.set(0, -0.02, 0.785);
    head.add(visorScreen);

    // Canonical Headphones (purple metallic cups + electric blue neon rings)
    [-1, 1].forEach((side) => {
        const cup = new THREE.Mesh(new THREE.CylinderGeometry(0.32, 0.34, 0.22, 36), matJoint);
        cup.rotation.z = Math.PI / 2;
        cup.position.set(side * 0.95, 0, 0);
        head.add(cup);

        const cap = new THREE.Mesh(new THREE.CylinderGeometry(0.24, 0.26, 0.08, 32), matInner);
        cap.rotation.z = Math.PI / 2;
        cap.position.set(side * 1.05, 0, 0);
        head.add(cap);

        const ring = new THREE.Mesh(new THREE.TorusGeometry(0.235, 0.024, 14, 40), matNeonCyan);
        ring.rotation.y = Math.PI / 2;
        ring.position.set(side * 1.09, 0, 0);
        head.add(ring);
    });

    // NECK
    const neck = new THREE.Mesh(new THREE.CylinderGeometry(0.24, 0.28, 0.22, 32), matInner);
    neck.position.set(0, 0.26, 0);
    maxi.add(neck);
    const neckCollar = new THREE.Mesh(new THREE.TorusGeometry(0.27, 0.032, 12, 36), matJoint);
    neckCollar.rotation.x = Math.PI / 2;
    neckCollar.position.set(0, 0.22, 0);
    maxi.add(neckCollar);

    // TORSO
    const torsoGroup = new THREE.Group();
    torsoGroup.position.set(0, -0.22, 0);
    maxi.add(torsoGroup);

    const torsoCore = new THREE.Mesh(new THREE.SphereGeometry(0.56, 36, 28), matShell);
    torsoCore.scale.set(1.06, 1.08, 0.86);
    torsoGroup.add(torsoCore);

    // Chest inner mechanical socket (proud of torso front to prevent z-fighting)
    const chestSocket = new THREE.Mesh(new THREE.CylinderGeometry(0.25, 0.27, 0.14, 6), matInner);
    chestSocket.rotation.x = Math.PI / 2;
    chestSocket.rotation.z = Math.PI / 6;
    chestSocket.position.set(0, 0.08, 0.46);
    torsoGroup.add(chestSocket);

    const chestRim = new THREE.Mesh(new THREE.TorusGeometry(0.255, 0.022, 10, 6), matNeonViolet);
    chestRim.position.set(0, 0.08, 0.54);
    torsoGroup.add(chestRim);

    // Evolved Armor Wing/Vent Plates on back of torso (scale in Act 2–3)
    const backWings = [];
    [-1, 1].forEach((side) => {
        const wing = new THREE.Mesh(roundedRectGeo(0.26, 0.62, 0.08, 0.06), matArmorTrim);
        wing.position.set(side * 0.62, 0.14, -0.34);
        wing.rotation.set(0.18, side * -0.45, side * -0.36);
        const wingGlow = new THREE.Mesh(roundedRectGeo(0.06, 0.44, 0.02, 0.02), matNeonCyan);
        wingGlow.position.set(0, 0, 0.045);
        wing.add(wingGlow);
        wing.scale.setScalar(0.001);
        torsoGroup.add(wing);
        backWings.push(wing);
    });

    // ARMS (articulated shoulders, forearms, 4-finger canonical hands)
    function createArm(side) {
        const shoulderPivot = new THREE.Group();
        shoulderPivot.position.set(side * 0.64, 0.16, 0);
        torsoGroup.add(shoulderPivot);

        const pauldron = new THREE.Mesh(new THREE.SphereGeometry(0.23, 24, 18), matShell);
        pauldron.scale.set(1.05, 0.92, 0.95);
        shoulderPivot.add(pauldron);

        const pauldronBadge = new THREE.Mesh(new THREE.CylinderGeometry(0.11, 0.11, 0.06, 20), matJoint);
        pauldronBadge.rotation.z = Math.PI / 2;
        pauldronBadge.position.set(side * 0.21, 0.02, 0.02);
        shoulderPivot.add(pauldronBadge);

        const jointRing = new THREE.Mesh(new THREE.SphereGeometry(0.15, 20, 14), matJoint);
        jointRing.position.set(side * 0.04, -0.18, 0);
        shoulderPivot.add(jointRing);

        const forearmPivot = new THREE.Group();
        forearmPivot.position.set(side * 0.06, -0.22, 0);
        shoulderPivot.add(forearmPivot);

        const forearm = new THREE.Mesh(new THREE.CapsuleGeometry(0.15, 0.28, 12, 20), matShell);
        forearm.position.set(0, -0.20, 0);
        forearmPivot.add(forearm);

        const cuff = new THREE.Mesh(new THREE.TorusGeometry(0.145, 0.022, 10, 24), matNeonCyan);
        cuff.rotation.x = Math.PI / 2;
        cuff.position.set(0, -0.34, 0);
        forearmPivot.add(cuff);

        const hand = new THREE.Group();
        hand.position.set(0, -0.46, 0.02);
        forearmPivot.add(hand);

        const palm = new THREE.Mesh(new THREE.SphereGeometry(0.135, 18, 14), matShell);
        palm.scale.set(1.0, 0.92, 0.72);
        hand.add(palm);

        // 4 canonical rounded fingers with purple tips
        [-0.08, -0.025, 0.03, 0.085].forEach((fx, idx) => {
            const finger = new THREE.Mesh(new THREE.CapsuleGeometry(0.026, idx === 0 ? 0.06 : 0.09, 6, 10), matJoint);
            finger.position.set(fx * side, idx === 0 ? -0.06 : -0.11, 0.01);
            finger.rotation.z = side * (idx === 0 ? 0.55 : (fx * 1.4));
            hand.add(finger);
        });

        return { shoulderPivot, forearmPivot, pauldron };
    }

    const armL = createArm(-1);
    const armR = createArm(1);

    // PELVIS & LEGS & CANONICAL BOOTS
    const pelvis = new THREE.Mesh(new THREE.SphereGeometry(0.40, 24, 18), matJoint);
    pelvis.position.set(0, -0.74, 0);
    pelvis.scale.set(1.05, 0.55, 0.8);
    maxi.add(pelvis);

    [-1, 1].forEach((side) => {
        const leg = new THREE.Mesh(new THREE.CapsuleGeometry(0.17, 0.24, 12, 20), matShell);
        leg.position.set(side * 0.29, -1.04, 0);
        maxi.add(leg);

        const knee = new THREE.Mesh(new THREE.SphereGeometry(0.13, 16, 14), matJoint);
        knee.position.set(side * 0.29, -1.04, 0.12);
        maxi.add(knee);

        const boot = new THREE.Mesh(new THREE.SphereGeometry(0.24, 24, 18), matShell);
        boot.position.set(side * 0.30, -1.34, 0.09);
        boot.scale.set(0.95, 0.68, 1.28);
        maxi.add(boot);

        const sole = new THREE.Mesh(new THREE.CylinderGeometry(0.22, 0.24, 0.08, 24), matJoint);
        sole.position.set(side * 0.30, -1.46, 0.09);
        sole.scale.set(1.0, 1.0, 1.28);
        maxi.add(sole);

        const bootStrip = new THREE.Mesh(new THREE.TorusGeometry(0.20, 0.016, 8, 28, Math.PI), matNeonViolet);
        bootStrip.position.set(side * 0.30, -1.39, 0.11);
        bootStrip.rotation.x = Math.PI / 2;
        bootStrip.rotation.z = -Math.PI;
        bootStrip.scale.set(1.0, 1.22, 1.0);
        maxi.add(bootStrip);
    });

    // =============================================
    // Holographic Hexagonal FMX Core (Emerges in Act 2–3)
    // =============================================
    const holoGroup = new THREE.Group();
    holoGroup.position.set(0, -0.14, 0.66);
    maxi.add(holoGroup);

    const crystalGeo = new THREE.IcosahedronGeometry(0.32, 0);
    const crystalMat = new THREE.MeshPhysicalMaterial({
        color: 0x8b5cf6,
        emissive: 0x4f46e5,
        emissiveIntensity: 1.6,
        metalness: 0.1,
        roughness: 0.08,
        transmission: 0.72,
        thickness: 0.5,
        transparent: true,
        opacity: 0.88,
    });
    const crystal = new THREE.Mesh(crystalGeo, crystalMat);
    holoGroup.add(crystal);

    const crystalWire = new THREE.LineSegments(
        new THREE.EdgesGeometry(new THREE.IcosahedronGeometry(0.36, 0)),
        new THREE.LineBasicMaterial({ color: 0x00e5ff, transparent: true, opacity: 0.9 })
    );
    holoGroup.add(crystalWire);

    const holoRingA = new THREE.Mesh(new THREE.TorusGeometry(0.50, 0.012, 10, 64), matNeonCyan);
    holoRingA.rotation.x = Math.PI * 0.36;
    holoGroup.add(holoRingA);

    const holoRingB = new THREE.Mesh(new THREE.TorusGeometry(0.62, 0.010, 10, 64), matNeonViolet);
    holoRingB.rotation.set(Math.PI * 0.52, Math.PI * 0.3, 0);
    holoGroup.add(holoRingB);

    // Subtle ground energy platform / reflection disc
    const baseDisc = new THREE.Mesh(
        new THREE.RingGeometry(0.65, 1.55, 64),
        new THREE.MeshBasicMaterial({
            color: 0x0066ff,
            side: THREE.DoubleSide,
            transparent: true,
            opacity: 0.18,
            blending: THREE.AdditiveBlending,
            depthWrite: false,
        })
    );
    baseDisc.rotation.x = -Math.PI / 2;
    baseDisc.position.set(0, -1.52, 0);
    maxi.add(baseDisc);

    const baseGlowRing = new THREE.Mesh(
        new THREE.TorusGeometry(1.12, 0.014, 8, 64),
        matNeonCyan
    );
    baseGlowRing.rotation.x = Math.PI / 2;
    baseGlowRing.position.set(0, -1.51, 0);
    maxi.add(baseGlowRing);

    // =============================================
    // Connected Systems Constellation (5 Nodes + Bezier Data Packets)
    // =============================================
    const networkGroup = new THREE.Group();
    worldGroup.add(networkGroup);

    const nodeSpecs = [
        { name: 'WhatsApp', pos: [-2.15, 0.55, 0.55], color: 0x25d366 },
        { name: 'IA LLM', pos: [-1.65, 1.85, -0.35], color: 0x00d9ff },
        { name: 'n8n Core', pos: [1.95, 1.35, -0.25], color: 0x3b82f6 },
        { name: 'CRM / Sheets', pos: [2.25, -0.25, 0.35], color: 0xa855f7 },
        { name: 'Pagos & ERP', pos: [1.35, -1.42, 0.55], color: 0xff9500 },
    ];

    const packets = [];
    const nodeMeshes = [];

    nodeSpecs.forEach((spec, idx) => {
        const end = new THREE.Vector3(...spec.pos);
        const start = new THREE.Vector3(0, -0.14, 0.72);
        const mid = start.clone().lerp(end, 0.5);
        mid.y += idx % 2 === 0 ? 0.52 : -0.35;
        mid.z += 0.45;

        const curve = new THREE.QuadraticBezierCurve3(start, mid, end);
        const tubeGeo = new THREE.TubeGeometry(curve, 36, 0.014, 8, false);
        const tubeMat = new THREE.MeshBasicMaterial({
            color: spec.color,
            transparent: true,
            opacity: 0.0,
            blending: THREE.AdditiveBlending,
            depthWrite: false,
        });
        const tube = new THREE.Mesh(tubeGeo, tubeMat);
        networkGroup.add(tube);

        // Node orb + halo ring
        const orbGroup = new THREE.Group();
        orbGroup.position.copy(end);
        const orb = new THREE.Mesh(
            new THREE.OctahedronGeometry(0.18, 1),
            new THREE.MeshStandardMaterial({
                color: spec.color,
                emissive: spec.color,
                emissiveIntensity: 1.8,
                metalness: 0.4,
                roughness: 0.2,
            })
        );
        const halo = new THREE.Mesh(
            new THREE.TorusGeometry(0.28, 0.012, 8, 32),
            new THREE.MeshBasicMaterial({
                color: spec.color,
                transparent: true,
                opacity: 0.85,
            })
        );
        orbGroup.add(orb, halo);
        orbGroup.scale.setScalar(0.001);
        networkGroup.add(orbGroup);
        nodeMeshes.push({ orbGroup, orb, halo, tubeMat, idx });

        // Data packet pulses along each filament
        for (let k = 0; k < 2; k++) {
            const pMesh = new THREE.Mesh(
                new THREE.SphereGeometry(0.045, 10, 10),
                new THREE.MeshBasicMaterial({
                    color: 0xffffff,
                    transparent: true,
                    opacity: 0.0,
                })
            );
            networkGroup.add(pMesh);
            packets.push({ mesh: pMesh, curve, offset: idx * 0.19 + k * 0.5, speed: 0.36 + idx * 0.03 });
        }
    });

    // Ambient bioluminescent particle field
    const particleCount = getIsMobile() ? 90 : 180;
    const pPositions = new Float32Array(particleCount * 3);
    for (let i = 0; i < particleCount; i++) {
        pPositions[i * 3] = (Math.random() - 0.5) * 14;
        pPositions[i * 3 + 1] = (Math.random() - 0.5) * 8;
        pPositions[i * 3 + 2] = (Math.random() - 0.5) * 9 - 1.5;
    }
    const pGeo = new THREE.BufferGeometry();
    pGeo.setAttribute('position', new THREE.BufferAttribute(pPositions, 3));
    const pMat = new THREE.PointsMaterial({
        color: 0x38bdf8,
        size: 0.042,
        transparent: true,
        opacity: 0.55,
        blending: THREE.AdditiveBlending,
        depthWrite: false,
    });
    const particles = new THREE.Points(pGeo, pMat);
    scene.add(particles);

    // Optional Colab GLB Loader (replaces procedural Maxi rig when assets/3d/maxi-evolution.glb is ready)
    let glbRig = null;
    async function tryLoadColabGLB() {
        if (!manifest || !manifest.glbReady || !manifest.glbPath) {
            setRenderMode('webgl-procedural', false);
            return;
        }
        try {
            const [{ GLTFLoader }, { DRACOLoader }] = await Promise.all([
                import(GLTF_LOADER_CDN),
                import(DRACO_LOADER_CDN),
            ]);
            const draco = new DRACOLoader();
            draco.setDecoderPath(DRACO_DECODER_PATH);
            const loader = new GLTFLoader();
            loader.setDRACOLoader(draco);

            const gltf = await new Promise((resolve, reject) => {
                loader.load(manifest.glbPath, resolve, undefined, reject);
            });
            draco.dispose();

            const glbScene = gltf.scene;
            const box = new THREE.Box3().setFromObject(glbScene);
            const size = box.getSize(new THREE.Vector3());
            const center = box.getCenter(new THREE.Vector3());
            const targetHeight = 2.92;
            const s = size.y > 0.01 ? targetHeight / size.y : 1;

            const wrapper = new THREE.Group();
            glbScene.scale.setScalar(s);
            glbScene.position.set(-center.x * s, -center.y * s - 0.05, -center.z * s);
            wrapper.add(glbScene);

            const shellMats = [];
            const armorMats = [];
            const neonCyanMats = [];
            const neonVioletMats = [];
            let glbHolo = null;
            let glbRingA = null;
            let glbRingB = null;
            let glbHead = null;
            let glbArmR = null;
            let glbArmL = null;
            const glbWings = [];

            glbScene.traverse((obj) => {
                if (obj.name === 'FMX_Holo_Group') glbHolo = obj;
                if (obj.name === 'FMX_Holo_Ring_A') glbRingA = obj;
                if (obj.name === 'FMX_Holo_Ring_B') glbRingB = obj;
                if (obj.name === 'Maxi_Head') glbHead = obj;
                if (obj.name === 'Maxi_Arm_R') glbArmR = obj;
                if (obj.name === 'Maxi_Arm_L') glbArmL = obj;
                if (obj.name === 'Maxi_BackWing_L' || obj.name === 'Maxi_BackWing_R') {
                    glbWings.push({ obj, baseScale: obj.scale.clone() });
                }

                if (obj.isMesh && obj.material) {
                    const mats = Array.isArray(obj.material) ? obj.material : [obj.material];
                    mats.forEach((m) => {
                        if (m.name === 'Maxi_Shell_Pearl' && !shellMats.includes(m)) shellMats.push(m);
                        if (m.name === 'Maxi_Armor_Titanium' && !armorMats.includes(m)) armorMats.push(m);
                        if ((m.name === 'Maxi_Neon_Blue' || m.name === 'Maxi_LED_Cyan') && !neonCyanMats.includes(m)) neonCyanMats.push(m);
                        if (m.name === 'Maxi_Neon_Violet' && !neonVioletMats.includes(m)) neonVioletMats.push(m);
                    });
                }
            });

            // Swap procedural children for real Colab GLB while keeping energy pedestal ring
            maxi.children.slice().forEach((ch) => {
                if (ch !== baseDisc && ch !== baseGlowRing) ch.visible = false;
            });
            maxi.add(wrapper);

            glbRig = {
                wrapper,
                shellMats,
                armorMats,
                neonCyanMats,
                neonVioletMats,
                glbHolo,
                glbRingA,
                glbRingB,
                glbHead,
                glbArmR,
                glbArmL,
                glbWings,
            };
            setRenderMode('webgl-colab-glb', true);
            if (typeof state.renderNow === 'function') state.renderNow();
        } catch (err) {
            console.warn('[FMX Hero] GLB load failed, keeping procedural WebGL rig:', err?.message || err);
            setRenderMode('webgl-procedural', false);
        }
    }

    // Handle context loss gracefully
    canvas.addEventListener('webglcontextlost', (e) => {
        e.preventDefault();
        state.webglReady = false;
        state.fallbackActive = true;
        setRenderMode('fallback-colab-media', false);
        section.classList.remove('is-webgl-ready');
    });

    // Pause animation loop when hero leaves viewport
    if ('IntersectionObserver' in window) {
        const io = new IntersectionObserver((entries) => {
            state.visible = entries[0]?.isIntersecting ?? true;
        }, { threshold: 0.02 });
        io.observe(section);
    }

    const onResize = () => {
        const { w, h } = setSize();
        camera.aspect = w / Math.max(1, h);
        camera.updateProjectionMatrix();
        if (reducedMotion && typeof state.renderNow === 'function') state.renderNow();
    };
    window.addEventListener('resize', onResize, { passive: true });

    // First render frame marks WebGL ready and fades out SVG/media fallback
    const clock = new THREE.Clock();
    const colorPearl = new THREE.Color(0xf4f7ff);
    const colorTitanium = new THREE.Color(0xd2e3fc);
    const colorEmissiveOff = new THREE.Color(0x000000);
    const colorEmissiveOn = new THREE.Color(0x0b2545);

    let firstFrameDone = false;

    function renderFrame(instant = false) {
        const dt = instant ? 0.016 : Math.min(clock.getDelta(), 0.05);
        const t = reducedMotion ? 0 : clock.elapsedTime;
        const isMobile = getIsMobile();

        // Smooth interpolation (instant snap when reduced-motion is active)
        state.progress = instant || reducedMotion
            ? state.targetProgress
            : lerp(state.progress, state.targetProgress, Math.min(1, dt * 6.5));
        state.pointerX = reducedMotion ? 0 : lerp(state.pointerX, state.pointerTargetX, Math.min(1, dt * 4));
        state.pointerY = reducedMotion ? 0 : lerp(state.pointerY, state.pointerTargetY, Math.min(1, dt * 4));

        const p = state.progress;
        const evo = smoothstep(0.18, 0.72, p);          // Toy ceramic -> Metallic advanced
        const holoMix = smoothstep(0.28, 0.62, p);      // Holographic FMX core emergence
        const netMix = smoothstep(0.54, 0.90, p);       // 5-node constellation expansion
        const waPulse = 1.0 - smoothstep(0.32, 0.56, p);

        // Position Maxi cleanly in the right half on desktop with breathing room below navbar
        worldGroup.position.x = isMobile ? 0 : lerp(1.98, 1.56, netMix);
        worldGroup.position.y = isMobile ? -0.04 : lerp(-0.16, -0.10, holoMix);
        worldGroup.scale.setScalar(isMobile ? 0.88 : lerp(0.88, 0.80, netMix));

        // Camera cinematic arc (Act 1 full-body hero -> Act 2 push-in -> Act 3 pull-back)
        const camZ = isMobile
            ? lerp(6.25, 7.25, netMix)
            : lerp(7.95, 6.85, smoothstep(0.20, 0.55, p)) + netMix * 1.45;
        const camY = lerp(0.42, 0.66, holoMix) - state.pointerY * 0.16;
        const camX = Math.sin(p * Math.PI * 1.15) * (isMobile ? 0.16 : 0.28) + state.pointerX * 0.24;
        camera.position.set(camX, camY, camZ);
        camera.lookAt(worldGroup.position.x * (isMobile ? 0.05 : 0.26), -0.05, 0);

        // Maxi breathing float + yaw tracking
        maxi.position.y = reducedMotion ? 0 : Math.sin(t * 1.8) * 0.065;
        maxi.rotation.y = lerp(-0.24, 0.18, smoothstep(0.0, 0.55, p)) + (reducedMotion ? 0 : Math.sin(t * 0.55) * 0.08) + state.pointerX * 0.16;

        if (glbRig) {
            // Animate loaded Colab GLB Maxi materials, core, head & armor wings
            glbRig.shellMats.forEach((m) => {
                m.metalness = lerp(0.18, 0.86, evo);
                m.roughness = lerp(0.22, 0.16, evo);
                if (m.color) m.color.lerpColors(colorPearl, colorTitanium, evo);
                if (m.emissive) m.emissive.lerpColors(colorEmissiveOff, colorEmissiveOn, evo * 0.45);
            });
            glbRig.armorMats.forEach((m) => {
                m.metalness = lerp(0.52, 0.94, evo);
            });
            glbRig.neonCyanMats.forEach((m) => {
                if ('emissiveIntensity' in m) m.emissiveIntensity = lerp(1.9, 3.4, evo);
            });
            glbRig.neonVioletMats.forEach((m) => {
                if ('emissiveIntensity' in m) m.emissiveIntensity = lerp(1.4, 2.9, holoMix);
            });
            if (glbRig.glbHead) {
                glbRig.glbHead.rotation.x = state.pointerY * 0.1;
                glbRig.glbHead.rotation.y = -state.pointerX * 0.12;
            }
            if (glbRig.glbHolo) {
                const hs = Math.max(0.001, lerp(0.32, 1.15, holoMix));
                glbRig.glbHolo.scale.setScalar(hs);
                glbRig.glbHolo.rotation.y = t * 0.9;
            }
            if (glbRig.glbRingA) glbRig.glbRingA.rotation.z = t * 1.1;
            if (glbRig.glbRingB) glbRig.glbRingB.rotation.z = -t * 0.85;
            if (glbRig.glbWings.length) {
                glbRig.glbWings.forEach(({ obj, baseScale }) => {
                    const ws = lerp(0.75, 1.12, evo);
                    obj.scale.copy(baseScale).multiplyScalar(ws);
                });
            }
        } else {
            head.rotation.x = state.pointerY * 0.1 + Math.sin(t * 1.1) * 0.025;
            head.rotation.y = -state.pointerX * 0.12 + Math.sin(t * 0.7) * 0.05;

            // Material evolution: ceramic white toy -> titanium aerospace metallic
            matShell.metalness = lerp(0.14, 0.84, evo);
            matShell.roughness = lerp(0.24, 0.18, evo);
            matShell.color.lerpColors(colorPearl, colorTitanium, evo);
            matShell.emissive.lerpColors(colorEmissiveOff, colorEmissiveOn, evo * 0.55);
            matArmorTrim.metalness = lerp(0.35, 0.92, evo);
            matNeonViolet.emissiveIntensity = lerp(1.3, 2.8, holoMix);
            matNeonCyan.emissiveIntensity = lerp(1.8, 3.2, evo);

            // Cheek plates + back wings micro-expansion during evolution
            cheekL.position.x = -0.62 - evo * 0.06;
            cheekR.position.x = 0.62 + evo * 0.06;
            backWings.forEach((w) => {
                const ws = Math.max(0.001, evo);
                w.scale.set(ws, ws, ws);
            });

            // Arm choreography: Act 1 cheerful wave -> Act 2/3 orchestrating the holographic core
            const wave = Math.sin(t * 4.2) * 0.18 * (1 - evo);
            armL.shoulderPivot.rotation.set(
                lerp(-0.18, -0.78, holoMix),
                lerp(0.0, 0.36, holoMix),
                lerp(-0.24, -0.52, holoMix)
            );
            armL.forearmPivot.rotation.x = lerp(-0.12, -0.65, holoMix);

            armR.shoulderPivot.rotation.set(
                lerp(-0.32, -0.78, holoMix),
                lerp(0.18, -0.36, holoMix),
                lerp(0.92 + wave, 0.52, evo)
            );
            armR.forearmPivot.rotation.x = lerp(-0.72, -0.65, holoMix);

            // Holographic FMX core emergence + spin (cleanly in front of torso)
            const coreScale = Math.max(0.001, lerp(0.32, 1.05, holoMix));
            holoGroup.scale.setScalar(coreScale);
            holoGroup.position.z = lerp(0.62, 1.12, holoMix);
            holoGroup.position.y = -0.14 + Math.sin(t * 2.4) * 0.04 * holoMix;
            crystal.rotation.set(t * 0.55, t * 0.95, 0);
            crystalWire.rotation.set(-t * 0.4, t * 0.7, 0);
            holoRingA.rotation.z = t * 1.1;
            holoRingB.rotation.z = -t * 0.85;

            // Dynamic LED eyes + natural periodic blink
            const blinkCycle = (t % 4.6);
            const blink = !reducedMotion && blinkCycle > 4.44 ? Math.sin(((blinkCycle - 4.44) / 0.16) * Math.PI) : 0;
            drawMaxiEyes(state.stage, blink, t);
        }

        coreLight.intensity = lerp(2.0, 18.0, holoMix);
        blueRim.intensity = lerp(16, 28, evo);
        violetRim.intensity = lerp(18, 32, netMix);

        // Ground ring pulse
        baseGlowRing.rotation.z = t * 0.45;
        baseGlowRing.scale.setScalar(1 + (reducedMotion ? 0 : Math.sin(t * 2.1) * 0.03));

        // Connected Systems Constellation (5 nodes + live Bezier data packets)
        nodeMeshes.forEach(({ orbGroup, orb, halo, tubeMat, idx }) => {
            const localMix = clamp01(netMix * 1.35 - idx * 0.08);
            const isWA = idx === 0;
            const scaleVal = isWA ? Math.max(0.55 * waPulse + 0.001, localMix) : Math.max(0.001, localMix);
            orbGroup.scale.setScalar(scaleVal);
            orb.rotation.set(t * 0.8 + idx, t * 1.1, 0);
            halo.rotation.set((reducedMotion ? 0.3 : Math.sin(t + idx) * 0.4), t * 0.7, 0);
            tubeMat.opacity = isWA ? Math.max(0.45 * waPulse, localMix * 0.72) : localMix * 0.72;
        });

        packets.forEach((pk, i) => {
            const isWA = i < 2;
            const u = reducedMotion ? (pk.offset % 1) : ((t * pk.speed + pk.offset) % 1);
            const pos = pk.curve.getPoint(isWA && netMix < 0.4 ? 1 - u : u);
            pk.mesh.position.copy(pos);
            pk.mesh.material.opacity = isWA ? Math.max(0.85 * waPulse, netMix * 0.95) : netMix * 0.95;
        });

        // Slow particle constellation drift
        particles.rotation.y = t * 0.025 + state.pointerX * 0.04;

        renderer.render(scene, camera);

        if (!firstFrameDone) {
            firstFrameDone = true;
            state.webglReady = true;
            state.fallbackActive = false;
            section.classList.add('is-webgl-ready');
        }
    }

    state.renderNow = () => renderFrame(true);

    // Render initial WebGL frame immediately (uses procedural rig while GLB loads asynchronously)
    renderFrame(true);
    tryLoadColabGLB();

    if (!reducedMotion) {
        function animate() {
            requestAnimationFrame(animate);
            if (!state.visible) return;
            renderFrame(false);
        }
        animate();
    }
}

if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', initHeroEvolution);
} else {
    initHeroEvolution();
}
