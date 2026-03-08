/**
 * API kliens — Axios wrapper a KözpénzGráf backend-hez
 *
 * Egységes hibakezelés és base URL konfiguráció.
 */

import axios, { type AxiosInstance, type AxiosError } from "axios";
import type { EntityProfile, GraphResponse } from "@/types/graph";

// Base URL környezeti változóból vagy alapértelmezett
const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || "";

/** Axios instance konfiguráció */
const apiClient: AxiosInstance = axios.create({
  baseURL: `${API_BASE_URL}/api/v1`,
  timeout: 30_000,
  headers: {
    "Content-Type": "application/json",
  },
});

// ---------------------------------------------------------------------------
// Response interceptor — egységes hibakezelés
// ---------------------------------------------------------------------------

apiClient.interceptors.response.use(
  (response) => response,
  (error: AxiosError) => {
    const message =
      (error.response?.data as { detail?: string })?.detail ||
      error.message ||
      "Ismeretlen hiba";

    console.error("API hiba:", {
      status: error.response?.status,
      url: error.config?.url,
      message,
    });

    return Promise.reject(new Error(message));
  }
);

// ---------------------------------------------------------------------------
// API metódusok
// ---------------------------------------------------------------------------

export interface GraphQueryParams {
  node_type?: string;
  depth?: number;
}

/**
 * Szomszédsági gráf lekérdezés.
 *
 * @param nodeId - A középponti node UUID azonosítója
 * @param params - Lekérdezési paraméterek (node_type, depth)
 */
export async function fetchGraphNeighbors(
  nodeId: string,
  params: GraphQueryParams = {}
): Promise<GraphResponse> {
  const response = await apiClient.get<GraphResponse>(
    `/graph/neighbors/${nodeId}`,
    { params }
  );
  return response.data;
}

/**
 * Entitás profil lekérdezés.
 *
 * @param entityType - Entitás típusa (company/institution/person/tender/contract)
 * @param entityId - Az entitás UUID azonosítója
 */
export async function fetchEntityProfile(
  entityType: string,
  entityId: string
): Promise<EntityProfile> {
  const response = await apiClient.get<EntityProfile>(
    `/entity/${entityType}/${entityId}`
  );
  return response.data;
}

/**
 * Entitás keresés névtöredék alapján.
 *
 * @param query - Keresési kifejezés (min. 2 karakter)
 */
export interface SearchResult {
  id: string;
  name: string;
  type: string;
  subtitle?: string;
}

export async function searchEntities(query: string): Promise<SearchResult[]> {
  const response = await apiClient.get<{ results: SearchResult[] }>(
    "/entity/search",
    { params: { q: query } }
  );
  return response.data.results;
}

/**
 * Health check.
 */
export async function fetchHealth(): Promise<{ status: string; version: string }> {
  const response = await apiClient.get("/health");
  return response.data;
}

export default apiClient;
