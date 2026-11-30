import { api } from "./client.js";

const list = (resource) => (params) => api.get(`/sales/${resource}/`, { params }).then((r) => r.data);

export const customersApi = {
  list: list("customers"),
  create: (data) => api.post("/sales/customers/", data).then((r) => r.data),
  update: (id, data) => api.patch(`/sales/customers/${id}/`, data).then((r) => r.data),
  remove: (id) => api.delete(`/sales/customers/${id}/`),
};

export const paymentMethodsApi = { list: list("payment-methods") };

export const salesApi = {
  list: list("sales"),
  create: (data) => api.post("/sales/sales/", data).then((r) => r.data),
  confirm: (id) => api.post(`/sales/sales/${id}/confirm/`).then((r) => r.data),
  cancel: (id) => api.post(`/sales/sales/${id}/cancel/`).then((r) => r.data),
};

export const invoicesApi = {
  list: list("invoices"),
  // Télécharge le PDF avec le jeton d'accès, puis déclenche l'enregistrement du fichier.
  async downloadPdf(invoice) {
    const response = await api.get(`/sales/invoices/${invoice.id}/pdf/`, { responseType: "blob" });
    const url = URL.createObjectURL(response.data);
    const link = document.createElement("a");
    link.href = url;
    link.download = `${invoice.number}.pdf`;
    document.body.appendChild(link);
    link.click();
    link.remove();
    URL.revokeObjectURL(url);
  },
};

export const paymentsApi = {
  create: (data) => api.post("/sales/payments/", data).then((r) => r.data),
};
