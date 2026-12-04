import type {
  ApiErrorBody,
  CatalogResponse,
  QueryDraft,
  QueryExecution,
  QueryHistoryItem,
  SavedConnection,
  TokenPair,
  UserProfile,
} from '@/types/api';

const API_BASE_URL = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000/api/v1';
const API_TIMEOUT_MS = Number(process.env.NEXT_PUBLIC_API_TIMEOUT_MS || 30000);
const TOKEN_KEY = 'querymind_workspace_token';
const REFRESH_TOKEN_KEY = 'querymind_refresh_token';

export class ApiError extends Error {
  constructor(
    message: string,
    public status: number,
    public requestId?: string
  ) {
    super(message);
  }
}

let sessionGeneration = 0;
let pendingRefresh: Promise<string> | null = null;

function safeGetItem(key: string): string | null {
  try {
    return typeof window === 'undefined' ? null : window.localStorage.getItem(key);
  } catch {
    return null;
  }
}

function safeRemoveItem(key: string): void {
  try {
    if (typeof window !== 'undefined') window.localStorage.removeItem(key);
  } catch {
    // Ignore storage errors during cleanup.
  }
}

export function hasStoredToken(): boolean {
  return Boolean(safeGetItem(TOKEN_KEY));
}

export function storeTokens(pair: TokenPair, bumpGeneration = true): void {
  if (bumpGeneration) {
    sessionGeneration += 1;
    pendingRefresh = null;
  }
  try {
    window.localStorage.setItem(TOKEN_KEY, pair.access_token);
    window.localStorage.setItem(REFRESH_TOKEN_KEY, pair.refresh_token);
  } catch {
    throw new ApiError('Browser storage is unavailable; enable storage to sign in.', 500);
  }
}

export function clearTokens(): void {
  sessionGeneration += 1;
  pendingRefresh = null;
  safeRemoveItem(TOKEN_KEY);
  safeRemoveItem(REFRESH_TOKEN_KEY);
}

async function refreshAccessToken(): Promise<string> {
  const refreshToken = safeGetItem(REFRESH_TOKEN_KEY);
  if (!refreshToken) {
    clearTokens();
    throw new ApiError('Your session has expired. Please sign in again.', 401);
  }
  if (!pendingRefresh) {
    const generation = sessionGeneration;
    const refreshPromise = (async () => {
      const controller = new AbortController();
      const timeout = window.setTimeout(() => controller.abort(), API_TIMEOUT_MS);
      try {
        const response = await fetch(`${API_BASE_URL}/auth/refresh`, {
          method: 'POST',
          signal: controller.signal,
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ refresh_token: refreshToken }),
        });
        if (!response.ok) {
          const invalidSession =
            response.status === 400 || response.status === 401 || response.status === 403;
          if (invalidSession && generation === sessionGeneration) {
            clearTokens();
          }
          throw new ApiError(
            invalidSession
              ? 'Your session has expired. Please sign in again.'
              : 'Could not refresh your session; please try again.',
            response.status
          );
        }
        const pair = (await response.json()) as TokenPair;
        if (generation !== sessionGeneration) {
          throw new ApiError('Your session changed; please sign in again.', 401);
        }
        storeTokens(pair, false);
        return pair.access_token;
      } catch (error) {
        if (error instanceof DOMException && error.name === 'AbortError')
          throw new ApiError('Request timed out', 408);
        throw error;
      } finally {
        window.clearTimeout(timeout);
      }
    })().finally(() => {
      if (pendingRefresh === refreshPromise) {
        pendingRefresh = null;
      }
    });
    pendingRefresh = refreshPromise;
  }
  return pendingRefresh;
}

async function request<T>(
  path: string,
  init?: RequestInit,
  authenticated = false,
  retried = false
): Promise<T> {
  const controller = new AbortController();
  const timeout = window.setTimeout(() => controller.abort(), API_TIMEOUT_MS);
  try {
    let token: string | null = null;
    if (authenticated) {
      token = safeGetItem(TOKEN_KEY);
      if (!token) {
        if (safeGetItem(REFRESH_TOKEN_KEY)) {
          token = await refreshAccessToken();
        } else {
          throw new ApiError('Please sign in to continue', 401);
        }
      }
    }

    const response = await fetch(`${API_BASE_URL}${path}`, {
      ...init,
      signal: controller.signal,
      headers: {
        'Content-Type': 'application/json',
        ...(token ? { Authorization: `Bearer ${token}` } : {}),
        ...init?.headers,
      },
    });

    if (response.status === 401 && authenticated && !retried) {
      window.clearTimeout(timeout);
      if (safeGetItem(REFRESH_TOKEN_KEY)) {
        await refreshAccessToken();
        return request<T>(path, init, authenticated, true);
      }
      if (safeGetItem(TOKEN_KEY) === token) {
        clearTokens();
      }
    }

    const body = (await response.json().catch(() => ({}))) as ApiErrorBody;
    if (!response.ok) {
      if (response.status === 401 && authenticated && safeGetItem(TOKEN_KEY) === token) {
        clearTokens();
      }
      const validation = Array.isArray(body.detail)
        ? body.detail.map((item) => item.msg).join(', ')
        : body.detail;
      throw new ApiError(
        body.error?.message || validation || 'Request failed',
        response.status,
        body.error?.request_id || response.headers.get('X-Request-ID') || undefined
      );
    }
    return body as T;
  } catch (error) {
    if (error instanceof DOMException && error.name === 'AbortError')
      throw new ApiError('Request timed out', 408);
    throw error;
  } finally {
    window.clearTimeout(timeout);
  }
}

export const api = {
  register: async (email: string, password: string) => {
    const pair = await request<TokenPair>('/auth/register', {
      method: 'POST',
      body: JSON.stringify({ email, password }),
    });
    storeTokens(pair);
    return pair;
  },
  login: async (email: string, password: string) => {
    const pair = await request<TokenPair>('/auth/login', {
      method: 'POST',
      body: JSON.stringify({ email, password }),
    });
    storeTokens(pair);
    return pair;
  },
  me: () => request<UserProfile>('/auth/me', undefined, true),
  logout: () => {
    clearTokens();
  },
  listConnections: () => request<SavedConnection[]>('/connections', undefined, true),
  createConnection: (body: Record<string, unknown>) =>
    request<SavedConnection>('/connections', { method: 'POST', body: JSON.stringify(body) }, true),
  testConnection: (id: string) =>
    request<{ status: string; read_only: boolean | null; warnings: string[] }>(
      `/connections/${id}/test`,
      { method: 'POST' },
      true
    ),
  deleteConnection: (id: string) => request<void>(`/connections/${id}`, { method: 'DELETE' }, true),
  refreshSchema: (id: string) =>
    request<CatalogResponse>(`/connections/${id}/refresh-schema`, { method: 'POST' }, true),
  connectionSchema: (id: string) =>
    request<CatalogResponse>(`/connections/${id}/schema`, undefined, true),
  generateQuery: (connection_id: string, question: string) =>
    request<QueryDraft>(
      '/queries/generate',
      { method: 'POST', body: JSON.stringify({ connection_id, question }) },
      true
    ),
  executeDraft: (draft_id: string) =>
    request<QueryExecution>(
      '/queries/execute',
      { method: 'POST', body: JSON.stringify({ draft_id }) },
      true
    ),
  saveExecutedAsVerified: (queryId: number) =>
    request<{ id: number; status: string }>(
      `/queries/${queryId}/verified-example`,
      { method: 'POST' },
      true
    ),
  history: () => request<{ items: QueryHistoryItem[] }>('/queries/history', undefined, true),
};
