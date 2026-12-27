import { auth } from './firebase';

let activeSchoolId = '';

export function setActiveSchoolId(id: string) {
  activeSchoolId = id;
}

export function getActiveSchoolId(): string {
  return activeSchoolId;
}

export class ApiError extends Error {
  status: number;
  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

export async function apiRequest<T>(
  path: string,
  options: RequestInit = {}
): Promise<T> {
  const user = auth.currentUser;
  const headers: Record<string, string> = {
    'Content-Type': 'application/json',
    ...((options.headers as Record<string, string>) || {}),
  };
  if (user) {
    const token = await user.getIdToken();
    headers['Authorization'] = `Bearer ${token}`;
  }
  if (activeSchoolId) {
    headers['X-School-Id'] = activeSchoolId;
  }
  const res = await fetch(path, { ...options, headers });
  if (!res.ok) {
    let detail = `Request failed (${res.status})`;
    try {
      const data = await res.json();
      if (data?.detail) detail = typeof data.detail === 'string' ? data.detail : JSON.stringify(data.detail);
    } catch {
      // ignore non-JSON body
    }
    throw new ApiError(res.status, detail);
  }
  return res.json() as Promise<T>;
}
