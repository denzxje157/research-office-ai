import type {
  ApproveRunRequest,
  CreateRunRequest,
  HumanResolutionPayload,
  RunDetailResponse,
  RunSummary,
} from "./types";

export const API_BASE_URL = (
  process.env.NEXT_PUBLIC_API_BASE_URL || "http://localhost:8000"
).replace(/\/+$/, "");

export class ApiError extends Error {
  status: number;
  detail: string;

  constructor(status: number, detail: string) {
    super(detail);
    this.name = "ApiError";
    this.status = status;
    this.detail = detail;
  }
}

async function requestJson<T>(path: string, init?: RequestInit): Promise<T> {
  let response: Response;
  try {
    response = await fetch(`${API_BASE_URL}${path}`, {
      ...init,
      headers: {
        "Content-Type": "application/json",
        ...(init?.headers ?? {}),
      },
      cache: "no-store",
    });
  } catch {
    throw new ApiError(
      0,
      `Không thể kết nối Backend tại ${API_BASE_URL}. Hãy khởi động FastAPI (uv run python -m app.main).`
    );
  }

  if (!response.ok) {
    let detail = `Lỗi HTTP ${response.status}`;
    try {
      const body = (await response.json()) as { detail?: unknown };
      if (typeof body?.detail === "string") {
        detail = body.detail;
      } else if (body?.detail) {
        detail = JSON.stringify(body.detail);
      }
    } catch {
      // ignore non-JSON error body
    }
    if (response.status === 409) {
      detail = `Trạng thái phiên chạy không hợp lệ để thao tác (409 Conflict): ${detail}`;
    }
    throw new ApiError(response.status, detail);
  }

  return (await response.json()) as T;
}

export async function listRuns(limit = 30): Promise<RunSummary[]> {
  return requestJson<RunSummary[]>(`/api/runs?limit=${limit}`);
}

export async function createRun(payload: CreateRunRequest): Promise<RunSummary> {
  return requestJson<RunSummary>("/api/runs", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function getRunDetail(runId: string): Promise<RunDetailResponse> {
  return requestJson<RunDetailResponse>(`/api/runs/${encodeURIComponent(runId)}`);
}

export async function resolveEscalation(
  runId: string,
  payload: HumanResolutionPayload
): Promise<RunDetailResponse> {
  return requestJson<RunDetailResponse>(
    `/api/runs/${encodeURIComponent(runId)}/resolve`,
    {
      method: "POST",
      body: JSON.stringify(payload),
    }
  );
}

export async function approveRun(
  runId: string,
  payload: ApproveRunRequest
): Promise<RunDetailResponse> {
  return requestJson<RunDetailResponse>(
    `/api/runs/${encodeURIComponent(runId)}/approve`,
    {
      method: "POST",
      body: JSON.stringify(payload),
    }
  );
}

export function getRunEventsUrl(runId: string, fromIndex = 0): string {
  const qs = fromIndex > 0 ? `?from_index=${fromIndex}` : "";
  return `${API_BASE_URL}/api/runs/${encodeURIComponent(runId)}/events${qs}`;
}

export function getArtifactDownloadUrl(runId: string, artifactId: string): string {
  return `${API_BASE_URL}/api/runs/${encodeURIComponent(runId)}/artifacts/${encodeURIComponent(artifactId)}/download`;
}
