let token = '';
let user = null;
let renewing = null;
export const principal = () => user;
export function setSession(access, u) { token = access; user = u; }
export function clearSession() { token = ''; user = null; cache.clear(); }
export async function renew() {
    if (renewing)
        return renewing;
    renewing = (async () => { try {
        const r = await fetch('/api/v1/auth/refresh', { method: 'POST', credentials: 'include', headers: { 'X-Requested-With': 'ActionLoop' } });
        if (!r.ok)
            return false;
        const p = await r.json();
        setSession(p.access_token, p.user);
        return true;
    }
    catch {
        return false;
    }
    finally {
        renewing = null;
    } })();
    return renewing;
}
export class APIError extends Error {
    status;
    constructor(message, status) {
        super(message);
        this.status = status;
    }
}
export async function api(path, options = {}, retried = false) {
    const headers = { 'X-Requested-With': 'ActionLoop', ...(options.headers ?? {}) };
    if (token)
        headers.Authorization = 'Bearer ' + token;
    if (options.body && !(options.body instanceof FormData))
        headers['Content-Type'] = 'application/json';
    const r = await fetch('/api/v1' + path, { ...options, headers, credentials: 'include' });
    if (r.status === 401 && !retried && (path === '/auth/logout' || !path.startsWith('/auth/')) && await renew())
        return api(path, options, true);
    if (!r.ok) {
        let detail;
        try {
            detail = (await r.json()).detail;
        }
        catch {
            detail = 'Request failed.';
        }
        const message = typeof detail === 'string' ? detail : Array.isArray(detail) ? detail.map((d) => d.msg ?? String(d)).join('; ') : JSON.stringify(detail);
        throw new APIError(message, r.status);
    }
    if (r.status === 204)
        return undefined;
    return r.json();
}
export const post = (path, body) => api(path, { method: 'POST', body: body === undefined ? undefined : JSON.stringify(body) });
export async function download(path, name) {
    const r = await fetch('/api/v1' + path, { headers: { Authorization: 'Bearer ' + token }, credentials: 'include' });
    if (!r.ok)
        throw new APIError('Export failed. Refresh your session and retry.', r.status);
    const url = URL.createObjectURL(await r.blob());
    const a = document.createElement('a');
    a.href = url;
    a.download = name;
    a.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
}
const cache = new Map();
export function useQuery(path, refreshTick = 0, refreshInterval = 0) {
    const [version, setVersion] = React.useState(0);
    const key = (user?.id ?? 'public') + '|' + path;
    const [state, setState] = React.useState({ key, data: null, loading: !!path, error: null });
    React.useEffect(() => {
        if (!path) {
            setState({ key, data: null, loading: false, error: null });
            return;
        }
        const c = new AbortController();
        let live = true;
        let pending = false;
        const hit = cache.get(key);
        setState({ key, data: hit?.data ?? null, loading: true, error: null });
        async function load(background = false) {
            if (pending || !live)
                return;
            pending = true;
            try {
                const data = await api(path, { signal: c.signal, cache: refreshInterval ? 'no-store' : undefined });
                if (live) {
                    cache.set(key, { data, time: Date.now() });
                    setState({ key, data, loading: false, error: null });
                }
            }
            catch (e) {
                if (live && e.name !== 'AbortError') {
                    const accessLost = e instanceof APIError && [401, 403, 404].includes(e.status);
                    if (accessLost)
                        cache.delete(key);
                    if (!background || accessLost)
                        setState({ key, data: null, loading: false, error: e.message });
                }
            }
            finally {
                pending = false;
            }
        }
        void load();
        const updateVisible = () => { if (!document.hidden)
            void load(true); };
        const timer = refreshInterval ? window.setInterval(updateVisible, refreshInterval) : null;
        if (refreshInterval)
            document.addEventListener('visibilitychange', updateVisible);
        return () => {
            live = false;
            c.abort();
            if (timer !== null)
                window.clearInterval(timer);
            if (refreshInterval)
                document.removeEventListener('visibilitychange', updateVisible);
        };
    }, [path, key, refreshTick, version, refreshInterval]);
    return { ...(state.key === key ? state : { data: null, loading: !!path, error: null }), reload: () => setVersion(v => v + 1) };
}
//# sourceMappingURL=api.js.map