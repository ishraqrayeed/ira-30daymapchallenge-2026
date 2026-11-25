const { createHash } = require('node:crypto');
const { readFile } = require('node:fs/promises');
const path = require('node:path');

async function useVerifiedCache(page) {
  const report = require('./data/validation.json');
  const file = `events/${report.match.match_id}.json`;
  const cache = path.resolve(__dirname, '../../data/raw/day24-network', report.revision, file);
  let bytes;
  try {
    bytes = await readFile(cache);
  } catch (error) {
    if (error.code === 'ENOENT') return; // The page can read the pinned upstream source.
    throw error;
  }
  if (createHash('sha256').update(bytes).digest('hex') !== report.raw_sha256[file]) {
    throw new Error('Cached StatsBomb file differs from the validated snapshot. Run prepare_data.py --refresh.');
  }
  const url = `https://raw.githubusercontent.com/hudl/open-data/${report.revision}/data/${file}`;
  await page.route(url, (route) => route.fulfill({
    contentType: 'application/json', headers: { 'access-control-allow-origin': '*' }, body: bytes,
  }));
}

module.exports = { useVerifiedCache };
