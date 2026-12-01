/**
 * Componente reutilizable de firma manuscrita HTML5 <canvas>.
 * Soporta eventos de mouse y pantalla táctil.
 */
function initSignaturePad(canvasId, clearBtnId) {
    const canvas = document.getElementById(canvasId);
    if (!canvas) return null;

    const ctx = canvas.getContext('2d');
    let drawing = false;
    let hasDrawn = false;

    ctx.strokeStyle = '#0b1b2a';
    ctx.lineWidth = 2.5;
    ctx.lineCap = 'round';
    ctx.lineJoin = 'round';

    function getPos(e) {
        const rect = canvas.getBoundingClientRect();
        const scaleX = canvas.width / rect.width;
        const scaleY = canvas.height / rect.height;
        const clientX = e.touches ? e.touches[0].clientX : e.clientX;
        const clientY = e.touches ? e.touches[0].clientY : e.clientY;
        return {
            x: (clientX - rect.left) * scaleX,
            y: (clientY - rect.top) * scaleY,
        };
    }

    function startDraw(e) {
        if (e.cancelable) e.preventDefault();
        drawing = true;
        const pos = getPos(e);
        ctx.beginPath();
        ctx.moveTo(pos.x, pos.y);
    }

    function moveDraw(e) {
        if (!drawing) return;
        if (e.cancelable) e.preventDefault();
        const pos = getPos(e);
        ctx.lineTo(pos.x, pos.y);
        ctx.stroke();
        hasDrawn = true;
    }

    function endDraw() {
        if (!drawing) return;
        drawing = false;
        ctx.closePath();
    }

    canvas.addEventListener('mousedown', startDraw);
    canvas.addEventListener('mousemove', moveDraw);
    canvas.addEventListener('mouseup', endDraw);
    canvas.addEventListener('mouseleave', endDraw);

    canvas.addEventListener('touchstart', startDraw, { passive: false });
    canvas.addEventListener('touchmove', moveDraw, { passive: false });
    canvas.addEventListener('touchend', endDraw);

    const api = {
        clear() {
            ctx.clearRect(0, 0, canvas.width, canvas.height);
            hasDrawn = false;
        },
        isEmpty() {
            return !hasDrawn;
        },
        toDataURL() {
            return canvas.toDataURL('image/png');
        },
    };

    if (clearBtnId) {
        const btn = document.getElementById(clearBtnId);
        if (btn) {
            btn.addEventListener('click', () => api.clear());
        }
    }

    return api;
}
