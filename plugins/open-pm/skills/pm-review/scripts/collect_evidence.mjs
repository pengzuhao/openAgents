#!/usr/bin/env node
/**
 * open-pm v0.3.0 — Shared Cold Evidence Collector for Dual-Seat /pm-review
 *
 * Launches Chromium ONCE to collect baseline desktop (1280x800) & mobile (390x844)
 * screenshots plus machine-verifiable DOM/console/network/SW/overflow facts into
 * `<out>/evidence.json`, so Seat-1 and Seat-2 share one evidence bundle instead of
 * writing redundant Playwright probes from scratch.
 *
 * Zero extra dependencies: resolves `@playwright/test` or `playwright` from
 * `--playwright`, `--repo`, or current working directory.
 *
 * Usage:
 *   node collect_evidence.mjs --url http://127.0.0.1:4173/ --out <dir> \
 *     [--repo <targetRepoDir>] [--playwright <modulePath>] \
 *     [--dark-selector <cssSelector>] [--timeout-ms 15000]
 */

import fs from 'node:fs';
import path from 'node:path';
import { createRequire } from 'node:module';
import { pathToFileURL } from 'node:url';

function parseArgs(argv) {
  const args = {
    url: '',
    out: '',
    repo: process.cwd(),
    playwright: '',
    darkSelector: '',
    timeoutMs: 15_000,
  };
  for (let i = 0; i < argv.length; i += 1) {
    const key = argv[i];
    const next = argv[i + 1];
    if (key === '--url' && next) {
      args.url = next;
      i += 1;
    } else if (key === '--out' && next) {
      args.out = next;
      i += 1;
    } else if (key === '--repo' && next) {
      args.repo = path.resolve(next);
      i += 1;
    } else if (key === '--playwright' && next) {
      args.playwright = next;
      i += 1;
    } else if (key === '--dark-selector' && next) {
      args.darkSelector = next;
      i += 1;
    } else if (key === '--timeout-ms' && next) {
      const n = Number(next);
      if (Number.isFinite(n) && n > 0) args.timeoutMs = n;
      i += 1;
    } else if (key === '-h' || key === '--help') {
      console.log(
        'Usage: node collect_evidence.mjs --url <url> --out <dir> [--repo <dir>] [--playwright <path>] [--dark-selector <sel>] [--timeout-ms <ms>]',
      );
      process.exit(0);
    }
  }
  if (!args.url || !args.out) {
    console.error(
      JSON.stringify({
        ok: false,
        error: 'MISSING_ARGS',
        message: 'Both --url and --out are required.',
      }),
    );
    process.exit(2);
  }
  args.out = path.resolve(args.out);
  return args;
}

async function loadPlaywright(args) {
  const candidates = [];
  if (args.playwright) candidates.push(args.playwright);

  const reqDirs = Array.from(new Set([args.repo, process.cwd()]));
  for (const dir of reqDirs) {
    const req = createRequire(path.join(dir, 'package.json'));
    for (const pkgName of ['@playwright/test', 'playwright']) {
      try {
        candidates.push(req.resolve(pkgName));
      } catch {
        // Ignore missing module in this directory
      }
    }
  }

  for (const cand of candidates) {
    try {
      const mod = await import(pathToFileURL(cand).href);
      const chromium = mod.chromium ?? mod.default?.chromium;
      if (chromium) {
        return { chromium, resolvedFrom: cand };
      }
    } catch {
      // Try next candidate
    }
  }

  console.error(
    JSON.stringify({
      ok: false,
      error: 'PLAYWRIGHT_NOT_FOUND',
      searchedRepo: args.repo,
      hint: 'Install @playwright/test or playwright in the target repo, or pass --playwright <path>.',
    }),
  );
  process.exit(3);
}

