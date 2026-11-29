/**
 * BuildCorp Enterprise - Cliente API REST Centralizado (JWT)
 *
 * En producción (EC2 Frontend independiente), cambiar API_BASE_URL
 * por la URL de Amazon API Gateway o del Backend EC2, por ejemplo:
 * const API_BASE_URL = 'https://xxxxxx.execute-api.us-east-1.amazonaws.com/prod';
 */
const API_BASE_URL = 'http://127.0.0.1:8000';

const STORAGE_KEYS = {
    ACCESS: 'buildcorp_access_token',
    REFRESH: 'buildcorp_refresh_token',
    USER: 'buildcorp_username',
};

function getAccessToken() {
    return localStorage.getItem(STORAGE_KEYS.ACCESS);
}

function getRefreshToken() {
    return localStorage.getItem(STORAGE_KEYS.REFRESH);
}

function setSession(access, refresh, username) {
    if (access) localStorage.setItem(STORAGE_KEYS.ACCESS, access);
    if (refresh) localStorage.setItem(STORAGE_KEYS.REFRESH, refresh);
    if (username) localStorage.setItem(STORAGE_KEYS.USER, username);
}

function clearSession() {
    localStorage.removeItem(STORAGE_KEYS.ACCESS);
    localStorage.removeItem(STORAGE_KEYS.REFRESH);
    localStorage.removeItem(STORAGE_KEYS.USER);
}

function getCurrentUsername() {
    return localStorage.getItem(STORAGE_KEYS.USER) || 'USUARIO';
}

function requireAuth() {
    if (!getAccessToken()) {
        window.location.href = 'login.html';
        return false;
    }
    const userBadge = document.getElementById('currentUserLabel');
    if (userBadge) {
        userBadge.textContent = getCurrentUsername().toUpperCase();
    }
    return true;
}

function logout() {
    clearSession();
    window.location.href = 'login.html';
}

function showGlobalAlert(message, type = 'danger') {
    let container = document.getElementById('globalAlertContainer');
    if (!container) {
        container = document.createElement('div');
        container.id = 'globalAlertContainer';
        container.style.position = 'fixed';
        container.style.top = '20px';
        container.style.right = '20px';
        container.style.zIndex = '9999';
        container.style.maxWidth = '420px';
        document.body.appendChild(container);
    }

    const alertDiv = document.createElement('div');
    alertDiv.className = `alert alert-${type} alert-dismissible fade show shadow`;
    alertDiv.role = 'alert';
    alertDiv.innerHTML = `
        <div>${escapeHtml(message)}</div>
        <button type="button" class="btn-close" data-bs-dismiss="alert" aria-label="Close"></button>
    `;
    container.appendChild(alertDiv);

    setTimeout(() => {
        if (alertDiv.parentNode) {
            alertDiv.remove();
        }
    }, 6000);
}

function escapeHtml(text) {
    if (text === null || text === undefined) return '';
    return String(text)
        .replace(/&/g, '&amp;')
        .replace(/</g, '&lt;')
        .replace(/>/g, '&gt;')
        .replace(/"/g, '&quot;')
        .replace(/'/g, '&#039;');
}

function formatApiError(data, fallback = 'Ocurrió un error al procesar la solicitud.') {
    if (!data) return fallback;
    if (typeof data === 'string') return data;
    if (data.detail) return data.detail;
    if (data.error) return data.error;
    if (Array.isArray(data.non_field_errors) && data.non_field_errors.length > 0) {
        return data.non_field_errors.join(' ');
    }
    const parts = [];
    for (const [key, value] of Object.entries(data)) {
        const msg = Array.isArray(value) ? value.join(', ') : String(value);
        parts.push(`${key}: ${msg}`);
    }
    return parts.length > 0 ? parts.join(' | ') : fallback;
}

async function refreshAccessToken() {
    const refresh = getRefreshToken();
    if (!refresh) return false;

    try {
        const resp = await fetch(`${API_BASE_URL}/api/token/refresh/`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ refresh }),
        });
        if (!resp.ok) return false;
        const data = await resp.json();
        if (data.access) {
            setSession(data.access, data.refresh || refresh, null);
            return true;
        }
        return false;
    } catch {
        return false;
    }
}

async function apiFetch(endpoint, options = {}, retryOn401 = true) {
    const url = endpoint.startsWith('http') ? endpoint : `${API_BASE_URL}${endpoint}`;
    const headers = new Headers(options.headers || {});

    if (!(options.body instanceof FormData) && !headers.has('Content-Type')) {
        headers.set('Content-Type', 'application/json');
    }

    const token = getAccessToken();
    if (token) {
        headers.set('Authorization', `Bearer ${token}`);
    }

    const response = await fetch(url, {
        ...options,
        headers,
    });

    if (response.status === 429) {
        showGlobalAlert(
            'Límite de peticiones excedido (429 Too Many Requests). Por favor espera unos segundos antes de reintentar.',
            'warning'
        );
        throw new Error('429 Too Many Requests');
    }

    if (response.status === 401) {
        if (retryOn401 && getRefreshToken()) {
            const refreshed = await refreshAccessToken();
            if (refreshed) {
                return apiFetch(endpoint, options, false);
            }
        }
        clearSession();
        window.location.href = 'login.html';
        throw new Error('401 Unauthorized');
    }

    let data = null;
    if (response.status !== 204) {
        const text = await response.text();
        if (text) {
            try {
                data = JSON.parse(text);
            } catch {
                data = text;
            }
        }
    }

    return { ok: response.ok, status: response.status, data };
}

async function loginWithJwt(username, password) {
    const response = await fetch(`${API_BASE_URL}/api/token/`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ username, password }),
    });

    if (response.status === 429) {
        throw new Error('Límite de peticiones excedido (429 Too Many Requests). Intenta más tarde.');
    }

    const data = await response.json();
    if (!response.ok) {
        throw new Error(formatApiError(data, 'Credenciales inválidas.'));
    }

    setSession(data.access, data.refresh, username);
    return data;
}

async function registerAccount(username, email, password) {
    const response = await fetch(`${API_BASE_URL}/api/registro/`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ username, email, password }),
    });

    if (response.status === 429) {
        throw new Error('Límite de peticiones excedido (429 Too Many Requests). Intenta más tarde.');
    }

    const data = await response.json();
    if (!response.ok) {
        throw new Error(formatApiError(data, 'No se pudo completar el registro.'));
    }
    return data;
}
