import { api } from "./client.js";

const list = (resource) => (params) => api.get(`/hr/${resource}/`, { params }).then((r) => r.data);
const post = (url, data) => api.post(url, data).then((r) => r.data);

export const employeesApi = {
  list: list("employees"),
  create: (data) => post("/hr/employees/", data),
  update: (id, data) => api.patch(`/hr/employees/${id}/`, data).then((r) => r.data),
  availableUsers: () => api.get("/hr/employees/available-users/").then((r) => r.data),
  downloadPayslip: async (employee, year, month) => {
    const response = await api.get(`/hr/employees/${employee.id}/payslip/`, {
      params: { year, month },
      responseType: "blob",
    });
    const url = window.URL.createObjectURL(new Blob([response.data], { type: "application/pdf" }));
    const link = document.createElement("a");
    link.href = url;
    link.download = `fiche-paie-${employee.matricule}-${year}-${String(month).padStart(2, "0")}.pdf`;
    link.click();
    window.URL.revokeObjectURL(url);
  },
};

export const attendanceApi = {
  list: list("attendance"),
  create: (data) => post("/hr/attendance/", data),
  update: (id, data) => api.patch(`/hr/attendance/${id}/`, data).then((r) => r.data),
  remove: (id) => api.delete(`/hr/attendance/${id}/`),
  summary: (params) => api.get("/hr/attendance/summary/", { params }).then((r) => r.data),
};

export const sanctionsApi = {
  list: list("sanctions"),
  create: (data) => post("/hr/sanctions/", data),
};

export const leaveTypesApi = { list: list("leave-types") };

export const leavesApi = {
  list: list("leave-requests"),
  create: (data) => post("/hr/leave-requests/", data),
  approve: (id) => post(`/hr/leave-requests/${id}/approve/`),
  reject: (id) => post(`/hr/leave-requests/${id}/reject/`),
  cancel: (id) => post(`/hr/leave-requests/${id}/cancel/`),
};

export const leaveBalancesApi = { list: list("leave-balances") };

export const bonusesApi = {
  list: list("bonuses"),
  compute: (year) => post("/hr/bonuses/compute/", { year }),
  validate: (id) => post(`/hr/bonuses/${id}/validate/`),
  pay: (id) => post(`/hr/bonuses/${id}/pay/`),
};

// Listes déroulantes : employés actifs (jusqu'à 200).
export const EMPLOYEE_OPTIONS = { page_size: 200, ordering: "last_name", status: "active" };
