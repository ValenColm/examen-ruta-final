const TOKEN_KEY = "bioma_token";
const USER_KEY = "bioma_user";

export interface AuthUser {
  id: number;
  nombre: string;
  email: string;
  acreditacion: number;
  cargo: string;
}

export function getToken(): string | null {
  return localStorage.getItem(TOKEN_KEY);
}

export function getStoredUser(): AuthUser | null {
  const raw = localStorage.getItem(USER_KEY);
  if (!raw) return null;
  try {
    return JSON.parse(raw) as AuthUser;
  } catch {
    return null;
  }
}

export function saveSession(token: string, user: AuthUser) {
  localStorage.setItem(TOKEN_KEY, token);
  localStorage.setItem(USER_KEY, JSON.stringify(user));
}

export function clearSession() {
  localStorage.removeItem(TOKEN_KEY);
  localStorage.removeItem(USER_KEY);
}

function extractUser(data: any): AuthUser {
  const u = data.user ?? {};
  return {
    id: u.id,
    nombre: u.nombre,
    email: u.email,
    acreditacion: u.nivel_acreditacion ?? 1,
    cargo: u.cargo ?? "",
  };
}

async function parseError(res: Response): Promise<string> {
  try {
    const j = await res.json();
    return j?.error?.mensaje ?? `Error ${res.status}`;
  } catch {
    return `Error ${res.status}`;
  }
}

export async function apiLogin(email: string, password: string): Promise<AuthUser> {
  const res = await fetch("/api/auth/login", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ email, password }),
  });
  if (!res.ok) throw new Error(await parseError(res));
  const json = await res.json();
  const user = extractUser(json.data);
  saveSession(json.data.accessToken, user);
  return user;
}

export async function apiRegister(nombre: string, email: string, password: string, cargo: string): Promise<AuthUser> {
  const res = await fetch("/api/auth/register", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ nombre, email, password, cargo }),
  });
  if (!res.ok) throw new Error(await parseError(res));
  const json = await res.json();
  const user = extractUser(json.data);
  saveSession(json.data.accessToken, user);
  return user;
}

export async function authFetch(url: string, init: RequestInit = {}): Promise<Response> {
  const token = getToken();
  const headers = { ...(init.headers ?? {}), Authorization: `Bearer ${token ?? ""}` };
  return fetch(url, { ...init, headers });
}
