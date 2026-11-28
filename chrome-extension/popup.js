const APP = 'http://127.0.0.1:47811'
const list = document.getElementById('list')

function row(text) {
  const li = document.createElement('li')
  li.className = 'empty'
  li.textContent = text
  return li
}

async function draw() {
  let services
  try {
    const res = await fetch(`${APP}/browser-specs`, { headers: { 'x-credits-tray': '1' } })
    services = (await res.json()).services || []
  } catch {
    list.replaceChildren(row('The Credits Tray app is not running on this PC.'))
    return
  }
  if (!services.length) {
    list.replaceChildren(row('No service in Credits Tray needs the browser.'))
    return
  }
  const items = []
  for (const s of services) {
    const origin = new URL(s.url).origin + '/*'
    const li = document.createElement('li')
    const name = document.createElement('span')
    name.textContent = s.name
    li.append(name)
    if (await chrome.permissions.contains({ origins: [origin] })) {
      const ok = document.createElement('span')
      ok.className = 'ok'
      ok.textContent = 'Allowed'
      li.append(ok)
    } else {
      const b = document.createElement('button')
      b.textContent = `Allow ${new URL(s.url).hostname}`
      b.onclick = async () => {
        if (await chrome.permissions.request({ origins: [origin] })) {
          chrome.runtime.sendMessage('read-now')
          draw()
        }
      }
      li.append(b)
    }
    items.push(li)
  }
  list.replaceChildren(...items)
}
draw()
