/**
 * WEB-005 — FMX Evolution Scroll Cinema Controller
 * Zero-dependency reversible scroll-scrubbed video hero (Desktop 16:9 & Mobile 9:16).
 *
 * Assets: Meta SAM 2.1 (Apache 2.0) clean matte over #040714 -> #0D0720 obsidian/indigo studio.
 * Sequence: 226 frames, 9.417 s, 24 fps, GOP=6, -bf 0, silent.
 */

const ACTS = [
    {
        id: 1,
        progress: 0.04,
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
        progress: 0.96,
        code: 'ACT 03 // SISTEMAS CONECTADOS',
        tag: 'ORQUESTACIÓN FMX',
        title: 'WhatsApp, IA, n8n, CRM y pagos en un solo flujo',
        desc: 'Soluciones integrales de automatización, IA y sistemas. Esta experiencia es una muestra viva de nuestra ingeniería.',
        chip: 'systems',
    },
];

const MEDIA_MAP = {
    desktop: {
        webm: 'assets/cinema/fmx-evolution-desktop-16x9.webm',
        mp4: 'assets/cinema/fmx-evolution-desktop-16x9.mp4',
        posterWebp: 'assets/cinema/poster-desktop-16x9.webp',
        posterJpg: 'assets/cinema/poster-desktop-16x9.jpg',
        finalWebp: 'assets/cinema/final-desktop-16x9.webp',
    },
    mobile: {
        webm: 'assets/cinema/fmx-evolution-mobile-9x16.webm',
        mp4: 'assets/cinema/fmx-evolution-mobile-9x16.mp4',
        posterWebp: 'assets/cinema/poster-mobile-9x16.webp',
        posterJpg: 'assets/cinema/poster-mobile-9x16.jpg',
        finalWebp: 'assets/cinema/final-mobile-9x16.webp',
    },
};

const clamp01 = (v) => Math.max(0, Math.min(1, v));

function getStageFromProgress(p) {
    if (p < 0.34) return 1;
    if (p < 0.69) return 2;
    return 3;
}

