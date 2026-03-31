export type ApiError = {
  status: number;
  message: string;
  request_id?: string;
};

async function parseError(res: Response): Promise<ApiError> {
  const ct = res.headers.get("content-type") ?? "";
  if (ct.includes("application/json")) {
    const body = (await res.json().catch(() => null)) as Record<string, unknown> | null;
    return {
      status: res.status,
      message:
        (body?.detail as Record<string, unknown>)?.error
          ? String((body?.detail as Record<string, Record<string, unknown>>).error.message)
          : String(body?.message ?? body?.detail ?? `Request failed (${res.status})`),
      request_id: body?.request_id as string | undefined,
    };
  }
  const text = await res.text().catch(() => "");
  return { status: res.status, message: text || `Request failed (${res.status})` };
}

export async function apiGet<T>(path: string, signal?: AbortSignal): Promise<T> {
  const res = await fetch(path, { method: "GET", headers: { Accept: "application/json" }, signal });
  if (!res.ok) throw await parseError(res);
  return (await res.json()) as T;
}

export function toQuery(params: Record<string, unknown>): string {
  const sp = new URLSearchParams();
  for (const [k, v] of Object.entries(params)) {
    if (v === undefined || v === null || v === "") continue;
    sp.set(k, String(v));
  }
  const s = sp.toString();
  return s ? `?${s}` : "";
}
