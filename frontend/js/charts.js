/**
 * charts.js — Renderizado dinámico de gráficas SVG y tooltips para el Nivel 2
 */
window.DashboardCharts = {
    renderizarGraficoNivel2: function (state) {
        const svg = document.getElementById("svgTendencias");
        const leyenda = document.getElementById("leyendaGrafico");
        const subtitulo = document.getElementById("subtituloNivel2");
        const tooltip = document.getElementById("chartTooltip");
        const fmt = window.DashboardUtils;

        const w = 980;
        const h = 240;
        const padL = 70;
        const padR = 40;
        const padT = 30;
        const padB = 45;
        const chartW = w - padL - padR;
        const chartH = h - padT - padB;

        svg.innerHTML = "";

        function posicionarTooltip(e) {
            const cont = document.getElementById("contenedorGrafico").getBoundingClientRect();
            const x = e.clientX - cont.left + 12;
            const y = e.clientY - cont.top + 12;
            tooltip.style.left = `${x}px`;
            tooltip.style.top = `${y}px`;
        }

        if (state.pestanaNivel2 === "captacion_vencimientos") {
            subtitulo.textContent = "Evolución mensual: Saldo captado acumulado (Línea) vs Vencimientos a Plazo Fijo / Escolar (Barras) con Alerta de Pico de Liquidez.";
            leyenda.innerHTML = `
                <span><i class="legend-dot" style="background:#334155;"></i>Saldo Acumulado ($M MXN)</span>
                <span><i class="legend-dot" style="background:#94a3b8;"></i>Vencimientos Normales ($M MXN)</span>
                <span><i class="legend-dot" style="background:#b45309;"></i>Pico de Liquidez Requerida</span>
            `;

            const capt = state.data.series_mensuales.captacion;
            const venc = state.data.series_mensuales.vencimientos;
            const n = capt.length;

            // Escala Y
            const maxSaldo = Math.max(...capt.map(c => c.saldo_captado_acumulado_mxn)) * 1.1; // ~100M
            const escalaY = (v) => padT + chartH - (v / maxSaldo) * chartH;
            const escalaX = (i) => padL + (i / (n - 1)) * chartW;

            // Líneas horizontales de referencia
            [0, 25000000, 50000000, 75000000, 100000000].forEach(val => {
                const y = escalaY(val);
                svg.innerHTML += `
                    <line x1="${padL}" y1="${y}" x2="${w - padR}" y2="${y}" stroke="${val === 0 ? '#cbd5e1' : '#f1f5f9'}" stroke-width="1" />
                    <text x="${padL - 10}" y="${y + 4}" font-size="10" fill="#64748b" text-anchor="end">${fmt.formatearMonedaMillones(val)}</text>
                `;
            });

            // Barras de vencimientos
            const barWidth = 26;
            venc.forEach((v, i) => {
                const x = escalaX(i) - barWidth / 2;
                const barH = (v.monto_por_vencer_mxn / maxSaldo) * chartH;
                const y = padT + chartH - barH;
                const color = v.es_pico_liquidez ? "#b45309" : "#94a3b8";

                const rect = document.createElementNS("http://www.w3.org/2000/svg", "rect");
                rect.setAttribute("x", x);
                rect.setAttribute("y", y);
                rect.setAttribute("width", barWidth);
                rect.setAttribute("height", Math.max(barH, 3));
                rect.setAttribute("fill", color);
                rect.setAttribute("rx", "3");
                rect.style.cursor = "pointer";

                // Tooltip en barra
                rect.addEventListener("mouseenter", (e) => {
                    tooltip.style.display = "block";
                    tooltip.innerHTML = `
                        <strong>Vencimientos ${v.etiqueta}</strong><br/>
                        Total a Vencer: <strong>${fmt.formatearMoneda(v.monto_por_vencer_mxn)}</strong><br/>
                        Cuentas por Vencer: ${v.cuentas_por_vencer}<br/>
                        Plazo Fijo: ${fmt.formatearMoneda(v.plazo_fijo_mxn)}<br/>
                        Navideño/Escolar: ${fmt.formatearMoneda(v.navideno_escolar_mxn)}
                        ${v.es_pico_liquidez ? '<br/><span style="color:#fde68a;">⚠️ PICO MÁXIMO DE LIQUIDEZ</span>' : ''}
                    `;
                    posicionarTooltip(e);
                });
                rect.addEventListener("mousemove", posicionarTooltip);
                rect.addEventListener("mouseleave", () => tooltip.style.display = "none");
                svg.appendChild(rect);

                // Si es pico de liquidez, poner etiqueta destacada
                if (v.es_pico_liquidez) {
                    svg.innerHTML += `
                        <text x="${x + barWidth / 2}" y="${y - 8}" font-size="10" font-weight="700" fill="#b45309" text-anchor="middle">
                            Pico: ${fmt.formatearMonedaMillones(v.monto_por_vencer_mxn)}
                        </text>
                    `;
                }
            });

            // Polilínea de Saldo Captado Acumulado
            const puntos = capt.map((c, i) => `${escalaX(i)},${escalaY(c.saldo_captado_acumulado_mxn)}`).join(" ");
            svg.innerHTML += `<polyline fill="none" stroke="#334155" stroke-width="2.5" points="${puntos}" />`;

            // Puntos interactivos sobre la línea
            capt.forEach((c, i) => {
                const cx = escalaX(i);
                const cy = escalaY(c.saldo_captado_acumulado_mxn);

                const circ = document.createElementNS("http://www.w3.org/2000/svg", "circle");
                circ.setAttribute("cx", cx);
                circ.setAttribute("cy", cy);
                circ.setAttribute("r", "4.5");
                circ.setAttribute("fill", "#334155");
                circ.setAttribute("stroke", "#ffffff");
                circ.setAttribute("stroke-width", "1.5");
                circ.style.cursor = "pointer";

                circ.addEventListener("mouseenter", (e) => {
                    tooltip.style.display = "block";
                    tooltip.innerHTML = `
                        <strong>Captación ${c.etiqueta}</strong><br/>
                        Saldo Acumulado: <strong>${fmt.formatearMoneda(c.saldo_captado_acumulado_mxn)}</strong><br/>
                        Cuentas Nuevas: ${c.cuentas_abiertas}<br/>
                        Depósitos Nuevos: ${fmt.formatearMoneda(c.saldo_cuentas_nuevas_mxn)}
                    `;
                    posicionarTooltip(e);
                });
                circ.addEventListener("mousemove", posicionarTooltip);
                circ.addEventListener("mouseleave", () => tooltip.style.display = "none");
                svg.appendChild(circ);

                // Etiquetas eje X
                svg.innerHTML += `
                    <text x="${cx}" y="${padT + chartH + 18}" font-size="9.5" fill="#475569" text-anchor="middle">
                        ${c.etiqueta}
                    </text>
                    <text x="${cx}" y="${padT + chartH + 30}" font-size="8.5" fill="#94a3b8" text-anchor="middle">
                        +${c.cuentas_abiertas} ctas
                    </text>
                `;
            });

        } else {
            // Colocación por destino
            subtitulo.textContent = "Colocación mensual de financiamientos ($ MXN) por destino: Personal, Vivienda, Producción y Comercialización.";
            leyenda.innerHTML = `
                <span><i class="legend-dot" style="background:#0284c7;"></i>Vivienda</span>
                <span><i class="legend-dot" style="background:#10b981;"></i>Producción</span>
                <span><i class="legend-dot" style="background:#f59e0b;"></i>Comercialización</span>
                <span><i class="legend-dot" style="background:#ef4444;"></i>Personal / Consumo</span>
            `;

            const col = state.data.series_mensuales.colocacion_por_destino;
            const n = col.length;
            const maxCol = Math.max(...col.map(c => c.total_mxn)) * 1.15; // ~25M
            const escalaY = (v) => padT + chartH - (v / maxCol) * chartH;
            const escalaX = (i) => padL + (i / (n - 1)) * chartW;

            [0, 5000000, 10000000, 15000000, 20000000, 25000000].forEach(val => {
                const y = escalaY(val);
                svg.innerHTML += `
                    <line x1="${padL}" y1="${y}" x2="${w - padR}" y2="${y}" stroke="${val === 0 ? '#cbd5e1' : '#f1f5f9'}" stroke-width="1" />
                    <text x="${padL - 10}" y="${y + 4}" font-size="10" fill="#64748b" text-anchor="end">${fmt.formatearMonedaMillones(val)}</text>
                `;
            });

            const destinos = [
                { key: "Vivienda", color: "#0284c7" },
                { key: "Produccion", color: "#10b981" },
                { key: "Comercializacion", color: "#f59e0b" },
                { key: "Personal / Consumo", color: "#ef4444" }
            ];

            destinos.forEach(d => {
                const pts = col.map((c, i) => `${escalaX(i)},${escalaY(c[d.key] || 0)}`).join(" ");
                svg.innerHTML += `<polyline fill="none" stroke="${d.color}" stroke-width="2" points="${pts}" />`;

                col.forEach((c, i) => {
                    const cx = escalaX(i);
                    const cy = escalaY(c[d.key] || 0);
                    const dot = document.createElementNS("http://www.w3.org/2000/svg", "circle");
                    dot.setAttribute("cx", cx);
                    dot.setAttribute("cy", cy);
                    dot.setAttribute("r", "3.5");
                    dot.setAttribute("fill", d.color);
                    dot.style.cursor = "pointer";

                    dot.addEventListener("mouseenter", (e) => {
                        tooltip.style.display = "block";
                        tooltip.innerHTML = `
                            <strong>${d.key} (${c.etiqueta})</strong><br/>
                            Monto Otorgado: <strong>${fmt.formatearMoneda(c[d.key] || 0)}</strong><br/>
                            Total del Mes: ${fmt.formatearMoneda(c.total_mxn)}
                        `;
                        posicionarTooltip(e);
                    });
                    dot.addEventListener("mousemove", posicionarTooltip);
                    dot.addEventListener("mouseleave", () => tooltip.style.display = "none");
                    svg.appendChild(dot);
                });
            });

            // Eje X
            col.forEach((c, i) => {
                const cx = escalaX(i);
                svg.innerHTML += `
                    <text x="${cx}" y="${padT + chartH + 18}" font-size="9.5" fill="#475569" text-anchor="middle">
                        ${c.etiqueta}
                    </text>
                `;
            });
        }
    }
};