function initCinemaHero() {
    const section = document.getElementById('inicio');
    const video = section?.querySelector('.hero-cinema-video');
    const posterPicture = section?.querySelector('.hero-cinema-poster');
    const posterImg = section?.querySelector('.hero-cinema-poster-img');
    if (!section || !video || !posterImg) return;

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
    const reducedMotion = !!(window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches);
    const conn = navigator.connection || navigator.mozConnection || navigator.webkitConnection;
    const saveData = !!(conn && (conn.saveData || conn.effectiveType === 'slow-2g'));
    const isMobile = () => !!(window.matchMedia && window.matchMedia('(max-width: 768px)').matches);

    let isStaticFallback = forceFallback || saveData;
    const variant = isMobile() ? 'mobile' : 'desktop';
    const assets = MEDIA_MAP[variant];

    const state = {
        mode: isStaticFallback ? 'poster-fallback' : (reducedMotion ? 'cinema-scroll-reduced' : 'cinema-scroll'),
        variant,
        src: '',
        progress: 0,
        targetProgress: 0,
        stage: 1,
        duration: 0,
        videoReady: false,
        rafId: 0,
        pendingSeekTime: null,
        triedMp4Fallback: false,
    };

    const setPosterForStage = (stageId) => {
        if (!isStaticFallback) return;
        const isFinal = stageId === 3;
        const nextWebp = isFinal ? assets.finalWebp : assets.posterWebp;
        const nextImgFallback = isFinal ? assets.finalWebp : assets.posterJpg;
        if (posterPicture) {
            const sources = posterPicture.querySelectorAll('source');
            sources.forEach((s) => {
                const media = s.getAttribute('media') || '';
                const isMobileSource = media.includes('max-width: 768px');
                const targetAssets = isMobileSource ? MEDIA_MAP.mobile : MEDIA_MAP.desktop;
                if (s.getAttribute('type') === 'image/webp') {
                    s.setAttribute('srcset', isFinal ? targetAssets.finalWebp : targetAssets.posterWebp);
                } else if (s.getAttribute('type') === 'image/jpeg') {
                    // Keep valid JPEG MIME type on JPEG sources
                    s.setAttribute('srcset', targetAssets.posterJpg);
                }
            });
        }
        const targetSrc = isFinal ? nextWebp : nextImgFallback;
        if (posterImg.getAttribute('src') !== targetSrc) {
            posterImg.setAttribute('src', targetSrc);
        }
    };

    const publishDebug = () => {
        window.__FMX_HERO__ = {
            mode: state.mode,
            variant: state.variant,
            src: state.src,
            progress: Number(state.progress.toFixed(4)),
            targetProgress: Number(state.targetProgress.toFixed(4)),
            stage: state.stage,
            duration: Number((video.duration || state.duration || 0).toFixed(3)),
            currentTime: Number((video.currentTime || 0).toFixed(3)),
            readyState: video.readyState,
            seeking: video.seeking,
            reducedMotion,
            staticMode: isStaticFallback,
            scrollY: Math.round(window.scrollY),
        };
    };

    const updateUI = (p) => {
        const clamped = clamp01(p);
        const pct = Math.round(clamped * 100);
        if (progressBar) {
            progressBar.style.transform = `scaleX(${Math.max(0.04, clamped).toFixed(4)})`;
        }
        if (progressLabel) {
            progressLabel.textContent = `EVO ${String(pct).padStart(2, '0')}%`;
        }

        const nextStage = getStageFromProgress(clamped);
        if (nextStage !== state.stage) {
            state.stage = nextStage;
            section.dataset.stage = String(nextStage);
            if (actCard) actCard.dataset.stage = String(nextStage);

            const act = ACTS[nextStage - 1];
            if (act) {
                if (actCode) actCode.textContent = act.code;
                if (actTag) actTag.textContent = act.tag;
                if (actTitle) actTitle.textContent = act.title;
                if (actDesc) actDesc.textContent = act.desc;
                nodeChips.forEach((chip) => {
                    chip.classList.toggle('is-active', chip.dataset.node === act.chip);
                });
            }

            stepBtns.forEach((btn) => {
                const active = Number(btn.dataset.stage) === nextStage;
                btn.classList.toggle('is-active', active);
                btn.setAttribute('aria-pressed', String(active));
            });

            setPosterForStage(nextStage);
        }
    };

    const computeScrollProgress = () => {
        const rect = section.getBoundingClientRect();
        const scrollable = Math.max(1, rect.height - window.innerHeight);
        return clamp01(-rect.top / scrollable);
    };

    const seekVideoTo = (targetTime) => {
        if (!state.videoReady || video.readyState < 2 || !Number.isFinite(state.duration) || state.duration <= 0) {
            return;
        }
        const safeTime = Math.max(0, Math.min(state.duration - 0.04, targetTime));
        if (Math.abs(video.currentTime - safeTime) <= 0.015) return;
        if (video.seeking) {
            state.pendingSeekTime = safeTime;
            return;
        }
        state.pendingSeekTime = null;
        try {
            video.currentTime = safeTime;
        } catch {
            // Ignore transient range-seek errors while buffering
        }
    };

    const tick = () => {
        state.rafId = 0;
        const diff = state.targetProgress - state.progress;
        if (reducedMotion) {
            // 1:1 user-driven scrub without inertia/drift under reduced motion
            state.progress = state.targetProgress;
        } else if (Math.abs(diff) > 0.0004) {
            state.progress += diff * 0.18;
        } else {
            state.progress = state.targetProgress;
        }

        updateUI(state.progress);
        if (state.videoReady && state.duration > 0) {
            seekVideoTo(state.progress * state.duration);
        }
        publishDebug();

        if (!reducedMotion && Math.abs(state.targetProgress - state.progress) > 0.0004) {
            state.rafId = window.requestAnimationFrame(tick);
        }
    };

    const scheduleTick = () => {
        if (!state.rafId) {
            state.rafId = window.requestAnimationFrame(tick);
        }
    };

    const onScrollOrResize = () => {
        if (isStaticFallback) return;
        state.targetProgress = computeScrollProgress();
        scheduleTick();
    };

    // Chapter buttons: navigate scroll smoothly in scroll mode, or switch poster in static mode
    stepBtns.forEach((btn) => {
        btn.addEventListener('click', () => {
            const stageId = Number(btn.dataset.stage) || 1;
            const act = ACTS[stageId - 1];
            if (!act) return;

            const targetP = stageId === 1 ? 0 : act.progress;

            if (isStaticFallback) {
                state.targetProgress = targetP;
                state.progress = targetP;
                updateUI(targetP);
                publishDebug();
                return;
            }

            const rect = section.getBoundingClientRect();
            const sectionTop = window.scrollY + rect.top;
            const scrollable = Math.max(0, rect.height - window.innerHeight);
            window.scrollTo({
                top: sectionTop + targetP * scrollable,
                behavior: reducedMotion ? 'auto' : 'smooth',
            });
        });
    });

    section.dataset.renderMode = state.mode;
    section.dataset.variant = state.variant;

    // Initial static / data-saver fallback path: zero video bytes fetched
    if (isStaticFallback) {
        section.classList.add('is-static-fallback');
        if (forceFallback) section.classList.add('is-fallback-forced');
        state.progress = 0.04;
        state.targetProgress = 0.04;
        updateUI(0.04);
        publishDebug();
        return;
    }

    // Adaptive codec selection: prefer lighter VP9 WebM with automatic H.264 MP4 fallback
    const canWebm = video.canPlayType('video/webm; codecs="vp9"') !== '';
    const loadSource = (url) => {
        state.src = url;
        video.setAttribute('preload', 'auto');
        video.src = url;
        video.load();
    };

    const onVideoReady = () => {
        state.duration = Number.isFinite(video.duration) && video.duration > 0 ? video.duration : 9.417;
        state.videoReady = true;
        try {
            video.pause();
        } catch {
            // noop
        }
        section.classList.add('is-video-ready');
        state.targetProgress = computeScrollProgress();
        state.progress = state.targetProgress;
        updateUI(state.progress);
        seekVideoTo(state.progress * state.duration);
        publishDebug();
    };

    video.addEventListener('loadeddata', onVideoReady, { once: true });
    video.addEventListener('canplay', () => {
        if (!state.videoReady) onVideoReady();
    }, { once: true });
    video.addEventListener('seeked', () => {
        if (state.pendingSeekTime !== null) {
            const nextT = state.pendingSeekTime;
            state.pendingSeekTime = null;
            seekVideoTo(nextT);
        }
        publishDebug();
    });
    video.addEventListener('error', () => {
        if (!state.triedMp4Fallback && state.src !== assets.mp4) {
            state.triedMp4Fallback = true;
            loadSource(assets.mp4);
        } else {
            // Double media failure (WebM + MP4): safely activate static poster fallback
            isStaticFallback = true;
            state.mode = 'poster-fallback-error';
            section.dataset.renderMode = state.mode;
            section.classList.remove('is-video-ready');
            section.classList.add('is-static-fallback');
            setPosterForStage(state.stage);
            publishDebug();
        }
    });

    state.targetProgress = computeScrollProgress();
    state.progress = state.targetProgress;
    updateUI(state.progress);
    loadSource(canWebm ? assets.webm : assets.mp4);
    publishDebug();

    window.addEventListener('scroll', onScrollOrResize, { passive: true });
    window.addEventListener('resize', onScrollOrResize, { passive: true });
}

if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', initCinemaHero, { once: true });
} else {
    initCinemaHero();
}
