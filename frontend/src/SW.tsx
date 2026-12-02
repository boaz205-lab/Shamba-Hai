// Offline shell: network first, fall back to cache. API calls are never cached.
interface Ev {
  request: Request
  waitUntil(p: Promise<unknown>): void
  respondWith(p: Promise<Response>): void
}
interface Scope {
  skipWaiting(): Promise<void>
  clients: { claim(): Promise<void> }
  location: Location
  addEventListener(type: string, handler: (e: Ev) => void): void
}

const sw = self as unknown as Scope
const CACHE = 'shamba-hai-v1'
const SHELL = ['/', '/favicon.svg', '/icon.svg', '/manifest.webmanifest']

sw.addEventListener('install', (e) => {
  e.waitUntil(caches.open(CACHE).then((c) => c.addAll(SHELL)).then(() => sw.skipWaiting()))
})

sw.addEventListener('activate', (e) => {
  e.waitUntil(
    caches
      .keys()
      .then((keys) => Promise.all(keys.filter((k) => k !== CACHE).map((k) => caches.delete(k))))
      .then(() => sw.clients.claim()),
  )
})

sw.addEventListener('fetch', (e) => {
  const { request } = e
  const url = new URL(request.url)
  if (request.method !== 'GET' || url.origin !== sw.location.origin) return
  if (/^\/(ask|health|api)(\/|$)/.test(url.pathname)) return
  e.respondWith(
    fetch(request)
      .then((res) => {
        const copy = res.clone()
        void caches.open(CACHE).then((c) => c.put(request, copy))
        return res
      })
      .catch(async () => (await caches.match(request)) ?? (await caches.match('/')) ?? Response.error()),
  )
})
