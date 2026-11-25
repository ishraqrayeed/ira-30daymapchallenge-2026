const { chromium } = require('playwright');
const { copyFile, mkdir, readFile, rename, unlink } = require('node:fs/promises');
const { spawn } = require('node:child_process');
const { once } = require('node:events');
const path = require('node:path');

const output = process.env.DAY25_EXPORT_DIR || path.resolve(__dirname, '../output');
const preview = new URL(process.env.DAY25_PREVIEW || 'http://127.0.0.1:8025/index.html');
preview.searchParams.set('capture','');

async function open(browser, viewport, deviceScaleFactor = 1) {
  const page = await browser.newPage({viewport,deviceScaleFactor});
  const failures = [];
  page.on('pageerror', error => failures.push(error.message));
  page.on('response', response => { if (!response.ok()) failures.push(response.url()); });
  await page.goto(preview.href);
  await page.waitForFunction(() => document.documentElement.dataset.ready === 'true'
    || !document.querySelector('#error').hidden, null, {timeout:90000,polling:100});
  const pageError = await page.locator('#error').textContent();
  if (pageError) failures.push(pageError);
  if (failures.length) throw new Error(failures.join('\n'));
  return page;
}

async function posters(browser) {
  const landscape = await open(browser,{width:1440,height:810},3);
  const main = path.join(output,'weasley-clock-poster.png');
  await landscape.screenshot({path:main});
  await copyFile(main,path.join(output,'weasley-clock-linkedin.png'));
  const encoded = (await readFile(main)).toString('base64');
  await landscape.setContent(`<title>How Did the Weasley Clock Work?</title>
    <style>@page{size:16in 9in;margin:0} body{margin:0}
    img{display:block;width:16in;height:9in}</style>
    <img alt="The Weasley clock and a map of magical whereabouts during the dragon incident at 13:51 GMT"
      src="data:image/png;base64,${encoded}">`);
  await landscape.locator('img').evaluate(image => image.decode());
  await landscape.pdf({path:path.join(output,'weasley-clock-poster.pdf'),preferCSSPageSize:true,printBackground:true});
  await landscape.close();
}

async function videos(browser) {
  const fps = 30;
  // Keep the desktop layout while sampling each frame at native UHD density.
  const page = await open(browser,{width:1440,height:810},8/3);
  const clips = await page.evaluate(() => window.weasley.meta.video_clips);
  let accumulated = 0;
  const frames = clips.flatMap(([duration, start, end]) => {
    const before = Math.round(accumulated*fps);
    accumulated += duration;
    const count = Math.round(accumulated*fps)-before;
    return Array.from({length:count}, (_,index) => start+(end-start)*index/count);
  });
  const main = path.join(output,'weasley-clock-animation.mp4');
  const unfinished = path.join(output,`.weasley-clock-animation.${process.pid}.tmp.mp4`);
  const ffmpeg = spawn('ffmpeg', ['-hide_banner','-loglevel','error','-y',
    '-f','image2pipe','-framerate',String(fps),'-vcodec','mjpeg','-i','-',
    '-c:v','libx264','-preset','fast','-crf','14','-pix_fmt','yuv420p',
    '-movflags','+faststart',unfinished], {stdio:['pipe','inherit','inherit']});
  const completed = once(ffmpeg,'close');
  try {
    async function capture(time) {
      await page.evaluate(time => {
        window.weasley.render(time);
        const footer = document.querySelector('.reading').getBoundingClientRect();
        if (innerWidth !== 1440 || innerHeight !== 810 || footer.bottom > innerHeight) {
          throw new Error('Chrome changed the capture viewport.');
        }
      },time);
      return page.screenshot({type:'jpeg',quality:98,scale:'device',timeout:90000});
    }
    let previousTime, previousImage;
    for (const [frame,time] of frames.entries()) {
      if (time !== previousTime) previousImage = await capture(time);
      if (!ffmpeg.stdin.write(previousImage)) await once(ffmpeg.stdin,'drain');
      previousTime = time;
      if (frame % 150 === 0) console.log(`Encoded through frame ${frame} of ${frames.length}`);
    }
    ffmpeg.stdin.end();
    if ((await completed)[0] !== 0) throw new Error('Video encoding failed.');
    await rename(unfinished, main);
  } finally {
    await page.close();
    if (!ffmpeg.killed && ffmpeg.exitCode === null) ffmpeg.kill();
    await unlink(unfinished).catch(() => {});
  }
  await copyFile(main,path.join(output,'weasley-clock-linkedin.mp4'));
}

(async () => {
  await mkdir(output, {recursive:true});
  const browser = await chromium.launch({executablePath:process.env.DAY25_CHROME,
    args:['--use-angle=swiftshader','--enable-unsafe-swiftshader']});
  try {
    if (process.argv.includes('--posters')) await posters(browser);
    if (process.argv.includes('--videos')) await videos(browser);
  } finally {
    await browser.close();
  }
})().catch(error => { console.error(error); process.exitCode=1; });
