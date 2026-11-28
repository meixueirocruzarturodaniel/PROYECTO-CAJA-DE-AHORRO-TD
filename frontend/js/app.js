/**
 * app.js — Orquestador principal del Dashboard SOCAP
 * Coordina el estado de la aplicación, enlaza los eventos de usuario
 * y delega el renderizado a los módulos correspondientes.
 */
(function () {
    const state = {
        data: null,
        cajaSeleccionada: "TODAS",
        filtroEstatus: "TODOS",
        filtroSLA: "TODOS",
        busquedaTexto: "",
        paginaActual: 1,
        filasPorPagina: 25,
        columnaOrden: "dias_transcurridos",
        ordenAscendente: false,
        pestanaNivel2: "captacion_vencimientos",
        pestanaNivel3: "destino"
    };

    function actualizarTodo() {
        window.DashboardComponents.renderizarEncabezadoYAlertas(state);
        window.DashboardComponents.renderizarKPIsMacro(state);
        window.DashboardComponents.renderizarCatalogoKPIs(state);
        window.DashboardComponents.renderizarCalidadDatos(state);
        window.DashboardCharts.renderizarGraficoNivel2(state);
        window.DashboardComponents.renderizarNivel3(state);
        window.DashboardTable.renderizarTablaProteccion(state);
    }

    function inicializarControles() {
        const selCaja = document.getElementById("selectorCajaGlobal");
        selCaja.innerHTML = '<option value="TODAS">Todas las Cajas (Consolidado Institucional)</option>';
        state.data.cajas.forEach(c => {
            const opt = document.createElement("option");
            opt.value = c.id_caja;
            const liqTag = c.en_liquidacion ? " [En Liquidación]" : "";
            const cnbvTag = !c.autorizada_cnbv ? " [Sin Aut. CNBV]" : "";
            opt.textContent = `${c.id_caja} — ${c.nombre_comercial}${liqTag}${cnbvTag}`;
            selCaja.appendChild(opt);
        });

        selCaja.addEventListener("change", (e) => {
            state.cajaSeleccionada = e.target.value;
            state.paginaActual = 1;
            actualizarTodo();
        });

        // Botones colapsables
        document.getElementById("btnToggleCatalogo").addEventListener("click", () => {
            const p = document.getElementById("panelCatalogoKPIs");
            const abierto = p.style.display !== "none";
            p.style.display = abierto ? "none" : "block";
            document.getElementById("btnToggleCatalogo").textContent = abierto ? "📊 Catálogo Completo 8 KPIs (Ver)" : "📊 Ocultar Catálogo 8 KPIs";
        });

        document.getElementById("btnToggleCalidad").addEventListener("click", () => {
            const p = document.getElementById("panelCalidadDatos");
            const abierto = p.style.display !== "none";
            p.style.display = abierto ? "none" : "block";
            document.getElementById("btnToggleCalidad").textContent = abierto ? "🛡️ Auditoría ETL" : "🛡️ Ocultar Auditoría";
        });

        // Pestañas Nivel 2
        document.getElementById("tabCaptacionVenc").addEventListener("click", () => {
            state.pestanaNivel2 = "captacion_vencimientos";
            document.getElementById("tabCaptacionVenc").classList.add("active");
            document.getElementById("tabColocacion").classList.remove("active");
            window.DashboardCharts.renderizarGraficoNivel2(state);
        });
        document.getElementById("tabColocacion").addEventListener("click", () => {
            state.pestanaNivel2 = "colocacion";
            document.getElementById("tabColocacion").classList.add("active");
            document.getElementById("tabCaptacionVenc").classList.remove("active");
            window.DashboardCharts.renderizarGraficoNivel2(state);
        });

        // Pestañas Nivel 3
        function activarTabNivel3(tabId) {
            ["tabNivel3Destino", "tabNivel3Estatus", "tabNivel3Geografia", "tabNivel3Caja"].forEach(id => {
                const el = document.getElementById(id);
                if (el) el.classList.toggle("active", id === tabId);
            });
        }

        document.getElementById("tabNivel3Destino").addEventListener("click", () => {
            state.pestanaNivel3 = "destino";
            activarTabNivel3("tabNivel3Destino");
            window.DashboardComponents.renderizarNivel3(state);
        });
        document.getElementById("tabNivel3Estatus").addEventListener("click", () => {
            state.pestanaNivel3 = "estatus";
            activarTabNivel3("tabNivel3Estatus");
            window.DashboardComponents.renderizarNivel3(state);
        });
        document.getElementById("tabNivel3Geografia").addEventListener("click", () => {
            state.pestanaNivel3 = "geografia";
            activarTabNivel3("tabNivel3Geografia");
            window.DashboardComponents.renderizarNivel3(state);
        });
        document.getElementById("tabNivel3Caja").addEventListener("click", () => {
            state.pestanaNivel3 = "caja";
            activarTabNivel3("tabNivel3Caja");
            window.DashboardComponents.renderizarNivel3(state);
        });

        // Filtros de tabla
        document.getElementById("busquedaTabla").addEventListener("input", (e) => {
            state.busquedaTexto = e.target.value.toLowerCase().trim();
            state.paginaActual = 1;
            window.DashboardTable.renderizarTablaProteccion(state);
        });

        document.getElementById("filtroEstatus").addEventListener("change", (e) => {
            state.filtroEstatus = e.target.value;
            state.paginaActual = 1;
            window.DashboardTable.renderizarTablaProteccion(state);
        });

        document.getElementById("filtroSLA").addEventListener("change", (e) => {
            state.filtroSLA = e.target.value;
            state.paginaActual = 1;
            window.DashboardTable.renderizarTablaProteccion(state);
        });

        document.getElementById("selectorFilasPorPagina").addEventListener("change", (e) => {
            const v = e.target.value;
            state.filasPorPagina = v === "TODOS" ? 999999 : parseInt(v, 10);
            state.paginaActual = 1;
            window.DashboardTable.renderizarTablaProteccion(state);
        });

        // Ordenamiento por encabezados de columna
        document.querySelectorAll("#tablaProteccion th[data-sort]").forEach(th => {
            th.addEventListener("click", () => {
                const col = th.getAttribute("data-sort");
                if (state.columnaOrden === col) {
                    state.ordenAscendente = !state.ordenAscendente;
                } else {
                    state.columnaOrden = col;
                    state.ordenAscendente = false;
                }
                window.DashboardTable.actualizarIconosOrden(state);
                window.DashboardTable.renderizarTablaProteccion(state);
            });
        });
    }

    // Arranque de la aplicación
    document.addEventListener("DOMContentLoaded", async () => {
        const data = await window.DashboardUtils.cargarDatos();
        if (!data) {
            document.getElementById("bannerAlertas").innerHTML = `
                <div class="alert-card danger">
                    <span class="alert-icon">⚠️</span>
                    <div><strong>Error de Carga:</strong> No se pudo leer <code>dashboard_data.js</code> ni <code>dashboard_data.json</code>. Verifica la carpeta <code>data/processed/</code>.</div>
                </div>`;
            return;
        }
        state.data = data;
        inicializarControles();
        actualizarTodo();
    });
})();
