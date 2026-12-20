const API_BASE = import.meta.env.VITE_API_BASE_URL || '';

function getUserId() {
  const key = 'andaaz_se_user_id';
  try {
    let id = window.localStorage.getItem(key);
    if (!id) {
      id =
        typeof crypto !== 'undefined' && crypto.randomUUID
          ? crypto.randomUUID()
          : `user-${Date.now()}-${Math.random().toString(36).slice(2, 8)}`;
      window.localStorage.setItem(key, id);
    }
    return id;
  } catch {
    return 'default';
  }
}

function userHeaders(extra = {}) {
  return {
    'X-User-Id': getUserId(),
    ...extra,
  };
}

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

export async function fetchPreferences() {
  const res = await fetch(`${API_BASE}/api/preferences`, {
    headers: userHeaders(),
  });
  return handleResponse(res);
}

export async function saveDefaultPreferences(preferences) {
  const res = await fetch(`${API_BASE}/api/preferences`, {
    method: 'PUT',
    headers: userHeaders({ 'Content-Type': 'application/json' }),
    body: JSON.stringify(preferences),
  });
  return handleResponse(res);
}

export async function uploadVideo(file) {
  const formData = new FormData();
  formData.append('file', file);
  const res = await fetch(`${API_BASE}/api/upload`, {
    method: 'POST',
    headers: userHeaders(),
    body: formData,
  });
  return handleResponse(res);
}

export async function uploadYouTubeUrl(url) {
  const res = await fetch(`${API_BASE}/api/upload-youtube`, {
    method: 'POST',
    headers: userHeaders({ 'Content-Type': 'application/json' }),
    body: JSON.stringify({ url }),
  });
  return handleResponse(res);
}

export function getVideoPreviewUrl(videoId) {
  return `${API_BASE}/api/video/${encodeURIComponent(videoId)}`;
}

export async function startProcessing(
  videoId,
  preferences = null,
  saveAsDefault = false,
  language = 'auto'
) {
  const options = {
    method: 'POST',
    headers: userHeaders(),
  };
  if (preferences || language !== 'auto') {
    options.headers['Content-Type'] = 'application/json';
    options.body = JSON.stringify({
      preferences: preferences || {
        servings: 2,
        spice_level: 'Medium',
        oil_preference: 'Normal',
        salt_preference: 'Normal',
        taste_preference: 'Balanced',
        dietary_preference: 'No Restriction',
        additional_instructions: '',
      },
      save_as_default: saveAsDefault,
      language,
    });
  }
  const res = await fetch(`${API_BASE}/api/process/${encodeURIComponent(videoId)}`, options);
  return handleResponse(res);
}

export async function personalizeRecipe(videoId, preferences, saveAsDefault = false) {
  const res = await fetch(`${API_BASE}/api/personalize/${encodeURIComponent(videoId)}`, {
    method: 'POST',
    headers: userHeaders({ 'Content-Type': 'application/json' }),
    body: JSON.stringify({
      preferences,
      save_as_default: saveAsDefault,
    }),
  });
  return handleResponse(res);
}

export async function getProcessingStatus(videoId) {
  const res = await fetch(`${API_BASE}/api/status/${encodeURIComponent(videoId)}`, {
    headers: userHeaders(),
  });
  return handleResponse(res);
}

export async function getRecipeResult(videoId) {
  const res = await fetch(`${API_BASE}/api/result/${encodeURIComponent(videoId)}`, {
    headers: userHeaders(),
  });
  return handleResponse(res);
}
