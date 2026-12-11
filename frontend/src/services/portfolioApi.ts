import { api } from "./api";
import type {
  Certification,
  CertificationFilters,
  CertificationInput,
  Page,
  PortfolioSummary,
  Project,
  ProjectFilters,
  ProjectInput,
} from "./portfolioTypes";

export const portfolioApi = {
  summary: () => api<PortfolioSummary>("/portfolio/summary"),

  listProjects: (f: ProjectFilters) => api<Page<Project>>("/projects", { query: { ...f } }),
  createProject: (body: ProjectInput) => api<Project>("/projects", { method: "POST", body }),
  updateProject: (id: string, body: ProjectInput) => api<Project>(`/projects/${id}`, { method: "PUT", body }),
  deleteProject: (id: string) => api<void>(`/projects/${id}`, { method: "DELETE" }),

  listCertifications: (f: CertificationFilters) => api<Page<Certification>>("/certifications", { query: { ...f } }),
  createCertification: (body: CertificationInput) => api<Certification>("/certifications", { method: "POST", body }),
  updateCertification: (id: string, body: CertificationInput) => api<Certification>(`/certifications/${id}`, { method: "PUT", body }),
  setVerification: (id: string, is_verified: boolean, note: string | null = null) =>
    api<Certification>(`/certifications/${id}/verification`, { method: "PUT", body: { is_verified, note } }),
  deleteCertification: (id: string) => api<void>(`/certifications/${id}`, { method: "DELETE" }),
};
