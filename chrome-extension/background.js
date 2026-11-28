// Credits Tray extension. For each "browser" service the app lists, and only for sites the user allowed in the
// popup, it calls that service's own balance endpoint with the browser's signed-in session (read-only) and posts
// the reply to the Credits Tray app on this PC. Nothing is sent anywhere else.
const APP = 'http://127.0.0.1:47811'
const HDR = { 'x-credits-tray': '1' }

async function services() {
  const res = await fetch(`${APP}/browser-specs`, { headers: HDR })
  return (await res.json()).services || []
}

function origin(url) {
  return new URL(url).origin + '/*'
}

async function readOne(s) {
  let payload
  try {
    const res = await fetch(s.url, {
      method: s.method || 'GET',
      credentials: 'include',
      headers: { accept: 'application/json', ...(s.body ? { 'content-type': 'application/json' } : {}) },
      body: s.body || undefined,
    })
    if (res.status === 401 || res.status === 403) payload = { status: 'signed_out', detail: `HTTP ${res.status}` }
    else if (!res.ok) payload = { status: 'error', detail: `HTTP ${res.status}` }
    else payload = { status: 'ok', data: await res.json() }
  } catch (e) {
    payload = { status: 'error', detail: String(e).slice(0, 200) }
  }
  await fetch(`${APP}/reading/${encodeURIComponent(s.id)}`, {
    method: 'POST',
    headers: { ...HDR, 'content-type': 'application/json' },
    body: JSON.stringify(payload),
  })
}

async function readAll() {
  let list
  try {
    list = await services()
  } catch {
    return // the app is not running right now
  }
  for (const s of list) {
    if (await chrome.permissions.contains({ origins: [origin(s.url)] })) await readOne(s).catch(() => {})
  }
}

function schedule() {
  chrome.alarms.create('read', { periodInMinutes: 15 })
  readAll()
}
chrome.runtime.onInstalled.addListener(schedule)
chrome.runtime.onStartup.addListener(schedule)
chrome.alarms.onAlarm.addListener(a => a.name === 'read' && readAll())
chrome.permissions.onAdded.addListener(() => readAll())
chrome.runtime.onMessage.addListener((m, _s, reply) => {
  if (m === 'read-now') readAll().then(() => reply(true))
  return true
})
