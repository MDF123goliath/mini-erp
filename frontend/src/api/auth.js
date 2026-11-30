import { api } from "./client.js";

export const authApi = {

  login: (username, password) => api.post("/auth/login/", { username, password }).then((r) => r.data),
  logout: (refresh) => api.post("/auth/logout/", { refresh }),
  loginStatus: () => api.get("/auth/login-status/").then((r) => r.data),
  me: () => api.get("/auth/me/").then((r) => r.data),
  changePassword: (oldPassword, newPassword) => api.post("/auth/change-password/", { old_password: oldPassword,  new_password: newPassword, }),
};

export const loginAttemptsApi = {
  list: (params) => api.get("/auth/login-attempts/", { params }).then((r) => r.data),
  unlock: (id) => api.post(`/auth/login-attempts/${id}/unlock/`),
};