#!/usr/bin/env node
/**
 * Render a 3:4 cover page (cover.html) to PNG with headless Chrome.
 *
 * Usage:
 *   node render_cover.mjs --project <dir> [--html cover.html] [--out cover_3x4.png]
 *                         [--width 1242] [--height 1656]
 *
 * Default size is 1242x1656 (exactly 3:4 — the common 小红书 / 抖音 cover size).
 * cover.html must be a static page (no renderAt clock): build it once at load,
 * with every <image>/<img> created at load time so this script can wait for decoding.
 */
import { createRequire } from 'node:module'
import fs from 'node:fs'
import path from 'node:path'
import { execSync } from 'node:child_process'
import { pathToFileURL } from 'node:url'

function parseArgs(argv) {
  const out = {}
  for (let i = 0; i < argv.length; i++) {
    if (argv[i].startsWith('--') && i + 1 < argv.length && !argv[i + 1].startsWith('--')) {
      out[argv[i].slice(2)] = argv[++i]
    }
  }
  return out
}

function globalNodeModules() {
  const dirs = []
  try {
    const out = execSync('npm root -g', { encoding: 'utf8', stdio: ['ignore', 'pipe', 'ignore'] }).trim()
    if (out) dirs.push(out)
  } catch {}
  dirs.push('/opt/homebrew/lib/node_modules', '/usr/local/lib/node_modules')
  for (const p of (process.env.NODE_PATH || '').split(path.delimiter)) if (p) dirs.push(p)
  return [...new Set(dirs)].filter(d => fs.existsSync(d))
}

function loadPuppeteer(projectDir) {
  const bases = [path.join(projectDir, 'package.json'), path.join(process.cwd(), 'package.json')].filter(Boolean)
  for (const base of bases) {
    try { return createRequire(fs.existsSync(base) ? base : path.join(path.dirname(base), 'index.js'))('puppeteer-core') } catch {}
    try { return createRequire(fs.existsSync(base) ? base : path.join(path.dirname(base), 'index.js'))('puppeteer') } catch {}
  }
  const dirs = [process.env.PUPPETEER_PATH, path.join(projectDir, 'node_modules/puppeteer-core'), ...globalNodeModules().flatMap(r => [path.join(r, 'puppeteer-core'), path.join(r, 'puppeteer')])].filter(Boolean)
  for (const d of dirs) {
    if (!fs.existsSync(d)) continue
    try { return createRequire(path.join(d, 'package.json'))(d) } catch {}
  }
  throw new Error('Could not find puppeteer-core or puppeteer. Install via: npm install -g puppeteer-core')
}

function findBrowser() {
  const candidates = [
    process.env.CHROME_PATH,
    'C:/Program Files/Google/Chrome/Application/chrome.exe',
    'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe',
    '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
    '/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge',
    '/usr/bin/google-chrome', '/usr/bin/chromium', '/usr/bin/chromium-browser',
  ].filter(Boolean)
  for (const c of candidates) if (fs.existsSync(c)) return c
  throw new Error('Chrome/Edge executable not found. Set CHROME_PATH env var.')
}

async function main() {
  const args = parseArgs(process.argv.slice(2))
  const projectDir = path.resolve(args.project || '.')
  const W = parseInt(args.width || 1242, 10)
  const H = parseInt(args.height || 1656, 10)
  const htmlFile = path.resolve(projectDir, args.html || 'cover.html')
  const outFile = path.resolve(projectDir, args.out || 'cover_3x4.png')
  if (!fs.existsSync(htmlFile)) throw new Error(`cover page not found: ${htmlFile}`)

  const browser = await loadPuppeteer(projectDir).launch({
    executablePath: findBrowser(),
    headless: 'new',
    args: ['--no-sandbox', '--disable-setuid-sandbox', '--allow-file-access-from-files', `--window-size=${W},${H}`, '--hide-scrollbars', '--force-device-scale-factor=1'],
    defaultViewport: { width: W, height: H, deviceScaleFactor: 1 },
  })

  const page = await browser.newPage()
  page.on('pageerror', e => console.error('PAGEERROR', e.message))
  await page.goto(pathToFileURL(htmlFile).href, { waitUntil: 'load' })
  await page.evaluate(async () => {
    if (document.fonts && document.fonts.ready) await document.fonts.ready
    if (window.__READY__) await window.__READY__
    await Promise.all([...document.images].map(img => (img.decode ? img.decode().catch(() => {}) : Promise.resolve())))
    // SVG <image> elements do not appear in document.images — give them a bounded wait too.
    await Promise.all([...document.querySelectorAll('image')].map(im => new Promise(res => {
      let done = false
      const finish = () => { if (!done) { done = true; res() } }
      im.addEventListener('load', finish)
      im.addEventListener('error', finish)
      setTimeout(finish, 3000)
    })))
  })

  await page.screenshot({ path: outFile, type: 'png' })
  await browser.close()
  const kb = fs.statSync(outFile).size / 1024
  console.log(`COVER ${outFile} (${W}x${H}, ${kb.toFixed(0)} KB)`)
}

main().catch(err => {
  console.error(err)
  process.exit(1)
})
