/**
 * utils.js — Utilidades de formato y carga de datos para el Dashboard SOCAP
 */
window.DashboardUtils = {
    formatearMoneda: function (n) {
        if (n === null || n === undefined || isNaN(n)) return "$0.00";
        return "$" + Number(n).toLocaleString("es-MX", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
    },

    formatearMonedaMillones: function (n) {
        if (!n) return "$0.00M";
        return "$" + (n / 1000000).toFixed(2) + "M";
    },

    formatearNumero: function (n) {
        if (n === null || n === undefined || isNaN(n)) return "0";
        return Number(n).toLocaleString("es-MX");
    },

    formatearPorcentaje: function (n) {
        if (n === null || n === undefined || isNaN(n)) return "0.0%";
        return Number(n).toFixed(2) + "%";
    },

    cargarDatos: async function () {
        // Opción 1: Variable global precargada desde dashboard_data.js (ideal para file://)
        if (window.DASHBOARD_DATA && window.DASHBOARD_DATA.metadata) {
            return window.DASHBOARD_DATA;
        }

        // Opción 2: Fallback asíncrono con fetch cuando corre en servidor HTTP
        try {
            const res = await fetch("../data/processed/dashboard_data.json");
            if (res.ok) return await res.json();
        } catch (e) {
            console.warn("Fallo fetch relativo dashboard_data.json, probando /api/dashboard");
        }

        try {
            const res = await fetch("/api/dashboard");
            if (res.ok) return await res.json();
        } catch (e) {
            console.error("Error crítico: no se pudo cargar la fuente de datos.");
        }

        return null;
    }
};
