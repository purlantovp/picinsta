import axios from "axios";

export const api = axios.create({ baseURL: "/api" });

const TOKEN_KEY = "picinsta_token";

export const getToken = () => localStorage.getItem(TOKEN_KEY);
export const setToken = (token: string) => localStorage.setItem(TOKEN_KEY, token);
export const clearToken = () => localStorage.removeItem(TOKEN_KEY);

// Attach token to every request
api.interceptors.request.use((config) => {
  const token = getToken();
  if (token) config.headers.Authorization = `Bearer ${token}`;
  return config;
});

// On 401, clear token so the app re-renders the login screen
api.interceptors.response.use(
  (r) => r,
  (err) => {
    if (err.response?.status === 401) clearToken();
    return Promise.reject(err);
  }
);

export const login = (username: string, password: string) =>
  api.post<{ token: string }>("/auth/login", { username, password }).then((r) => {
    setToken(r.data.token);
    return r.data.token;
  });

export interface Character {
  id: number;
  name: string;
  description: string;
  trigger_words: string;
  default_negative: string;
  reference_image_path: string | null;
  created_at: string;
}

export interface Session {
  id: number;
  name: string;
  character_id: number | null;
  character: Character | null;
  created_at: string;
}

export interface Generation {
  id: number;
  session_id: number;
  prompt: string;
  negative_prompt: string;
  params: Record<string, unknown>;
  image_paths: string[];
  comfyui_prompt_id: string | null;
  status: string;
  created_at: string;
}

export interface GenerateRequest {
  session_id: number;
  prompt: string;
  negative_prompt?: string;
  width?: number;
  height?: number;
  steps?: number;
  cfg?: number;
  seed?: number;
  checkpoint?: string;
}

// Characters
export const getCharacters = () => api.get<Character[]>("/characters").then((r) => r.data);
export const createCharacter = (body: Omit<Character, "id" | "created_at" | "reference_image_path">) =>
  api.post<Character>("/characters", body).then((r) => r.data);
export const deleteCharacter = (id: number) => api.delete(`/characters/${id}`);
export const uploadReferenceImage = (id: number, file: File) => {
  const form = new FormData();
  form.append("file", file);
  return api.post(`/characters/${id}/reference-image`, form).then((r) => r.data);
};

// Sessions
export const getSessions = () => api.get<Session[]>("/sessions").then((r) => r.data);
export const createSession = (body: { name: string; character_id?: number | null }) =>
  api.post<Session>("/sessions", body).then((r) => r.data);
export const deleteSession = (id: number) => api.delete(`/sessions/${id}`);

// Generations
export const getGenerations = (sessionId: number) =>
  api.get<Generation[]>(`/sessions/${sessionId}/generations`).then((r) => r.data);
export const getGeneration = (id: number) =>
  api.get<Generation>(`/generations/${id}`).then((r) => r.data);
export const generate = (body: GenerateRequest) =>
  api.post<Generation>("/generate", body).then((r) => r.data);

// ComfyUI
export const getCheckpoints = () => api.get<string[]>("/comfyui/checkpoints").then((r) => r.data);
export const getComfyStatus = () =>
  api.get<{ online: boolean }>("/comfyui/status").then((r) => r.data);
