/**
 * WEB-006 — FMX Commercial Experience Controller
 * Interactive simulated architecture flow (#soluciones) + case study filter (#casos).
 * Zero external dependencies · Zero live API calls · Explicitly simulated demo data.
 */

const SCENARIOS = {
    ventas: {
        label: 'Ventas y pedidos',
        channel: 'Canal simulado · Ventas',
        avatar: 'V1',
        incoming: 'Hola, ¿tienen disponible el combo clásico para recoger hoy? Serían 2 piezas.',
        outcome: 'Pedido estructurado en CRM/Sheets, resumen enviado por WhatsApp y alerta enviada a preparación.',
        ctaText: 'Quiero automatizar mis ventas',
        ctaHref: 'https://wa.me/5217711258884?text=Hola%2C%20prob%C3%A9%20el%20recorrido%20de%20Ventas%20en%20fmxaiflows.online%20y%20quiero%20automatizar%20pedidos',
        steps: [
            {
                id: 1,
                node: 'WhatsApp',
                code: '01 / 05 · WHATSAPP',
                tag: 'Datos ilustrativos',
                title: 'Recepción del mensaje sin perder contexto',
                desc: 'El cliente escribe desde tu anuncio, sitio web o QR. WhatsApp Business Cloud API entrega el mensaje a tu flujo con identificador de sesión.',
                reply: '¡Hola! Soy el asistente de ejemplo. Enseguida reviso disponibilidad del combo clásico.',
                input: 'texto: "2 combos clásicos para hoy"',
                process: 'Webhook oficial Meta Cloud API',
                output: 'evento_normalizado (wa_id + mensaje)',
            },
            {
                id: 2,
                node: 'IA',
                code: '02 / 05 · INTELIGENCIA IA',
                tag: 'Datos ilustrativos',
                title: 'Interpretación de intención, producto y cantidad',
                desc: 'El agente analiza el lenguaje natural del cliente, detecta intención de compra, extrae producto y solicita únicamente el dato faltante (sucursal u hora).',
                reply: 'Perfecto: 2× Combo Clásico para recoger hoy. ¿A qué nombre y hora aproximada te lo apartamos?',
                input: 'mensaje + historial reciente',
                process: 'Clasificación LLM estructurada (JSON)',
                output: '{ intencion: "pedido", qty: 2 }',
            },
            {
                id: 3,
                node: 'n8n',
                code: '03 / 05 · ORQUESTACIÓN N8N',
                tag: 'Datos ilustrativos',
                title: 'Reglas de negocio y consulta de catálogo',
                desc: 'n8n valida horario operativo, consulta catálogo/precios vigentes en tu hoja o ERP y arma el resumen del pedido sin errores de captura.',
                reply: 'Confirmado: hay disponibilidad en sucursal centro. Total ilustrativo calculado desde catálogo.',
                input: '{ producto: "combo_clasico", qty: 2 }',
                process: 'Validación de stock + cálculo',
                output: 'pedido_validado (estado: por_confirmar)',
            },
            {
                id: 4,
                node: 'CRM',
                code: '04 / 05 · CRM / HOJA',
                tag: 'Datos ilustrativos',
                title: 'Registro trazable de cliente y oportunidad',
                desc: 'Cada pedido queda guardado con origen, estado y datos de contacto en tu CRM o Google Sheets para seguimiento comercial y recompra.',
                reply: 'Tu orden de ejemplo quedó registrada. Te envío el resumen para confirmar.',
                input: 'pedido_validado + perfil',
                process: 'Upsert en CRM / Google Sheets',
                output: 'folio_demo_registrado',
            },
            {
                id: 5,
                node: 'Acción',
                code: '05 / 05 · ACCIÓN Y SEGUIMIENTO',
                tag: 'Datos ilustrativos',
                title: 'Confirmación al cliente y alerta interna',
                desc: 'Se envía el resumen al cliente con opción de liga de pago o recolección y se notifica al equipo de cocina/ventas por WhatsApp, Telegram o correo.',
                reply: '¡Listo! Resumen enviado y equipo notificado para preparar tu pedido de demostración.',
                input: 'folio_demo_registrado',
                process: 'Plantilla WA + notificación interna',
                output: 'orden_en_preparacion + seguimiento',
            },
        ],
    },
    agenda: {
        label: 'Agenda y citas',
        channel: 'Canal simulado · Agenda',
        avatar: 'A2',
        incoming: 'Buenas tardes, busco una valoración esta semana, de preferencia por la tarde.',
        outcome: 'Espacio validado en calendario, ficha creada en CRM y recordatorio automático programado.',
        ctaText: 'Quiero automatizar mi agenda',
        ctaHref: 'https://wa.me/5217711258884?text=Hola%2C%20prob%C3%A9%20el%20recorrido%20de%20Agenda%20en%20fmxaiflows.online%20y%20quiero%20automatizar%20citas',
        steps: [
            {
                id: 1,
                node: 'WhatsApp',
                code: '01 / 05 · WHATSAPP',
                tag: 'Datos ilustrativos',
                title: 'Entrada conversacional desde campañas o web',
                desc: 'El prospecto solicita cita directamente en WhatsApp sin llenar formularios largos ni esperar horario de oficina.',
                reply: '¡Hola! Con gusto te ayudo a encontrar un horario disponible esta semana.',
                input: 'texto: "valoración esta semana"',
                process: 'Webhook oficial Meta Cloud API',
                output: 'solicitud_cita_entrante',
            },
            {
                id: 2,
                node: 'IA',
                code: '02 / 05 · INTELIGENCIA IA',
                tag: 'Datos ilustrativos',
                title: 'Calificación previa y captura de preferencias',
                desc: 'El asistente identifica el tipo de servicio, filtra urgencia o requisitos básicos y solicita preferencia de día/turno.',
                reply: '¿Prefieres miércoles o jueves por la tarde? También indícame tu nombre para apartar el espacio.',
                input: 'solicitud_cita_entrante',
                process: 'Extracción de servicio + turno',
                output: '{ tipo: "valoracion", turno: "tarde" }',
            },
            {
                id: 3,
                node: 'n8n',
                code: '03 / 05 · ORQUESTACIÓN N8N',
                tag: 'Datos ilustrativos',
                title: 'Consulta real de disponibilidad y reglas',
                desc: 'n8n revisa espacios libres en Google Calendar o sistema de agenda, evita traslapes y respeta bloques de descanso o ubicación.',
                reply: 'Tengo espacios disponibles de ejemplo: jueves 16:30 h o viernes 17:00 h. ¿Cuál prefieres?',
                input: 'rango_semanal + reglas_horario',
                process: 'Consulta Calendar + filtro de huecos',
                output: 'slots_libres[]',
            },
            {
                id: 4,
                node: 'CRM',
                code: '04 / 05 · CRM / AGENDA',
                tag: 'Datos ilustrativos',
                title: 'Alta del evento y actualización de ficha',
                desc: 'Al confirmar el usuario, se reserva el bloque en calendario y se actualiza la ficha del prospecto con notas de la conversación.',
                reply: 'Aparté el horario ilustrativo del jueves 16:30 h y actualicé tu registro.',
                input: 'slot_elegido + datos_cliente',
                process: 'Create Event + Update CRM',
                output: 'cita_confirmada_id',
            },
            {
                id: 5,
                node: 'Acción',
                code: '05 / 05 · ACCIÓN Y RECORDATORIO',
                tag: 'Datos ilustrativos',
                title: 'Ubicación, confirmación y recordatorio previo',
                desc: 'El cliente recibe confirmación con ubicación y el flujo programa un recordatorio previo para reducir inasistencias o reprogramar a tiempo.',
                reply: '¡Cita confirmada (demo)! Te envié ubicación y recordatorio programado antes de tu visita.',
                input: 'cita_confirmada_id',
                process: 'Confirmación WA + trigger previo',
                output: 'recordatorio_programado',
            },
        ],
    },
    soporte: {
        label: 'Soporte y seguimiento',
        channel: 'Canal simulado · Soporte',
        avatar: 'S3',
        incoming: 'Hola, ya realicé mi solicitud ayer pero tengo una duda sobre el estado de mi trámite.',
        outcome: 'Consulta clasificada, historial verificado, ticket documentado y aviso al área responsable.',
        ctaText: 'Quiero automatizar mi soporte',
        ctaHref: 'https://wa.me/5217711258884?text=Hola%2C%20prob%C3%A9%20el%20recorrido%20de%20Soporte%20en%20fmxaiflows.online%20y%20quiero%20automatizar%20seguimiento',
        steps: [
            {
                id: 1,
                node: 'WhatsApp',
                code: '01 / 05 · WHATSAPP',
                tag: 'Datos ilustrativos',
                title: 'Recepción centralizada de consultas y reportes',
                desc: 'Todos los mensajes de postventa, estatus o incidencias entran por un único canal oficial sin dispersarse en teléfonos personales.',
                reply: 'Hola, con gusto reviso el estatus de tu solicitud de ejemplo. Dame un momento.',
                input: 'texto: "duda estado de trámite"',
                process: 'Webhook oficial Meta Cloud API',
                output: 'consulta_soporte_entrante',
            },
            {
                id: 2,
                node: 'IA',
                code: '02 / 05 · INTELIGENCIA IA',
                tag: 'Datos ilustrativos',
                title: 'Clasificación por tema, prioridad y datos clave',
                desc: 'La IA distingue dudas frecuentes de casos urgentes y pide solo el folio o correo necesario para ubicar el expediente.',
                reply: 'Para ubicar tu expediente ilustrativo, ¿me compartes tu número de folio o correo?',
                input: 'consulta_soporte_entrante',
                process: 'Triage de categoría y prioridad',
                output: '{ tema: "estatus", escalar: "si_falta" }',
            },
            {
                id: 3,
                node: 'n8n',
                code: '03 / 05 · ORQUESTACIÓN N8N',
                tag: 'Datos ilustrativos',
                title: 'Consulta de historial y enrutamiento inteligente',
                desc: 'n8n cruza el identificador con tu base de datos u hoja de control; responde dudas de estatus o enruta al departamento técnico correspondiente.',
                reply: 'Ubicamos un expediente de ejemplo en etapa de revisión con documentación completa.',
                input: 'folio_cliente',
                process: 'Lookup BD/Sheets + reglas triage',
                output: 'estado_expediente + area_asignada',
            },
            {
                id: 4,
                node: 'CRM',
                code: '04 / 05 · TICKET / CRM',
                tag: 'Datos ilustrativos',
                title: 'Registro del caso con contexto resumido',
                desc: 'Se crea o actualiza el ticket incluyendo resumen generado por IA para que tu equipo no tenga que releer toda la conversación.',
                reply: 'Dejé nota en tu ticket de ejemplo para dar seguimiento continuo sin repetir datos.',
                input: 'estado_expediente + resumen_ia',
                process: 'Create/Update Ticket en CRM',
                output: 'ticket_contexto_listo',
            },
            {
                id: 5,
                node: 'Acción',
                code: '05 / 05 · RESPUESTA Y ESCALAMIENTO',
                tag: 'Datos ilustrativos',
                title: 'Seguimiento transparente y alerta al equipo',
                desc: 'El cliente recibe actualización clara y, si requiere intervención humana, el asesor recibe alerta inmediata en Telegram, Slack o correo.',
                reply: 'Actualización enviada (demo) y notificación interna al asesor asignado para continuar.',
                input: 'ticket_contexto_listo',
                process: 'Respuesta WA + alerta Telegram/Slack',
                output: 'caso_en_seguimiento',
            },
        ],
    },
};

