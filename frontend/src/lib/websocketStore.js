// @ts-check
import { readable } from 'svelte/store';
import { browser } from '$app/environment';
import { WS_URL } from './config.js';

/** @typedef {import('./types').WebsocketMessage} WebsocketMessage */

// Le decimos al store que contendrá `WebsocketMessage` o `null`.
export const socket = readable(/** @type {WebsocketMessage | null} */ (null), (set) => {
    if (!browser) {
        // No ejecutar en el servidor (durante el Server-Side Rendering)
        return;
    }

    /** @type {WebSocket | null} */
    let ws = null;
    /** @type {ReturnType<typeof setTimeout>} */
    let reconnectTimeout;
    /** Marca de desmontaje: evita reconexiones tras cancelar la suscripción. */
    let closed = false;

    function handleOpen() {
        console.log('WebSocket connected!');
        clearTimeout(reconnectTimeout);
    }

    /** @param {MessageEvent} event */
    function handleMessage(event) {
        try {
            /** @type {WebsocketMessage} */
            const message = JSON.parse(event.data);
            set(message);
        } catch (e) {
            console.error('Error al parsear el mensaje del WebSocket:', e);
        }
    }

    function handleClose() {
        console.log('WebSocket disconnected. Reconnecting in 3 seconds...');
        removeListeners();
        ws = null;
        set(null);
        if (closed) return;
        reconnectTimeout = setTimeout(connect, 3000);
    }

    /** @param {Event} err */
    function handleError(err) {
        console.error('WebSocket error:', err);
        ws?.close(); // Usamos optional chaining por si ya es null
    }

    function removeListeners() {
        if (!ws) return;
        ws.removeEventListener('open', handleOpen);
        ws.removeEventListener('message', handleMessage);
        ws.removeEventListener('close', handleClose);
        ws.removeEventListener('error', handleError);
    }

    function connect() {
        ws = new WebSocket(WS_URL);
        ws.addEventListener('open', handleOpen);
        ws.addEventListener('message', handleMessage);
        ws.addEventListener('close', handleClose);
        ws.addEventListener('error', handleError);
    }

    connect();

    return () => {
        closed = true;
        clearTimeout(reconnectTimeout);
        removeListeners();
        ws?.close();
        ws = null;
    };
});
