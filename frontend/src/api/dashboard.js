import { api } from "./client.js";

const MIME = {
  pdf: "application/pdf",
  xlsx: "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
};

// Télécharge le rapport de la période dans le format demandé (« pdf » ou « xlsx »).
async function downloadReport(format, params) {
  const response = await api.get(`/dashboard/report/${format}/`, { params, responseType: "blob" });
  const url = window.URL.createObjectURL(new Blob([response.data], { type: MIME[format] }));
  const link = document.createElement("a");
  link.href = url;
  link.download = `rapport-${params.date_from}_${params.date_to}.${format}`;
  link.click();
  window.URL.revokeObjectURL(url);
}

export const dashboardApi = {
  overview: (params) => api.get("/dashboard/overview/", { params }).then((r) => r.data),
  report: (params) => api.get("/dashboard/report/", { params }).then((r) => r.data),
  downloadReportPdf: (params) => downloadReport("pdf", params),
  downloadReportXlsx: (params) => downloadReport("xlsx", params),
};
