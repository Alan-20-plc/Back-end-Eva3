/**
 * BuildCorp Enterprise / ConstructRental - Cliente API REST Centralizado (JWT)
 * Lee API_URL y MEDIA_URL desde js/config.js.
 */
const _API_URL = typeof API_URL !== "undefined" ? API_URL : "https://o7ri7rmojl.execute-api.us-east-1.amazonaws.com/api";
const _MEDIA_URL = typeof MEDIA_URL !== "undefined" ? MEDIA_URL : "https://o7ri7rmojl.execute-api.us-east-1.amazonaws.com";
const MEDIA_BASE_URL = _MEDIA_URL;
const API_BASE_URL = _API_URL;"http://54.146.227.160:8000";

const STORAGE_KEYS = {
    ACCESS: 'buildcorp_access_token',
    REFRESH: 'buildcorp_refresh_token',
    USER: 'buildcorp_username',
    IS_STAFF: 'buildcorp_is_staff',
    CART: 'buildcorp_cart_items',
};

function getAccessToken() {
    return localStorage.getItem(STORAGE_KEYS.ACCESS);
}

function getRefreshToken() {
    return localStorage.getItem(STORAGE_KEYS.REFRESH);
}

function setSession(access, refresh, username, isStaff = null) {
    if (access) localStorage.setItem(STORAGE_KEYS.ACCESS, access);
    if (refresh) localStorage.setItem(STORAGE_KEYS.REFRESH, refresh);
    if (username) localStorage.setItem(STORAGE_KEYS.USER, username);
    if (isStaff !== null) localStorage.setItem(STORAGE_KEYS.IS_STAFF, String(Boolean(isStaff)));
}

function clearSession() {
    localStorage.removeItem(STORAGE_KEYS.ACCESS);
    localStorage.removeItem(STORAGE_KEYS.REFRESH);
    localStorage.removeItem(STORAGE_KEYS.USER);
    localStorage.removeItem(STORAGE_KEYS.IS_STAFF);
}

function getCurrentUsername() {
    return localStorage.getItem(STORAGE_KEYS.USER) || 'USUARIO';
}

function isUserStaff() {
    return localStorage.getItem(STORAGE_KEYS.IS_STAFF) === 'true';
}

function requireAuth() {
    if (!getAccessToken()) {
        window.location.href = '/login';
        return false;
    }
    const userBadge = document.getElementById('currentUserLabel');
    if (userBadge) {
        userBadge.textContent = getCurrentUsername().toUpperCase();
    }
    updateCartBadge();
    return true;
}

function logout() {
    clearSession();
    window.location.href = '/login';
}

function formatCLP(amount) {
    const num = Number(amount) || 0;
    return '$' + num.toLocaleString('es-CL');
}

function resolveMediaUrl(imagenPath) {
    if (!imagenPath) return '';
    if (imagenPath.startsWith('http://') || imagenPath.startsWith('https://')) {
        try {
            const parsed = new URL(imagenPath);
            if (parsed.pathname.startsWith('/media/')) {
                return `${MEDIA_BASE_URL}${parsed.pathname}`;
            }
        } catch {
            return imagenPath;
        }
        return imagenPath;
    }
    const cleanPath = imagenPath.startsWith('/') ? imagenPath : `/${imagenPath}`;
    return `${MEDIA_BASE_URL}${cleanPath}`;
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
        const resp = await fetch(`${_API_URL}/token/refresh/`, {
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
    let url = endpoint;
    if (!endpoint.startsWith('http')) {
        if (endpoint.startsWith('/api/')) {
            url = `${_MEDIA_URL}${endpoint}`;
        } else if (endpoint.startsWith('/')) {
            url = `${_API_URL}${endpoint}`;
        } else {
            url = `${_API_URL}/${endpoint}`;
        }
    }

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
        window.location.href = '/login';
        throw new Error('401 Unauthorized');
    }

    let data = null;
    if (response.status !== 204) {
        let text = await response.text();
        if (text) {
            try {
                text = text.replace(/https?:\/\/[^"'\s]+\/media\//g, `${MEDIA_BASE_URL}/media/`);
                data = JSON.parse(text);
            } catch {
                data = text;
            }
        }
    }

    return { ok: response.ok, status: response.status, data };
}

async function loginWithJwt(username, password) {
    const response = await fetch(`${_API_URL}/token/`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ username, password }),
    });

    if (response.status === 429) {
        throw new Error('Límite de peticiones excedido (429 Too Many Requests). Intenta más tarde.');
    }

    const data = await response.json();
    if (!response.ok) {
        throw new Error(formatApiError(data, 'Usuario o contraseña incorrectos.'));
    }

    setSession(data.access, data.refresh, data.username || username, data.is_staff);
    return data;
}

async function registerAccount(username, email, password) {
    const response = await fetch(`${_API_URL}/registro/`, {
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

/* =========================================================
 * CARRO DE ARRIENDO (localStorage)
 * ========================================================= */
function getTodayISO(offsetDays = 0) {
    const d = new Date();
    d.setDate(d.getDate() + offsetDays);
    return d.toISOString().split('T')[0];
}

function getCart() {
    try {
        return JSON.parse(localStorage.getItem(STORAGE_KEYS.CART)) || [];
    } catch {
        return [];
    }
}

function saveCart(items) {
    localStorage.setItem(STORAGE_KEYS.CART, JSON.stringify(items));
    updateCartBadge();
}

function addToCart(maquina, fechaInicio = null, fechaFin = null) {
    if (!maquina || maquina.estado !== 'DISPONIBLE') {
        showGlobalAlert('Esta maquinaria no está disponible para arriendo en este momento.', 'warning');
        return false;
    }
    const cart = getCart();
    if (cart.some(item => item.id === maquina.id)) {
        showGlobalAlert(`"${maquina.nombre}" ya se encuentra en tu carro de arriendo.`, 'info');
        return false;
    }
    cart.push({
        id: maquina.id,
        codigo_inventario: maquina.codigo_inventario,
        nombre: maquina.nombre,
        marca: maquina.marca,
        precio_diario: Number(maquina.precio_diario) || 0,
        imagen: maquina.imagen || '',
        fecha_inicio: fechaInicio || getTodayISO(0),
        fecha_fin: fechaFin || getTodayISO(1),
    });
    saveCart(cart);
    showGlobalAlert(`"${maquina.nombre}" agregada al carro de arriendo.`, 'success');
    return true;
}

function removeFromCart(maquinaId) {
    const cart = getCart().filter(item => item.id !== Number(maquinaId));
    saveCart(cart);
}

function clearCart() {
    saveCart([]);
}

function updateCartBadge() {
    const badge = document.getElementById('cartCountBadge');
    if (!badge) return;
    const count = getCart().length;
    badge.textContent = count;
    badge.classList.toggle('d-none', count === 0);
}
