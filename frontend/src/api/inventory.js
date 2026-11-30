import { api } from "./client.js";

const crud = (resource) => ({
  list: (params) => api.get(`/inventory/${resource}/`, { params }).then((r) => r.data),
  create: (data) => api.post(`/inventory/${resource}/`, data).then((r) => r.data),
  update: (id, data) => api.patch(`/inventory/${resource}/${id}/`, data).then((r) => r.data),
  remove: (id) => api.delete(`/inventory/${resource}/${id}/`),
});

export const categoriesApi = crud("categories");
export const suppliersApi = crud("suppliers");

export const articlesApi = {
  ...crud("articles"),
  adjustStock: (id, data) =>
    api.post(`/inventory/articles/${id}/adjust-stock/`, data).then((r) => r.data),
  movements: (id, params) =>
    api.get(`/inventory/articles/${id}/movements/`, { params }).then((r) => r.data),
};

const deliveries = crud("deliveries");
export const deliveriesApi = {
  list: deliveries.list,
  create: deliveries.create,
  update: deliveries.update,
  receive: (id) => api.post(`/inventory/deliveries/${id}/receive/`).then((r) => r.data),
  cancel: (id) => api.post(`/inventory/deliveries/${id}/cancel/`).then((r) => r.data),
};

export const purchaseOrdersApi = {
  list: (params) => api.get("/inventory/purchase-orders/", { params }).then((r) => r.data),
  create: (data) => api.post("/inventory/purchase-orders/", data).then((r) => r.data),
  update: (id, data) => api.patch(`/inventory/purchase-orders/${id}/`, data).then((r) => r.data),
  receive: (id, data = {}) => api.post(`/inventory/purchase-orders/${id}/receive/`, data).then((r) => r.data),
  cancel: (id) => api.post(`/inventory/purchase-orders/${id}/cancel/`).then((r) => r.data),
  close: (id) => api.post(`/inventory/purchase-orders/${id}/close/`).then((r) => r.data),
  downloadPdf: async (po) => {
    const response = await api.get(`/inventory/purchase-orders/${po.id}/pdf/`, { responseType: "blob" });
    const url = window.URL.createObjectURL(new Blob([response.data], { type: "application/pdf" }));
    const link = document.createElement("a");
    link.href = url;
    link.download = `${po.reference}.pdf`;
    link.click();
    window.URL.revokeObjectURL(url);
  },
};

export const movementsApi = {
  list: (params) => api.get("/inventory/stock-movements/", { params }).then((r) => r.data),
};

// Paramètres pour remplir une liste déroulante (jusqu'à 200 éléments actifs).
export const OPTIONS_PARAMS = { page_size: 200, ordering: "name" };
