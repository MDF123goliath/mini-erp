import { api } from "./client.js";

const list = (url) => (params) => api.get(url, { params }).then((r) => r.data);
const crud = (url) => ({
  list: list(url),
  create: (data) => api.post(url, data).then((r) => r.data),
  update: (id, data) => api.patch(`${url}${id}/`, data).then((r) => r.data),
  remove: (id) => api.delete(`${url}${id}/`),
});

export const usersApi = { ...crud("/auth/users/"), remove: undefined };
export const rolesApi = crud("/settings/roles/");
export const holidaysApi = crud("/settings/holidays/");
export const bonusRulesApi = crud("/settings/bonus-rules/");

export const scheduleApi = {
  list: list("/settings/schedule/"),
  update: (id, data) => api.patch(`/settings/schedule/${id}/`, data).then((r) => r.data),
};

export const companyApi = {
  get: () => api.get("/settings/company/").then((r) => r.data),
  update: (data) => api.patch("/settings/company/", data).then((r) => r.data),
};

export const ROLE_OPTIONS = { page_size: 200, ordering: "name" };
