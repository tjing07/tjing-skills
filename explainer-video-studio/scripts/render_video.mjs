#!/usr/bin/env node
/**
 * Step 4: Deterministic Puppeteer + Headless Chrome frame renderer piped directly into FFmpeg.
 *
 * Usage:
 *   Preview mode (renders 1 PNG per chapter into <project>/previews/ for visual QA):
 *     node render_video.mjs --project <dir> --preview [--html video.html] [--times 5,20,45]
 *
 *   Full render mode (streams 30fps JPEG frames to FFmpeg + muxes master_audio.wav):
 *     node render_video.mjs --project <dir> [--html video.html] [--out video.mp4] [--fps 30]
 */
import { createRequire } from 'node:module'
import fs from 'node:fs'
import path from 'node:path'
import { spawn, execSync } from 'node:child_process'
import { pathToFileURL } from 'node:url'

function parseArgs(argv) {
  const out = { preview: false }
  for (let i = 0; i < argv.length; i++) {
    const a = argv[i]
    if (a === '--preview') { out.preview = true; continue }
    if (a.startsWith('--') && i + 1 < argv.length && !argv[i + 1].startsWith('--')) {
      out[a.slice(2)] = argv[++i]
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
  const searchBases = [
    path.join(projectDir, 'package.json'),
    path.join(process.cwd(), 'package.json'),
    process.env.APPDATA && path.join(process.env.APPDATA, 'npm/package.json'),
  ].filter(Boolean)
  for (const base of searchBases) {
    try {
      const req = createRequire(fs.existsSync(base) ? base : path.join(path.dirname(base), 'index.js'))
      return req('puppeteer-core')
    } catch {}
    try {
      const req = createRequire(fs.existsSync(base) ? base : path.join(path.dirname(base), 'index.js'))
      return req('puppeteer')
    } catch {}
  }
  // Direct module path fallback
  const directDirs = [
    process.env.PUPPETEER_PATH,
    path.join(projectDir, 'node_modules/puppeteer-core'),
    process.env.APPDATA && path.join(process.env.APPDATA, 'npm/node_modules/puppeteer-core'),
  ].filter(Boolean)
  for (const d of directDirs) {
    if (fs.existsSync(d)) {
      const req = createRequire(path.join(d, 'package.json'))
      return req(d)
    }
  }
  // Global npm install fallback (macOS / Linux): npm root -g, NODE_PATH, Homebrew
  for (const root of globalNodeModules()) {
    for (const name of ['puppeteer-core', 'puppeteer']) {
      if (!fs.existsSync(path.join(root, name))) continue
      try {
        return createRequire(path.join(root, 'noop.js'))(name)
      } catch {}
    }
  }
  throw new Error('Could not find puppeteer-core or puppeteer. Install via: npm install -g puppeteer-core')
}

function findBrowser() {
  const candidates = [
    process.env.CHROME_PATH,
    'C:/Program Files/Google/Chrome/Application/chrome.exe',
    'C:/Program Files (x86)/Google/Chrome/Application/chrome.exe',
    'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe',
    'C:/Program Files/Microsoft/Edge/Application/msedge.exe',
    process.env.LOCALAPPDATA && path.join(process.env.LOCALAPPDATA, 'Google/Chrome/Application/chrome.exe'),
    '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
    '/usr/bin/google-chrome',
    '/usr/bin/chromium',
    '/usr/bin/chromium-browser',
  ].filter(Boolean)
  for (const c of candidates) if (fs.existsSync(c)) return c
  throw new Error('Chrome/Edge executable not found. Set CHROME_PATH env var.')
}

async function main() {
  const args = parseArgs(process.argv.slice(2))
  if (!args.project) {
    console.error('Missing --project <dir>')
    process.exit(1)
  }

  const projectDir = path.resolve(args.project)
  const tlPath = path.join(projectDir, 'timeline.json')
  const TL = JSON.parse(fs.readFileSync(tlPath, 'utf-8'))

  const W = parseInt(args.width || TL.width || 1080, 10)
  const H = parseInt(args.height || TL.height || 1920, 10)
  const FPS = parseInt(args.fps || TL.fps || 30, 10)
  const htmlFile = path.resolve(projectDir, args.html || 'video.html')

  const puppeteer = loadPuppeteer(projectDir)
  const browserPath = findBrowser()

  const browser = await puppeteer.launch({
    executablePath: browserPath,
    headless: 'new',
    args: [
      '--no-sandbox',
      '--disable-setuid-sandbox',
      '--disable-gpu-sandbox',
      '--allow-file-access-from-files',
      `--window-size=${W},${H}`,
      '--hide-scrollbars',
      '--force-device-scale-factor=1',
    ],
    defaultViewport: { width: W, height: H, deviceScaleFactor: 1 },
  })

  const page = await browser.newPage()
  await page.goto(pathToFileURL(htmlFile).href, { waitUntil: 'load' })
  // Wait for fonts AND every AI illustration (assets/*.png) to be fully decoded,
  // otherwise the first frames can capture blank <img>/<image> boxes.
  await page.evaluate(async () => {
    if (document.fonts && document.fonts.ready) await document.fonts.ready
    if (window.__READY__) await window.__READY__
    await Promise.all(
      [...document.images].map(img =>
        img.decode ? img.decode().catch(() => {}) : Promise.resolve()
      )
    )
  })

  // Render one deterministic frame at time t, making sure any image that the
  // scene created lazily is decoded before the screenshot is taken.
  const renderFrame = t => page.evaluate(async ts => {
    window.renderAt(ts)
    await Promise.all(
      [...document.images].map(img =>
        img.decode ? img.decode().catch(() => {}) : Promise.resolve()
      )
    )
  }, t)

  if (args.preview) {
    const prevDir = path.join(projectDir, 'previews')
    fs.mkdirSync(prevDir, { recursive: true })
    let shots = []
    if (args.times) {
      shots = args.times.split(',').map((s, i) => [`shot_${String(i + 1).padStart(2, '0')}`, parseFloat(s)])
    } else if (Array.isArray(TL.chapters) && TL.chapters.length > 0) {
      shots = TL.chapters.map((ch, i) => [
        `ch${String(i + 1).padStart(2, '0')}_${ch.act}`,
        ch.start + (ch.end - ch.start) * 0.68,
      ])
    } else {
      shots = [0.15, 0.35, 0.55, 0.75, 0.92].map((f, i) => [`p${i + 1}`, TL.total_duration * f])
    }

    for (const [name, t] of shots) {
      await renderFrame(t)
      const out = path.join(prevDir, `${name}.png`)
      await page.screenshot({ path: out, type: 'png' })
      console.log(`PREVIEW ${out} (t=${t.toFixed(2)}s)`)
    }
    await browser.close()
    return
  }

  const totalFrames = Math.ceil(TL.total_duration * FPS)
  const audioPath = path.join(projectDir, args.audio || 'master_audio.wav')
  const outMp4 = path.resolve(projectDir, args.out || 'output.mp4')

  console.log(`Rendering ${W}x${H} @ ${FPS}fps (${totalFrames} frames, ${TL.total_duration.toFixed(2)}s) -> ${outMp4}`)
  const ff = spawn('ffmpeg', [
    '-y', '-hide_banner', '-loglevel', 'warning',
    '-f', 'image2pipe', '-vcodec', 'mjpeg', '-framerate', String(FPS), '-i', '-',
    '-i', audioPath,
    '-c:v', 'libx264', '-profile:v', 'high', '-level', '4.1',
    '-preset', 'medium', '-crf', '18', '-pix_fmt', 'yuv420p',
    '-c:a', 'aac', '-b:a', '192k',
    '-shortest', '-movflags', '+faststart',
    outMp4,
  ], { stdio: ['pipe', 'inherit', 'inherit'] })

  const t0 = Date.now()
  for (let i = 0; i < totalFrames; i++) {
    const t = i / FPS
    await renderFrame(t)
    const buf = await page.screenshot({ type: 'jpeg', quality: 94 })
    if (!ff.stdin.write(buf)) {
      await new Promise(res => ff.stdin.once('drain', res))
    }
    if ((i + 1) % 150 === 0 || i + 1 === totalFrames) {
      const elapsed = (Date.now() - t0) / 1000
      console.log(`  frame ${i + 1}/${totalFrames} (${((i + 1) / totalFrames * 100).toFixed(0)}%) | ${elapsed.toFixed(1)}s | ${((i + 1) / elapsed).toFixed(1)} fps`)
    }
  }

  ff.stdin.end()
  await new Promise((resolve, reject) => {
    ff.on('close', code => code === 0 ? resolve() : reject(new Error(`ffmpeg exited ${code}`)))
  })
  await browser.close()

  const mb = fs.statSync(outMp4).size / (1024 * 1024)
  console.log(`DONE: ${outMp4} (${mb.toFixed(2)} MB) in ${((Date.now() - t0) / 1000).toFixed(1)}s`)
}

main().catch(err => {
  console.error(err)
  process.exit(1)
})