const BUS_DASH = 1000;

function initCommercialExperience() {
    const solSection = document.getElementById('soluciones');
    const casosSection = document.getElementById('casos');
    if (!solSection && !casosSection) return;

    const reducedMotion = !!(window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches);

    const state = {
        scenario: 'ventas',
        step: 1,
        totalSteps: 5,
        simulating: false,
        timerId: 0,
        activeFilter: 'all',
        visibleCases: 0,
    };

    const publishState = () => {
        window.__FMX_COMMERCIAL__ = {
            scenario: state.scenario,
            step: state.step,
            totalSteps: state.totalSteps,
            simulating: state.simulating,
            activeFilter: state.activeFilter,
            visibleCases: state.visibleCases,
        };
    };

    // ---------------- Solutions Interactive Flow ----------------
    if (solSection) {
        const tabs = Array.from(solSection.querySelectorAll('.fmx-scenario-tab'));
        const nodeBtns = Array.from(solSection.querySelectorAll('.fmx-node'));
        const playBtn = solSection.querySelector('[data-action="simulate"]');
        const nextBtn = solSection.querySelector('[data-action="next"]');
        const busFill = solSection.querySelector('.fmx-bus-fill');

        const waAvatar = solSection.querySelector('[data-sim="avatar"]');
        const waChannel = solSection.querySelector('[data-sim="channel"]');
        const waIncoming = solSection.querySelector('[data-sim="incoming"]');
        const waReplyLabel = solSection.querySelector('[data-sim="reply-label"]');
        const waReply = solSection.querySelector('[data-sim="reply"]');
        const waOutcome = solSection.querySelector('[data-sim="outcome"]');

        const insStep = solSection.querySelector('[data-ins="step"]');
        const insTag = solSection.querySelector('[data-ins="tag"]');
        const insTitle = solSection.querySelector('[data-ins="title"]');
        const insDesc = solSection.querySelector('[data-ins="desc"]');
        const insInput = solSection.querySelector('[data-ins="input"]');
        const insProcess = solSection.querySelector('[data-ins="process"]');
        const insOutput = solSection.querySelector('[data-ins="output"]');
        const insCta = solSection.querySelector('[data-ins="cta"]');

        const stopSimulation = () => {
            if (state.timerId) {
                window.clearInterval(state.timerId);
                state.timerId = 0;
            }
            state.simulating = false;
            if (playBtn) {
                playBtn.classList.remove('is-running');
                playBtn.setAttribute('aria-pressed', 'false');
                playBtn.textContent = 'Simular recorrido';
            }
        };

        const render = () => {
            const sc = SCENARIOS[state.scenario] || SCENARIOS.ventas;
            const st = sc.steps[state.step - 1] || sc.steps[0];

            tabs.forEach((tab) => {
                const selected = tab.dataset.scenario === state.scenario;
                tab.setAttribute('aria-selected', String(selected));
                tab.tabIndex = selected ? 0 : -1;
            });

            nodeBtns.forEach((btn) => {
                const id = Number(btn.dataset.step);
                const active = id === state.step;
                const complete = id < state.step;
                btn.classList.toggle('is-active', active);
                btn.classList.toggle('is-complete', complete);
                btn.setAttribute('aria-pressed', String(active));
            });

            if (busFill) {
                const ratio = (state.step - 1) / (state.totalSteps - 1);
                busFill.setAttribute('stroke-dasharray', String(BUS_DASH));
                busFill.setAttribute('stroke-dashoffset', String(Math.round(BUS_DASH * (1 - ratio))));
            }

            if (waAvatar) waAvatar.textContent = sc.avatar;
            if (waChannel) waChannel.textContent = sc.channel;
            if (waIncoming) waIncoming.textContent = sc.incoming;
            if (waReplyLabel) waReplyLabel.textContent = `Etapa ${String(st.id).padStart(2, '0')} · ${st.node} (simulado)`;
            if (waReply) waReply.textContent = st.reply;
            if (waOutcome) waOutcome.textContent = sc.outcome;

            if (insStep) insStep.textContent = st.code;
            if (insTag) insTag.textContent = st.tag;
            if (insTitle) insTitle.textContent = st.title;
            if (insDesc) insDesc.textContent = st.desc;
            if (insInput) insInput.textContent = st.input;
            if (insProcess) insProcess.textContent = st.process;
            if (insOutput) insOutput.textContent = st.output;
            if (insCta) {
                insCta.textContent = `${sc.ctaText} →`;
                insCta.setAttribute('href', sc.ctaHref);
            }

            publishState();
        };

        tabs.forEach((tab) => {
            tab.addEventListener('click', () => {
                const nextScenario = tab.dataset.scenario;
                if (!nextScenario || !SCENARIOS[nextScenario]) return;
                stopSimulation();
                state.scenario = nextScenario;
                state.step = 1;
                render();
            });
        });

        nodeBtns.forEach((btn) => {
            btn.addEventListener('click', () => {
                stopSimulation();
                state.step = Number(btn.dataset.step) || 1;
                render();
            });
        });

        if (nextBtn) {
            nextBtn.addEventListener('click', () => {
                stopSimulation();
                state.step = state.step >= state.totalSteps ? 1 : state.step + 1;
                render();
            });
        }

        if (playBtn) {
            playBtn.addEventListener('click', () => {
                if (state.simulating) {
                    stopSimulation();
                    publishState();
                    return;
                }
                state.simulating = true;
                playBtn.classList.add('is-running');
                playBtn.setAttribute('aria-pressed', 'true');
                playBtn.textContent = 'Detener demo';
                if (state.step >= state.totalSteps) state.step = 1;
                render();

                const intervalMs = reducedMotion ? 1500 : 1150;
                state.timerId = window.setInterval(() => {
                    if (state.step >= state.totalSteps) {
                        stopSimulation();
                        publishState();
                        return;
                    }
                    state.step += 1;
                    render();
                }, intervalMs);
            });
        }

        render();
    }

    // ---------------- Cases Filter ----------------
    if (casosSection) {
        const filterBtns = Array.from(casosSection.querySelectorAll('[data-case-filter]'));
        const cards = Array.from(casosSection.querySelectorAll('[data-case-category]'));

        const applyFilter = (filterValue) => {
            state.activeFilter = filterValue || 'all';
            let count = 0;
            cards.forEach((card) => {
                const cats = (card.dataset.caseCategory || '').split(/\s+/);
                const show = state.activeFilter === 'all' || cats.includes(state.activeFilter);
                card.hidden = !show;
                if (show) count += 1;
            });
            state.visibleCases = count;
            filterBtns.forEach((btn) => {
                btn.setAttribute('aria-pressed', String(btn.dataset.caseFilter === state.activeFilter));
            });
            publishState();
        };

        filterBtns.forEach((btn) => {
            btn.addEventListener('click', () => applyFilter(btn.dataset.caseFilter));
        });

        applyFilter('all');
    } else {
        publishState();
    }
}

if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', initCommercialExperience, { once: true });
} else {
    initCommercialExperience();
}
