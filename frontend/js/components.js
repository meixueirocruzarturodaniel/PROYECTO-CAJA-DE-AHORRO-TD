/**
 * components.js — Módulos de interfaz:
 * - Encabezado y Avisos Regulatorios
 * - KPIs Macro (Nivel 1)
 * - Catálogo completo de los 8 KPIs
 * - Causa Raíz de Cartera (Nivel 3)
 * - Auditoría y Calidad de Datos ETL
 */
window.DashboardComponents = {
    renderizarEncabezadoYAlertas: function (state) {
        const meta = state.data.metadata;
        const fmt = window.DashboardUtils;
        document.getElementById("metaFechaCorte").textContent = meta.fecha_corte;
        document.getElementById("metaValorUdi").textContent = `$${meta.valor_udi.toFixed(6)} MXN`;
        document.getElementById("metaTopeUdis").textContent = `25,000 UDIS (${fmt.formatearMoneda(meta.tope_cobertura_mxn)})`;

        const banner = document.getElementById("bannerAlertas");
        const badgeCaja = document.getElementById("badgeCajaSeleccionada");
        const etiquetaFiltro = document.getElementById("etiquetaFiltroActivo");
        banner.innerHTML = "";

        if (state.cajaSeleccionada === "TODAS") {
            badgeCaja.className = "caja-badge-status badge-neutral";
            badgeCaja.textContent = "5 Cajas Monitoreadas (2 en liquidación)";
            etiquetaFiltro.textContent = "Consolidado de 5 Cajas";

            banner.innerHTML = `
                <div class="alert-card danger">
                    <div class="alert-content">
                        <span class="alert-icon">🚨</span>
                        <div>
                            <strong>Cooperativa Costa Chica (CJ005):</strong> Sin autorización CNBV vigente · En proceso de liquidación e intervención judicial (Intervención: 10-abr-2026).
                        </div>
                    </div>
                    <span class="badge badge-danger">Riesgo Alto</span>
                </div>
                <div class="alert-card warn">
                    <div class="alert-content">
                        <span class="alert-icon">⚠️</span>
                        <div>
                            <strong>Caja de Ahorro del Istmo (CJ004):</strong> Autorizada CNBV (Nivel I) · En proceso de liquidación formal (Intervención: 20-jul-2026). Trámites activos en Fondo de Protección.
                        </div>
                    </div>
                    <span class="badge badge-warn">En Liquidación</span>
                </div>
                <div class="alert-card info">
                    <div class="alert-content">
                        <span class="alert-icon">ℹ️</span>
                        <div>
                            <strong>Caja Comunitaria Valles Centrales (CJ003):</strong> Operación Básica autorizada CNBV · No obligada ni inscrita en el Fondo de Protección.
                        </div>
                    </div>
                    <span class="badge badge-info">Nivel Básica</span>
                </div>
            `;
        } else {
            const caja = state.data.cajas.find(c => c.id_caja === state.cajaSeleccionada);
            if (caja) {
                etiquetaFiltro.textContent = `Filtrado por: ${caja.nombre_comercial} (${caja.id_caja})`;
                if (caja.en_liquidacion) {
                    badgeCaja.className = "caja-badge-status badge-danger";
                    badgeCaja.textContent = `En Liquidación (Desde ${caja.fecha_intervencion})`;
                } else {
                    badgeCaja.className = "caja-badge-status badge-ok";
                    badgeCaja.textContent = `Operación Normal (Nivel ${caja.nivel_operacion})`;
                }

                if (caja.alertas && caja.alertas.length > 0) {
                    caja.alertas.forEach(al => {
                        const esGrave = al.includes("Sin autorización") || al.includes("liquidación");
                        banner.innerHTML += `
                            <div class="alert-card ${esGrave ? 'danger' : 'warn'}">
                                <div class="alert-content">
                                    <span class="alert-icon">${esGrave ? '🚨' : '⚠️'}</span>
                                    <div><strong>${caja.nombre_comercial}:</strong> ${al} (Nivel CNBV: ${caja.nivel_operacion}).</div>
                                </div>
                                <span class="badge ${esGrave ? 'badge-danger' : 'badge-warn'}">Alerta Regulatoria</span>
                            </div>
                        `;
                    });
                } else {
                    banner.innerHTML = `
                        <div class="alert-card ok">
                            <div class="alert-content">
                                <span class="alert-icon">✅</span>
                                <div><strong>${caja.nombre_comercial}:</strong> Institución autorizada por CNBV (Nivel ${caja.nivel_operacion}), inscrita al Fondo de Protección y operando en cumplimiento prudencial.</div>
                            </div>
                            <span class="badge badge-ok">Cumplimiento Óptimo</span>
                        </div>
                    `;
                }
            }
        }
    },

    renderizarKPIsMacro: function (state) {
        const res = state.data.resumen;
        const grid = document.getElementById("gridKPIsMacro");
        const fmt = window.DashboardUtils;
        const esTodas = state.cajaSeleccionada === "TODAS";

        let sociosActivos = res.socios_activos;
        let sociosTotal = res.socios_total;
        let saldoCaptado = res.saldo_total_captado_mxn;
        let cuentasAhorro = res.cuentas_ahorro;
        let liquidezPct = 41.46;
        let carteraVigente = res.cartera_credito_vigente_mxn;
        let creditosVigentes = res.creditos_vigentes;
        let ahorradoresSobreTope = res.ahorradores_sobre_tope_25000_udis;
        let saldoExpuesto = 6527581.44;
        let tramitesCount = res.reclamaciones_en_tramite;
        let tramitesMonto = res.reclamaciones_en_tramite_mxn;

        if (!esTodas) {
            const cajaProtec = state.data.esquema_proteccion_pago.filter(t => t.id_caja === state.cajaSeleccionada);
            const kpi06Caja = (state.data.kpis[5].detalle.por_caja || []).find(c => c.id_caja === state.cajaSeleccionada);
            if (kpi06Caja) {
                saldoCaptado = kpi06Caja.saldo_mxn;
                ahorradoresSobreTope = kpi06Caja.ahorradores_sobre_tope;
                saldoExpuesto = kpi06Caja.expuesto_mxn;
            }
            const abiertos = cajaProtec.filter(t => t.estatus_tramite !== "Liquidacion Total Finiquitada");
            tramitesCount = abiertos.length;
            tramitesMonto = abiertos.reduce((acc, cur) => acc + cur.monto_reclamado_pesos, 0);
        }

        grid.innerHTML = `
            <article class="kpi-card border-ok">
                <div class="kpi-header">Socios Activos (Certificado Vigente)</div>
                <div class="kpi-value">${fmt.formatearNumero(sociosActivos)} <span class="kpi-unit">socios</span></div>
                <div class="kpi-footer">
                    <span>${fmt.formatearPorcentaje((sociosActivos / sociosTotal) * 100)} del padrón total</span>
                    <span>Inactivos/Baja: ${fmt.formatearNumero(res.socios_por_estatus.Inactivo + res.socios_por_estatus.Suspendido + res.socios_por_estatus.Baja)}</span>
                </div>
            </article>

            <article class="kpi-card">
                <div class="kpi-header">Saldo Total Captado (Ahorro)</div>
                <div class="kpi-value">${fmt.formatearMonedaMillones(saldoCaptado)} <span class="kpi-unit">MXN</span></div>
                <div class="kpi-footer">
                    <span>${esTodas ? fmt.formatearNumero(cuentasAhorro) + ' cuentas' : 'Ahorro institucional'}</span>
                    <span>Devengados: ${fmt.formatearMonedaMillones(res.intereses_devengados_mxn)}</span>
                </div>
            </article>

            <article class="kpi-card border-warn">
                <div class="kpi-header">Liquidez Inmediata (Vista / KPI-02)</div>
                <div class="kpi-value">${liquidezPct.toFixed(1)}% <span class="kpi-unit">del pasivo</span></div>
                <div class="kpi-footer">
                    <span>$38.21M MXN disponibles</span>
                    <span>Plazo fijo: 58.5%</span>
                </div>
            </article>

            <article class="kpi-card ${ahorradoresSobreTope > 0 ? 'border-warn' : ''}">
                <div class="kpi-header">Ahorradores &gt; Tope 25,000 UDIS</div>
                <div class="kpi-value">${fmt.formatearNumero(ahorradoresSobreTope)} <span class="kpi-unit">socios</span></div>
                <div class="kpi-footer">
                    <span>${fmt.formatearMonedaMillones(saldoExpuesto)} expuestos</span>
                    <span style="color:var(--alert-warn-text); font-weight:700;">Sin seguro</span>
                </div>
            </article>

            <article class="kpi-card">
                <div class="kpi-header">Cartera Crédito Vigente</div>
                <div class="kpi-value">${fmt.formatearMonedaMillones(carteraVigente)} <span class="kpi-unit">MXN</span></div>
                <div class="kpi-footer">
                    <span>${fmt.formatearNumero(creditosVigentes)} créditos activos</span>
                    <span>Tasa prom: 18.2%</span>
                </div>
            </article>

            <article class="kpi-card border-danger">
                <div class="kpi-header">Riesgo en Suspendidos / Inactivos</div>
                <div class="kpi-value">34.7% <span class="kpi-unit">de cartera</span></div>
                <div class="kpi-footer">
                    <span>$33.25M MXN en riesgo</span>
                    <span style="color:var(--alert-danger-text); font-weight:700;">Cobranza urgente</span>
                </div>
            </article>

            <article class="kpi-card ${tramitesCount > 0 ? 'border-danger' : 'border-ok'}">
                <div class="kpi-header">Reclamaciones en Trámite (Fondo)</div>
                <div class="kpi-value">${fmt.formatearMonedaMillones(tramitesMonto)} <span class="kpi-unit">MXN</span></div>
                <div class="kpi-footer">
                    <span>${fmt.formatearNumero(tramitesCount)} trámites activos</span>
                    <span>Pago 50%: ${fmt.formatearMonedaMillones(tramitesMonto * 0.5)}</span>
                </div>
            </article>
        `;
    },

    renderizarCatalogoKPIs: function (state) {
        const grid = document.getElementById("gridCatalogoKPIs");
        const fmt = window.DashboardUtils;
        grid.innerHTML = "";
        const esTodas = state.cajaSeleccionada === "TODAS";

        state.data.kpis.forEach(k => {
            let valorMostrar = `${k.valor} ${k.unidad}`;
            let semaforoMostrar = k.semaforo;
            let notaCaja = "";

            if (!esTodas) {
                if (k.id === "KPI-06") {
                    const caja06 = (k.detalle.por_caja || []).find(c => c.id_caja === state.cajaSeleccionada);
                    if (caja06) {
                        valorMostrar = `${caja06.expuesto_pct}% (${fmt.formatearMonedaMillones(caja06.expuesto_mxn)})`;
                        semaforoMostrar = caja06.expuesto_pct <= 5.0 ? "verde" : caja06.expuesto_pct <= 10.0 ? "amarillo" : "rojo";
                        notaCaja = `<div style="font-size:0.7rem; color:var(--accent-blue); margin-top:2px;">📍 Datos específicos para ${caja06.nombre_comercial}</div>`;
                    }
                } else if (k.id === "KPI-08") {
                    const caja08 = (k.detalle.por_caja || []).find(c => c.id_caja === state.cajaSeleccionada);
                    if (caja08) {
                        valorMostrar = `${caja08.cumplimiento_pct}% (${caja08.liquidados_en_plazo}/${caja08.tramites} en plazo)`;
                        semaforoMostrar = caja08.cumplimiento_pct >= 95.0 ? "verde" : caja08.cumplimiento_pct >= 80.0 ? "amarillo" : "rojo";
                        notaCaja = `<div style="font-size:0.7rem; color:var(--accent-blue); margin-top:2px;">📍 Datos específicos para ${caja08.nombre_comercial}</div>`;
                    } else {
                        valorMostrar = "N/A (Sin liquidación)";
                        semaforoMostrar = "verde";
                        notaCaja = `<div style="font-size:0.7rem; color:var(--alert-ok-text); margin-top:2px;">✅ Caja en operación normal</div>`;
                    }
                }
            }

            const badgeClass = semaforoMostrar === "verde" ? "badge-ok" : semaforoMostrar === "amarillo" ? "badge-warn" : "badge-danger";
            const card = document.createElement("div");
            card.className = "catalog-card";
            card.innerHTML = `
                <div class="catalog-card-header">
                    <span class="catalog-id">${k.id}</span>
                    <span class="catalog-name">${k.nombre}</span>
                    <span class="badge ${badgeClass}">${semaforoMostrar.toUpperCase()}</span>
                </div>
                <div class="catalog-val-row">
                    <span class="catalog-val">${valorMostrar}</span>
                    <span style="font-size:0.75rem; color:var(--text-muted);">Meta: ${k.umbral.sentido === 'mayor' ? '≥' : '≤'} ${k.umbral.verde} ${k.unidad}</span>
                </div>
                ${notaCaja}
                <div class="catalog-formula"><code>${k.formula}</code></div>
                <div class="catalog-meta-info">
                    <span><strong>Actor Clave:</strong> ${k.actor}</span>
                    <span><strong>Fase Narrativa:</strong> ${k.fase_storytelling}</span>
                </div>
            `;
            grid.appendChild(card);
        });
    },

    renderizarNivel3: function (state) {
        const cont = document.getElementById("contenedorNivel3");
        const fmt = window.DashboardUtils;
        cont.innerHTML = "";

        if (state.pestanaNivel3 === "destino") {
            const desglose = state.data.desglose_destino_credito;
            desglose.forEach(d => {
                const esRiesgoAlto = d.riesgo_estatus_pct > 40;
                const item = document.createElement("div");
                item.className = "destino-item";
                item.innerHTML = `
                    <div class="destino-top">
                        <span class="destino-name">${d.destino_credito}</span>
                        <span class="destino-stats">${fmt.formatearMonedaMillones(d.saldo_insoluto_mxn)} (${d.participacion_pct.toFixed(1)}%)</span>
                    </div>
                    <div class="bar-track">
                        <div class="bar-fill ${esRiesgoAlto ? 'highlight-warn' : ''}" style="width: ${d.participacion_pct}%"></div>
                    </div>
                    <div class="destino-sub">
                        <span>${fmt.formatearNumero(d.creditos_vigentes)} créditos activos · Plazo prom: ${d.plazo_promedio_meses}m · Tasa: ${d.tasa_promedio_ponderada}%</span>
                        <span style="color:${esRiesgoAlto ? 'var(--alert-danger-text)' : 'var(--text-secondary)'}; font-weight:600;">
                            Mora/Suspendidos: ${d.riesgo_estatus_pct.toFixed(1)}% (${fmt.formatearMonedaMillones(d.saldo_socios_suspendidos_inactivos_mxn)})
                        </span>
                    </div>
                `;
                cont.appendChild(item);
            });
        } else if (state.pestanaNivel3 === "estatus") {
            const riesgoEstatus = state.data.riesgo_por_estatus_socio;
            riesgoEstatus.forEach(r => {
                const esPeligro = r.en_riesgo && r.estatus_socio === "Suspendido";
                const item = document.createElement("div");
                item.className = "destino-item";
                item.innerHTML = `
                    <div class="destino-top">
                        <span class="destino-name">Socio: ${r.estatus_socio}</span>
                        <span class="destino-stats">${fmt.formatearMonedaMillones(r.saldo_insoluto_mxn)} (${r.participacion_cartera_pct.toFixed(1)}% de cartera)</span>
                    </div>
                    <div class="bar-track">
                        <div class="bar-fill ${esPeligro ? 'highlight-risk' : r.en_riesgo ? 'highlight-warn' : 'highlight-ok'}" style="width: ${r.participacion_cartera_pct}%"></div>
                    </div>
                    <div class="destino-sub">
                        <span>${fmt.formatearNumero(r.creditos_vigentes)} créditos vigentes · Préstamos originales: ${fmt.formatearMonedaMillones(r.monto_prestamo_mxn)}</span>
                        <span style="font-weight:700; color:${esPeligro ? 'var(--alert-danger-text)' : 'var(--text-secondary)'};">
                            Índice de Saldo Insoluto: ${r.indice_saldo_insoluto_pct.toFixed(1)}%
                        </span>
                    </div>
                `;
                cont.appendChild(item);
            });
        } else if (state.pestanaNivel3 === "geografia") {
            const porEstado = state.data.kpis[3].detalle.por_estado || [];
            porEstado.forEach(e => {
                const item = document.createElement("div");
                item.className = "destino-item";
                item.innerHTML = `
                    <div class="destino-top">
                        <span class="destino-name">📍 ${e.estado}</span>
                        <span class="destino-stats">${fmt.formatearMonedaMillones(e.saldo_insoluto_mxn)} (${e.participacion_pct.toFixed(1)}%)</span>
                    </div>
                    <div class="bar-track">
                        <div class="bar-fill ${e.participacion_pct > 50 ? 'highlight-warn' : ''}" style="width: ${e.participacion_pct}%"></div>
                    </div>
                    <div class="destino-sub">
                        <span>${fmt.formatearNumero(e.num_creditos)} créditos otorgados</span>
                        <span style="font-weight:600; color:${e.participacion_pct > 50 ? 'var(--alert-warn-text)' : 'var(--text-secondary)'};">
                            ${e.participacion_pct > 50 ? '⚠️ Alta concentración territorial' : 'Diversificación regional'}
                        </span>
                    </div>
                `;
                cont.appendChild(item);
            });
        } else if (state.pestanaNivel3 === "caja") {
            const kpi06PorCaja = state.data.kpis[5].detalle.por_caja || [];
            kpi06PorCaja.forEach(c => {
                const item = document.createElement("div");
                item.className = "destino-item";
                item.innerHTML = `
                    <div class="destino-top">
                        <span class="destino-name">${c.nombre_comercial} (${c.id_caja})</span>
                        <span class="destino-stats">${fmt.formatearMonedaMillones(c.expuesto_mxn)} expuesto (${c.expuesto_pct.toFixed(2)}%)</span>
                    </div>
                    <div class="bar-track">
                        <div class="bar-fill ${c.expuesto_pct > 8 ? 'highlight-warn' : ''}" style="width: ${Math.min(c.expuesto_pct * 10, 100)}%"></div>
                    </div>
                    <div class="destino-sub">
                        <span>${fmt.formatearNumero(c.ahorradores)} socios ahorradores · Saldo captado: ${fmt.formatearMonedaMillones(c.saldo_mxn)}</span>
                        <span style="font-weight:600; color:var(--alert-warn-text);">
                            ${c.ahorradores_sobre_tope} socios sobre 25,000 UDIS
                        </span>
                    </div>
                `;
                cont.appendChild(item);
            });
        }
    },

    renderizarCalidadDatos: function (state) {
        const grid = document.getElementById("gridCalidadDatos");
        grid.innerHTML = "";
        const entidades = {};
        state.data.calidad_datos.forEach(c => {
            if (!entidades[c.entidad]) entidades[c.entidad] = { corregidos: 0, rechazados: 0, advertencias: 0 };
            if (c.accion === "CORREGIDO") entidades[c.entidad].corregidos += c.n;
            if (c.accion === "RECHAZADO") entidades[c.entidad].rechazados += c.n;
            if (c.accion === "ADVERTENCIA") entidades[c.entidad].advertencias += c.n;
        });

        Object.keys(entidades).forEach(ent => {
            const info = entidades[ent];
            const div = document.createElement("div");
            div.className = "calidad-card";
            div.innerHTML = `
                <span class="calidad-title">Entidad: ${ent}</span>
                <div style="display:flex; justify-content:space-between; font-size:0.8rem; margin-top:4px;">
                    <span style="color:var(--alert-ok-text);">Corregidos: <strong>${info.corregidos}</strong></span>
                    <span style="color:var(--alert-danger-text);">Rechazados: <strong>${info.rechazados}</strong></span>
                </div>
                ${info.advertencias > 0 ? `<span style="font-size:0.75rem; color:var(--alert-warn-text);">⚠️ Advertencias: ${info.advertencias}</span>` : ''}
            `;
            grid.appendChild(div);
        });
    }
};
