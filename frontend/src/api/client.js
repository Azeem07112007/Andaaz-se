const API_BASE = import.meta.env.VITE_API_BASE_URL || '';

async function handleResponse(res) {
  if (!res.ok) {
    let detail = `Request failed (${res.status})`;
    try {
      const data = await res.json();
      detail = data.detail || detail;
    } catch {
      // ignore non-json error body
    }
    throw new Error(detail);
  }
  return res.json();
}

export async function fetchHealth() {
  const res = await fetch(`${API_BASE}/api/health`);
  return handleResponse(res);
}

export async function uploadVideo(file) {
  const formData = new FormData();
  formData.append('file', file);
  const res = await fetch(`${API_BASE}/api/upload`, {
    method: 'POST',
    body: formData,
  });
  return handleResponse(res);
}

export async function startProcessing(videoId) {
  const res = await fetch(`${API_BASE}/api/process/${encodeURIComponent(videoId)}`, {
    method: 'POST',
  });
  return handleResponse(res);
}

export async function getProcessingStatus(videoId) {
  const res = await fetch(`${API_BASE}/api/status/${encodeURIComponent(videoId)}`);
  return handleResponse(res);
}

export async function getRecipeResult(videoId) {
  const res = await fetch(`${API_BASE}/api/result/${encodeURIComponent(videoId)}`);
  return handleResponse(res);
}
