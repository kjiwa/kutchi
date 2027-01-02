// The share card and the touch icon, drawn from a served fixture build into site/.
// usage: draw.mjs <directory holding node_modules/playwright> <url>
import { createRequire } from 'node:module';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

const SITE = dirname(fileURLToPath(import.meta.url));
const PICTURES = [
  { file: 'card.png', path: '/fixture/card/', width: 600, height: 315, scale: 2 },
  { file: 'icon.png', path: '/favicon.svg', width: 192, height: 192, scale: 1 },
];

async function draw(browser, url, { file, path, width, height, scale }) {
  const page = await browser.newPage({ viewport: { width, height }, deviceScaleFactor: scale, colorScheme: 'light' });
  const address = new URL(path, url).href;
  const answer = await page.goto(address, { waitUntil: 'networkidle' });
  if (!answer.ok()) {
    throw new Error(`${address} answered ${answer.status()}; build it with make fixture`);
  }
  await page.evaluate(() => document.fonts.ready.then(() => true));
  await page.screenshot({ path: join(SITE, file) });
  await page.close();
}

async function main([root, url]) {
  if (!root || !url) {
    console.error('usage: draw.mjs <directory holding node_modules/playwright> <url>');
    process.exit(2);
  }
  const { chromium } = createRequire(join(resolve(root), 'package.json'))('playwright');
  const browser = await chromium.launch();
  try {
    for (const picture of PICTURES) {
      await draw(browser, url, picture);
      console.log(picture.file);
    }
  } finally {
    await browser.close();
  }
}

await main(process.argv.slice(2));
