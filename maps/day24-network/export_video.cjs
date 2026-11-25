const { spawn } = require('node:child_process');
const { once } = require('node:events');
const path = require('node:path');
const { chromium } = require('playwright');
const { useVerifiedCache } = require('./capture_source.cjs');

const VIDEO_SECONDS = 15;

function socialEdit({ duration, closing, checkpoints }) {
  const highlights = checkpoints.filter((event) => event.special).map((event) => ({
    start: event.birth - .16, end: event.arrival + .98, length: event.period === 5 ? .55 : .84,
  }));
  const fixed = [...highlights, { start: closing + .42, end: duration, length: 2.85 }];
  const normalLength = duration - fixed.reduce((sum, part) => sum + part.end - part.start, 0);
  const normalBudget = VIDEO_SECONDS - fixed.reduce((sum, part) => sum + part.length, 0);
  const segments = [];
  let cursor = 0;
  for (const part of fixed) {
    segments.push({ start: cursor, end: part.start, length: (part.start - cursor) * normalBudget / normalLength });
    segments.push(part);
    cursor = part.end;
  }
  return (videoTime) => {
    for (const part of segments) {
      if (videoTime < part.length) return part.start + videoTime / part.length * (part.end - part.start);
      videoTime -= part.length;
    }
    return duration;
  };
}

async function main() {
  const url = new URL(process.argv[2] || 'http://127.0.0.1:8024/map.html');
  const output = process.argv[3] || path.join(__dirname, 'the-geometry-of-glory.mp4');
  url.searchParams.set('capture', '');
  const width = Number(process.env.DAY24_WIDTH || 1920);
  const height = Number(process.env.DAY24_HEIGHT || 1080);
  const fps = Number(process.env.DAY24_FPS || 30);
  const browser = await chromium.launch({
    executablePath: process.env.DAY24_CHROME,
    args: ['--use-angle=swiftshader', '--enable-unsafe-swiftshader'],
  });
  let encoder;
  try {
    const page = await browser.newPage({ viewport: { width, height }, deviceScaleFactor: 1 });
    page.on('console', (entry) => {
      if (entry.type() === 'error') console.error(entry.text());
    });
    await page.addInitScript((pixels) => {
      document.addEventListener('DOMContentLoaded', () => {
        document.documentElement.style.setProperty('--capture-height', `${pixels}px`);
      });
    }, height);
    await useVerifiedCache(page);
    await page.goto(url.href);
    await page.locator('html[data-poster="ready"]').waitFor({ timeout: 30000 });
    const capture = await page.evaluate(() => {
      const { duration, closing, checkpoints } = window.day24Capture;
      return { duration, closing, checkpoints };
    });
    const sourceTime = socialEdit(capture);
    const count = VIDEO_SECONDS * fps;
    const arguments_ = [
      '-v', 'error', '-y', '-f', 'image2pipe', '-framerate', String(fps), '-vcodec', 'mjpeg',
      '-i', 'pipe:0', '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '17',
      '-pix_fmt', 'yuv420p', '-movflags', '+faststart', output,
    ];
    encoder = spawn('ffmpeg', arguments_, { stdio: ['pipe', 'ignore', 'inherit'] });
    encoder.stdin.on('error', () => {});
    const finished = once(encoder, 'close');
    for (let frame = 0; frame < count; frame++) {
      await page.evaluate((time) => window.day24Capture.draw(time), sourceTime(frame / fps));
      const screenshot = await page.screenshot({ type: 'jpeg', quality: 93 });
      if (!encoder.stdin.write(screenshot)) {
        await Promise.race([once(encoder.stdin, 'drain'), finished.then(() => {
          throw new Error('FFmpeg exited before all frames were written');
        })]);
      }
      if (frame % (fps * 10) === 0) console.log(`Captured ${frame}/${count} frames`);
    }
    encoder.stdin.end();
    const [status] = await finished;
    if (status !== 0) throw new Error(`FFmpeg exited with status ${status}`);
    console.log(`Wrote ${width} × ${height} at ${fps} fps to ${output}`);
  } finally {
    encoder?.kill();
    await browser.close();
  }
}

main().catch((error) => { console.error(error); process.exitCode = 1; });
