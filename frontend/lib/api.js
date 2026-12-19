import { auth } from './firebase';

const API_BASE_URL = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:7860';

// Until the backend is updated it still asks for its old shared key on a few
// routes. This goes away with it: the updated backend checks the sign-in instead.
let oldBackend = false;
export const backendIsOld = (value) => { oldBackend = value; };

const send = async (endpoint, options, freshToken) => {
    const headers = new Headers(options.headers || {});
    if (oldBackend) {
        headers.set('X-API-Key', process.env.NEXT_PUBLIC_API_KEY || 'attendx-secret-key-change-me');
    }
    const user = auth.currentUser;
    if (user) {
        headers.set('Authorization', `Bearer ${await user.getIdToken(freshToken)}`);
    }
    return fetch(`${API_BASE_URL}${endpoint}`, { ...options, headers });
};

/**
 * Calls the backend as the signed-in user. The backend checks the sign-in on
 * every request, so all calls to it go through here.
 */
export const apiFetch = async (endpoint, options = {}) => {
    const answer = await send(endpoint, options, false);
    // A sign-in older than an hour is renewed once, then the call is repeated.
    if (answer.status === 401 && auth.currentUser) {
        return send(endpoint, options, true);
    }
    return answer;
};

export const authenticatedFetch = apiFetch;

/** What the backend said went wrong, in its own words when it gave any. */
export const reasonOf = async (answer, fallback = 'Something went wrong') => {
    try {
        const body = await answer.clone().json();
        return typeof body?.detail === 'string' ? body.detail : fallback;
    } catch {
        return fallback;
    }
};

export default API_BASE_URL;
