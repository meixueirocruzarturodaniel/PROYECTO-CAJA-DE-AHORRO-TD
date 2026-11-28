/**
 * table.js — Tabla interactiva de Esquema_Proteccion_Pago (Nivel 4)
 * Incluye filtrado multifactorial, ordenamiento por columnas y paginación.
 */
window.DashboardTable = {
    renderizarTablaProteccion: function (state) {
        const cuerpo = document.getElementById("cuerpoTablaProteccion");
        const infoPaginacion = document.getElementById("infoPaginacion");
        const botonesPag = document.getElementById("botonesPaginacion");
        const fmt = window.DashboardUtils;
        cuerpo.innerHTML = "";

        let tramites = state.data.esquema_proteccion_pago;

        // Filtro 1: Caja seleccionada
        if (state.cajaSeleccionada !== "TODAS") {
            tramites = tramites.filter(t => t.id_caja === state.cajaSeleccionada);
        }

        // Filtro 2: Estatus del trámite
        if (state.filtroEstatus !== "TODOS") {
            tramites = tramites.filter(t => t.estatus_tramite === state.filtroEstatus);
        }

        // Filtro 3: Semáforo de SLA / Plazo
        if (state.filtroSLA !== "TODOS") {
            tramites = tramites.filter(t => t.semaforo_plazo === state.filtroSLA);
        }

        // Filtro 4: Búsqueda por texto (Folio, Socio o Caja)
        if (state.busquedaTexto) {
            tramites = tramites.filter(t =>
                t.id_tramite_pago.toLowerCase().includes(state.busquedaTexto) ||
                t.socio.toLowerCase().includes(state.busquedaTexto) ||
                t.caja.toLowerCase().includes(state.busquedaTexto)
            );
        }

        // Si no hay resultados (Empty State)
        if (tramites.length === 0) {
            cuerpo.innerHTML = `
                <tr>
                    <td colspan="7" class="empty-state">
                        <span class="empty-icon">📁</span>
                        No se encontraron expedientes con los filtros aplicados.<br/>
                        <small>La caja seleccionada podría no presentar trámites de liquidación en el Fondo de Protección.</small>
                    </td>
                </tr>
            `;
            infoPaginacion.textContent = "Mostrando 0 de 0 trámites";
            botonesPag.innerHTML = "";
            return;
        }

        // ORDENAMIENTO
        tramites.sort((a, b) => {
            let va = a[state.columnaOrden];
            let vb = b[state.columnaOrden];
            if (typeof va === "string") va = va.toLowerCase();
            if (typeof vb === "string") vb = vb.toLowerCase();

            if (va < vb) return state.ordenAscendente ? -1 : 1;
            if (va > vb) return state.ordenAscendente ? 1 : -1;
            return 0;
        });

        // PAGINACIÓN
        const totalRegistros = tramites.length;
        const totalPaginas = Math.ceil(totalRegistros / state.filasPorPagina);
        if (state.paginaActual > totalPaginas) state.paginaActual = 1;

        const inicio = (state.paginaActual - 1) * state.filasPorPagina;
        const fin = Math.min(inicio + state.filasPorPagina, totalRegistros);
        const paginaFilas = tramites.slice(inicio, fin);

        paginaFilas.forEach(r => {
            // Badge de estatus
            let badgeEstatusClass = "badge-neutral";
            if (r.estatus_tramite === "Liquidacion Total Finiquitada") badgeEstatusClass = "badge-ok";
            else if (r.estatus_tramite === "Pago Preventivo Efectuado") badgeEstatusClass = "badge-info";
            else if (r.estatus_tramite === "En Evaluacion de Comite") badgeEstatusClass = "badge-warn";

            // Badge de SLA / Plazo
            let badgeSLAClass = "badge-neutral";
            if (r.semaforo_plazo === "Cerrado en plazo") badgeSLAClass = "badge-ok";
            else if (r.semaforo_plazo === "Vencido") badgeSLAClass = "badge-danger";
            else if (r.semaforo_plazo === "Por vencer") badgeSLAClass = "badge-warn";

            const tr = document.createElement("tr");
            tr.innerHTML = `
                <td><strong>${r.id_tramite_pago}</strong> · ${r.socio}</td>
                <td>${r.caja}</td>
                <td class="text-right"><strong>${fmt.formatearMoneda(r.monto_reclamado_pesos)}</strong></td>
                <td class="text-right">
                    ${fmt.formatearNumero(r.monto_cubierto_udis)} UDIS
                    ${r.supera_tope ? '<br/><small style="color:var(--alert-warn-text); font-weight:700;">(Tope 25k)</small>' : ''}
                </td>
                <td class="text-right">${fmt.formatearMoneda(r.pago_preventivo_mxn)}</td>
                <td>
                    <span class="badge ${badgeSLAClass}">
                        ${r.dias_transcurridos} / 180d
                        ${r.dias_restantes_plazo < 0 ? `(${Math.abs(r.dias_restantes_plazo)}d mora)` : ''}
                    </span>
                </td>
                <td><span class="badge ${badgeEstatusClass}">${r.estatus_tramite}</span></td>
            `;
            cuerpo.appendChild(tr);
        });

        // CONTROLES DE PAGINACIÓN
        infoPaginacion.textContent = `Mostrando ${inicio + 1} a ${fin} de ${totalRegistros} trámites`;
        botonesPag.innerHTML = `
            <button class="page-btn" id="btnPagPrev" ${state.paginaActual === 1 ? 'disabled' : ''}>« Anterior</button>
            <span style="font-weight:700; margin:0 6px;">Pág. ${state.paginaActual} de ${totalPaginas}</span>
            <button class="page-btn" id="btnPagNext" ${state.paginaActual >= totalPaginas ? 'disabled' : ''}>Siguiente »</button>
        `;

        document.getElementById("btnPagPrev").addEventListener("click", () => {
            if (state.paginaActual > 1) {
                state.paginaActual--;
                window.DashboardTable.renderizarTablaProteccion(state);
            }
        });

        document.getElementById("btnPagNext").addEventListener("click", () => {
            if (state.paginaActual < totalPaginas) {
                state.paginaActual++;
                window.DashboardTable.renderizarTablaProteccion(state);
            }
        });
    },

    actualizarIconosOrden: function (state) {
        document.querySelectorAll("#tablaProteccion th[data-sort]").forEach(th => {
            const col = th.getAttribute("data-sort");
            const icon = th.querySelector(".sort-icon");
            if (state.columnaOrden === col) {
                icon.textContent = state.ordenAscendente ? "▲" : "▼";
                icon.style.color = "var(--text-primary)";
            } else {
                icon.textContent = "↕";
                icon.style.color = "var(--text-muted)";
            }
        });
    }
};