async function inspectViewport(browser, opts) {
  const { url, width, height, screenshotPath, timeoutMs, darkSelector, darkScreenshotPath } = opts;
  const ctx = await browser.newContext({ viewport: { width, height } });
  const page = await ctx.newPage();

  const consoleErrors = [];
  const pageErrors = [];
  const failedRequests = [];
  const httpErrors = [];

  page.on('console', (msg) => {
    if (msg.type() === 'error') {
      consoleErrors.push(msg.text().slice(0, 300));
    }
  });
  page.on('pageerror', (err) => {
    pageErrors.push(String(err?.message ?? err).slice(0, 300));
  });
  page.on('requestfailed', (req) => {
    failedRequests.push({
      url: req.url().slice(0, 240),
      reason: req.failure()?.errorText ?? 'unknown',
    });
  });
  page.on('response', (res) => {
    if (res.status() >= 400) {
      httpErrors.push({
        url: res.url().slice(0, 240),
        status: res.status(),
      });
    }
  });

  const startedAt = Date.now();
  let mainStatus = null;
  try {
    const response = await page.goto(url, {
      waitUntil: 'networkidle',
      timeout: timeoutMs,
    });
    mainStatus = response ? response.status() : null;
  } catch {
    const response = await page.goto(url, {
      waitUntil: 'domcontentloaded',
      timeout: timeoutMs,
    });
    mainStatus = response ? response.status() : null;
  }
  await page.waitForTimeout(800);

  const metrics = await page.evaluate(async () => {
    const docEl = document.documentElement;
    const bodyText = (document.body?.innerText ?? '').trim();
    const interactiveEls = Array.from(
      document.querySelectorAll('button, a, [role="button"], select, input[type="submit"]'),
    );
    const smallTargets = [];
    for (const el of interactiveEls) {
      const rect = el.getBoundingClientRect();
      if (rect.width === 0 || rect.height === 0) continue;
      if (rect.height < 40) {
        const label = (
          el.getAttribute('aria-label') ||
          el.getAttribute('data-testid') ||
          el.textContent ||
          ''
        )
          .trim()
          .replace(/\s+/g, ' ')
          .slice(0, 40);
        smallTargets.push({
          tag: el.tagName.toLowerCase(),
          label,
          width: Math.round(rect.width),
          height: Math.round(rect.height),
        });
      }
    }

    let swState = 'unsupported';
    if ('serviceWorker' in navigator) {
      const regs = await navigator.serviceWorker.getRegistrations().catch(() => []);
      swState = regs.length > 0 ? (regs[0].active ? 'active' : 'registering') : 'none';
    }

    return {
      title: document.title,
      bodyTextLength: bodyText.length,
      bodyPreview: bodyText.slice(0, 260).replace(/\s+/g, ' '),
      scrollWidth: docEl.scrollWidth,
      clientWidth: docEl.clientWidth,
      hasHorizontalOverflow: docEl.scrollWidth > docEl.clientWidth + 1,
      smallTargetCount: smallTargets.length,
      smallTargetsSample: smallTargets.slice(0, 12),
      swState,
      hasSwController: Boolean(navigator.serviceWorker?.controller),
    };
  });

  await page.screenshot({ path: screenshotPath, fullPage: false });
  const screenshots = [screenshotPath];

  if (darkSelector && darkScreenshotPath) {
    try {
      const toggle = page.locator(darkSelector).first();
      if (await toggle.isVisible({ timeout: 2000 })) {
        await toggle.click();
        await page.waitForTimeout(500);
        await page.screenshot({ path: darkScreenshotPath, fullPage: false });
        screenshots.push(darkScreenshotPath);
      }
    } catch {
      // Optional dark capture best-effort
    }
  }

  const durationMs = Date.now() - startedAt;
  await ctx.close();

  return {
    viewport: { width, height },
    mainStatus,
    durationMs,
    metrics,
    consoleErrors,
    pageErrors,
    failedRequests,
    httpErrors,
    screenshots,
  };
}

async function main() {
  const startedAll = Date.now();
  const args = parseArgs(process.argv.slice(2));
  fs.mkdirSync(args.out, { recursive: true });

  const { chromium, resolvedFrom } = await loadPlaywright(args);
  const browser = await chromium.launch({ headless: true });
  try {
    const desktop = await inspectViewport(browser, {
      url: args.url,
      width: 1280,
      height: 800,
      screenshotPath: path.join(args.out, 'desktop-home.png'),
      timeoutMs: args.timeoutMs,
    });
    const mobile = await inspectViewport(browser, {
      url: args.url,
      width: 390,
      height: 844,
      screenshotPath: path.join(args.out, 'mobile-home.png'),
      timeoutMs: args.timeoutMs,
      darkSelector: args.darkSelector,
      darkScreenshotPath: path.join(args.out, 'mobile-dark.png'),
    });

    const summary = {
      ok: true,
      collectedAt: new Date().toISOString(),
      url: args.url,
      repo: args.repo,
      playwrightModule: resolvedFrom,
      totalDurationMs: Date.now() - startedAll,
      viewports: { desktop, mobile },
      screenshots: [...desktop.screenshots, ...mobile.screenshots],
      totals: {
        consoleErrors: desktop.consoleErrors.length + mobile.consoleErrors.length,
        pageErrors: desktop.pageErrors.length + mobile.pageErrors.length,
        failedRequests: desktop.failedRequests.length + mobile.failedRequests.length,
        httpErrors: desktop.httpErrors.length + mobile.httpErrors.length,
      },
    };

    const outFile = path.join(args.out, 'evidence.json');
    fs.writeFileSync(outFile, JSON.stringify(summary, null, 2) + '\n', 'utf8');
    console.log(JSON.stringify({ ok: true, evidenceFile: outFile, screenshots: summary.screenshots, totals: summary.totals, totalDurationMs: summary.totalDurationMs }));
  } finally {
    await browser.close();
  }
}

main().catch((err) => {
  console.error(
    JSON.stringify({
      ok: false,
      error: 'COLLECT_FAILED',
      message: String(err?.message ?? err),
    }),
  );
  process.exit(1);
});
