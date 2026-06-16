# Playwright Resilient Browser Automation Patterns

**Researched:** 2026-06-16
**Sources:** Playwright official documentation, playwright-extra GitHub
**Overall confidence:** HIGH (official docs) / MEDIUM (anti-detection patterns)

---

## 1. Selector Strategy Recommendations

### Playwright's Recommended Priority Order

Playwright explicitly recommends **user-facing attributes** over implementation details. The official docs warn that CSS/XPath selectors "are not recommended as the DOM can often change leading to non resilient tests."

**Priority ranking (from official docs):**

| Priority | Locator | Best For | Resilience |
|----------|---------|----------|------------|
| 1 | `getByRole()` | Interactive elements (buttons, inputs, headings) | Highest -- mirrors how users/AT perceive the page |
| 2 | `getByText()` | Non-interactive content (div, span, p) | High -- content rarely changes structurally |
| 3 | `getByLabel()` | Form controls with labels | High -- labels are semantic |
| 4 | `getByPlaceholder()` | Unlabeled form inputs | Medium -- placeholders can change |
| 5 | `getByAltText()` | Images, area elements | Medium |
| 6 | `getByTitle()` | Elements with title attributes | Medium |
| 7 | `getByTestId()` | When semantic locators fail | High stability, low user-fidelity |

### Practical Recommendations for Scraping/Monitoring

**For third-party sites you do not control:**

```javascript
// BEST: Role + text combination
page.getByRole('button', { name: 'Submit' })
page.getByRole('heading', { level: 2, name: 'Dashboard' })

// GOOD: Text content matching
page.getByText('Order confirmed')
page.getByText(/status: \w+/)  // regex for dynamic content

// ACCEPTABLE: data-testid or data-* attributes (if present)
page.getByTestId('order-status')
page.locator('[data-component="price-display"]')

// LAST RESORT: CSS with filtering
page.locator('.product-card').filter({ hasText: 'Widget' })

// AVOID: Long CSS chains tied to DOM structure
page.locator('div.container > div.row:nth-child(3) > div.col > span.value')
```

**Key insight for scraping:** When you cannot add test IDs to the target site, combine `getByText()` and `getByRole()` with `.filter()` chains. This produces selectors that survive layout redesigns because they match on semantics, not structure.

### Filtering and Narrowing

```javascript
// Chain filters for precision without structural dependency
page.locator('tr')
  .filter({ hasText: 'Active' })
  .locator('td')
  .nth(2)  // positional within filtered set, not full document
```

**Warning from docs:** Using `.first()`, `.last()`, `.nth()` on broad selectors is fragile. Always filter first, then index.

### Handling Page Structure Changes

**Defensive selector patterns:**

1. **Layered fallback selectors** -- try the most specific selector first, fall back to broader ones:
```javascript
async function findElement(page) {
  const strategies = [
    () => page.getByTestId('price'),
    () => page.getByRole('status'),
    () => page.locator('[data-price]'),
    () => page.getByText(/\$\d+/),
  ];
  for (const strategy of strategies) {
    try {
      const el = strategy();
      if (await el.count() > 0) return el;
    } catch { continue; }
  }
  return null;
}
```

2. **Selector health checks** -- verify selectors before using them in production:
```javascript
async function validateSelector(page, selector, description) {
  const count = await page.locator(selector).count();
  if (count === 0) {
    console.warn(`[SELECTOR BROKEN] ${description}: ${selector}`);
    // alert, log to monitoring, etc.
  }
  return count > 0;
}
```

3. **Snapshot-based change detection** -- periodically capture selector counts and alert on changes:
```javascript
async function snapshotSelectors(page, selectors) {
  const counts = {};
  for (const [name, sel] of Object.entries(selectors)) {
    counts[name] = await page.locator(sel).count();
  }
  return counts;
}
```

---

## 2. JavaScript Injection: addInitScript vs evaluate vs exposeFunction

### Three Distinct Tools

| Method | When It Runs | Scope | Survives Navigation | Use Case |
|--------|-------------|-------|---------------------|----------|
| `addInitScript()` | Before any page script, on every navigation | All pages in context | Yes | Environment patching, intercepting behavior at load time |
| `evaluate()` | On demand, when you call it | Single page, current moment | No | Reading data, one-off DOM queries, executing logic |
| `exposeFunction()` | Callable from browser context anytime | All frames in page | Yes | Bridging Node.js APIs into the browser |

### addInitScript -- Pre-Navigation Injection

Runs "after the document was created but before any of its scripts were run." This is the tool for modifying the browser environment before the page can detect it.

```javascript
// Patch navigator properties to reduce bot fingerprinting
await context.addInitScript(() => {
  Object.defineProperty(navigator, 'webdriver', { get: () => false });
  Object.defineProperty(navigator, 'languages', { get: () => ['en-US', 'en'] });
});

// Override Math.random for deterministic testing
await context.addInitScript(() => {
  Math.random = () => 0.42;
});

// Intercept and log API calls the page makes
await context.addInitScript(() => {
  const originalFetch = window.fetch;
  window.fetch = async (...args) => {
    console.log('[INTERCEPTED]', args[0]);
    return originalFetch.apply(window, args);
  };
});
```

**Critical note from docs:** "The order of evaluation of multiple scripts installed via `browserContext.addInitScript()` and `page.addInitScript()` is not defined." Do not depend on ordering.

**Cleanup:** Returns `Promise<Disposable>`. Call `.dispose()` to remove the injected script.

### evaluate -- On-Demand Execution

Runs code in the browser context at the moment you call it. Returns serializable values.

```javascript
// Extract structured data from the page
const prices = await page.evaluate(() => {
  return Array.from(document.querySelectorAll('.price')).map(el => ({
    text: el.textContent,
    value: parseFloat(el.textContent.replace(/[^0-9.]/g, ''))
  }));
});

// Check page state
const isLoggedIn = await page.evaluate(() => {
  return !!document.querySelector('[data-user-avatar]');
});

// Manipulate DOM before screenshotting
await page.evaluate(() => {
  document.querySelectorAll('.ad-banner').forEach(el => el.remove());
});
```

**For non-serializable references**, use `evaluateHandle()` which returns a `JSHandle`. Remember to `.dispose()` handles when done.

### exposeFunction -- Node.js Bridge

Places a function on `window` that calls back to Node.js. Survives navigations.

```javascript
// Expose a Node.js crypto function to the browser
const crypto = require('crypto');
await page.exposeFunction('sha256', (text) =>
  crypto.createHash('sha256').update(text).digest('hex')
);

// Expose a logging function that writes to Node.js
await page.exposeFunction('nodeLog', (level, message) => {
  logger[level]({ source: 'browser', message });
});

// Browser code can now call: await window.sha256('test')
```

**Context-wide version:** `browserContext.exposeFunction()` applies to all pages.

### Decision Framework

```
Need to modify environment BEFORE page scripts load?
  -> addInitScript()

Need to read/write data from the page on demand?
  -> evaluate()

Need browser code to call Node.js APIs?
  -> exposeFunction()

Need a persistent reference to a DOM object?
  -> evaluateHandle() (remember to dispose)
```

---

## 3. Session Management and Crash Recovery

### Storage State Persistence

Playwright's `storageState` captures cookies, localStorage, and IndexedDB state. This is the primary mechanism for session persistence.

```javascript
// Save session after login
const context = await browser.newContext();
const page = await context.newPage();
// ... perform login ...
await context.storageState({ path: './session-state.json' });

// Restore session in new context
const restoredContext = await browser.newContext({
  storageState: './session-state.json'
});
```

**Storage state format:**
```javascript
{
  cookies: [
    { name: 'session', value: '...', domain: '.example.com', path: '/' }
  ],
  origins: [
    {
      origin: 'https://example.com',
      localStorage: [
        { name: 'token', value: '...' }
      ]
    }
  ]
}
```

### Session Storage (Not Covered by storageState)

SessionStorage requires manual handling via `addInitScript`:

```javascript
// Save sessionStorage
const sessionData = await page.evaluate(() =>
  JSON.stringify(sessionStorage)
);
fs.writeFileSync('./session-storage.json', sessionData);

// Restore sessionStorage on next context
const saved = fs.readFileSync('./session-storage.json', 'utf8');
await context.addInitScript((data) => {
  const parsed = JSON.parse(data);
  for (const [key, value] of Object.entries(parsed)) {
    window.sessionStorage.setItem(key, value);
  }
}, saved);
```

### Crash Recovery Patterns

**Browser crash detection:**
```javascript
browser.on('disconnected', () => {
  console.error('Browser crashed or was closed');
  // trigger recovery: relaunch browser, restore state
});
```

**Context-level recovery with state preservation:**
```javascript
class ResilientSession {
  constructor(statePath) {
    this.statePath = statePath;
    this.browser = null;
    this.context = null;
    this.page = null;
  }

  async launch() {
    this.browser = await chromium.launch({ headless: true });
    this.context = await this.browser.newContext({
      storageState: existsSync(this.statePath)
        ? this.statePath
        : undefined,
    });
    this.page = await this.context.newPage();

    // Save state periodically
    this.page.on('load', () => this.saveState());
  }

  async saveState() {
    await this.context.storageState({ path: this.statePath });
  }

  async recover() {
    await this.saveState();
    await this.browser.close();
    await this.launch();
  }

  async executeWithRecovery(fn, maxRetries = 3) {
    for (let i = 0; i < maxRetries; i++) {
      try {
        return await fn(this.page);
      } catch (error) {
        if (i === maxRetries - 1) throw error;
        console.warn(`Attempt ${i + 1} failed, recovering...`, error.message);
        await this.recover();
      }
    }
  }
}
```

### Periodic State Checkpointing

For long-running monitoring sessions, checkpoint state to survive crashes:

```javascript
async function startMonitoring(page, intervalMs = 60_000) {
  const checkpointPath = './monitoring-checkpoint.json';

  // Restore from checkpoint if exists
  let lastState = {};
  if (existsSync(checkpointPath)) {
    lastState = JSON.parse(fs.readFileSync(checkpointPath, 'utf8'));
  }

  setInterval(async () => {
    const currentState = await extractPageState(page);
    fs.writeFileSync(checkpointPath, JSON.stringify({
      ...currentState,
      lastCheckpoint: new Date().toISOString(),
    }));
  }, intervalMs);
}
```

---

## 4. Retry Logic and Error Recovery

### Playwright's Built-in Auto-Waiting

Playwright automatically waits for actionability before acting. The five checks:

1. **Visible** -- non-empty bounding box, not `display:none` (note: `opacity:0` IS visible)
2. **Stable** -- same bounding box for two consecutive animation frames
3. **Enabled** -- not `[disabled]`, not in disabled fieldset, not `[aria-disabled=true]`
4. **Editable** -- enabled AND not readonly
5. **Receives Events** -- element is the actual hit target (no overlay intercepting)

**Which checks apply per action:**

| Action | Checks |
|--------|--------|
| click, dblcheck, tap | Visible + Stable + Receives Events + Enabled |
| hover, dragTo | Visible + Stable + Receives Events |
| fill, clear | Visible + Enabled + Editable |
| screenshot | Visible + Stable |
| press, focus, blur | No checks |

### Retry Wrapper for Scraping Operations

```javascript
async function withRetry(operation, options = {}) {
  const {
    maxRetries = 3,
    baseDelay = 1000,
    maxDelay = 30000,
    backoffMultiplier = 2,
    shouldRetry = () => true,
  } = options;

  let lastError;
  for (let attempt = 0; attempt <= maxRetries; attempt++) {
    try {
      return await operation();
    } catch (error) {
      lastError = error;

      if (attempt === maxRetries || !shouldRetry(error)) {
        throw error;
      }

      const delay = Math.min(
        baseDelay * Math.pow(backoffMultiplier, attempt),
        maxDelay
      );
      console.warn(
        `Attempt ${attempt + 1}/${maxRetries + 1} failed: ${error.message}. ` +
        `Retrying in ${delay}ms...`
      );
      await new Promise(resolve => setTimeout(resolve, delay));
    }
  }
  throw lastError;
}

// Usage
const data = await withRetry(
  () => page.evaluate(() => extractData()),
  {
    maxRetries: 3,
    shouldRetry: (err) =>
      !err.message.includes('selector not found') ||  // don't retry structural errors
      err.name === 'TimeoutError',                     // do retry timeouts
  }
);
```

### Navigation Retry with State Recovery

```javascript
async function safeNavigate(page, url, options = {}) {
  const { timeout = 30000, waitUntil = 'domcontentloaded' } = options;

  return withRetry(async () => {
    const response = await page.goto(url, { timeout, waitUntil });

    if (!response || response.status() >= 400) {
      throw new Error(`Navigation failed: ${response?.status()}`);
    }

    // Wait for page to be genuinely ready
    await page.waitForLoadState('networkidle').catch(() => {
      // networkidle is unreliable; don't fail on it
    });

    return response;
  }, { maxRetries: 2 });
}
```

### Handling Dynamic Content Loading

```javascript
// Wait for specific content to appear (better than networkidle)
async function waitForContent(page, selector, options = {}) {
  const { timeout = 10000 } = options;

  try {
    await page.waitForFunction(
      (sel) => {
        const el = document.querySelector(sel);
        return el && el.textContent.trim().length > 0;
      },
      selector,
      { timeout, polling: 'mutation' }  // poll on DOM mutations, not interval
    );
  } catch {
    throw new Error(`Content at "${selector}" did not load within ${timeout}ms`);
  }
}
```

**Polling options for waitForFunction:**
- `polling: 'raf'` -- requestAnimationFrame rate (default, ~60fps)
- `polling: 'mutation'` -- triggered on DOM mutations (efficient for DOM changes)
- `polling: number` -- fixed interval in milliseconds

---

## 5. Anti-Detection Considerations

### What Playwright Exposes Natively

From the official docs, Playwright's context options allow:
- Custom `userAgent`
- Custom `viewport`, `screen`, `deviceScaleFactor`
- `locale`, `timezoneId` emulation
- `colorScheme`, `reducedMotion` media emulation
- `geolocation` spoofing
- `isMobile`, `hasTouch` flags
- Custom `extraHTTPHeaders`
- `channel: 'chrome'` to use branded Chrome instead of bundled Chromium

**What Playwright does NOT provide:**
- Canvas fingerprint randomization
- WebGL vendor/renderer spoofing
- Navigator property patching (webdriver flag, plugins, etc.)
- CDP detection evasion
- AudioContext fingerprint noise

### playwright-extra + Stealth Plugin

The most established anti-detection layer. From the GitHub source:

```javascript
import { chromium } from 'playwright-extra';
import StealthPlugin from 'puppeteer-extra-plugin-stealth';

chromium.use(StealthPlugin());

const browser = await chromium.launch({ headless: true });
```

**Stealth plugin evasions include:**
- `chrome.app` -- patches missing chrome.app
- `chrome.csi` -- patches missing chrome.csi
- `chrome.loadTimes` -- patches chrome.loadTimes
- `chrome.runtime` -- patches chrome.runtime
- `iframe.contentWindow` -- fixes iframe detection
- `media.codecs` -- fixes codec detection
- `navigator.hardwareConcurrency` -- spoofed core count
- `navigator.languages` -- consistent language list
- `navigator.permissions` -- fixes permissions API
- `navigator.plugins` -- spoofs plugin list
- `navigator.vendor` -- consistent vendor string
- `navigator.webdriver` -- removes webdriver flag
- `sourceurl` -- removes sourceURL comments
- `webgl.vendor` -- spoofed WebGL vendor/renderer
- `window.outerdimensions` -- consistent outer dimensions

**Customizing evasions:**
```javascript
chromium.plugins.setDependencyDefaults('stealth/evasions/webgl.vendor', {
  vendor: 'Intel Inc.',
  renderer: 'Intel Iris OpenGL Engine'
});
```

### Additional Anti-Detection Practices

```javascript
// Use real Chrome channel instead of Chromium
const browser = await chromium.launch({
  channel: 'chrome',  // requires Chrome installed
  args: [
    '--disable-blink-features=AutomationControlled',
  ]
});

// Realistic viewport and device
const context = await browser.newContext({
  viewport: { width: 1920, height: 1080 },
  userAgent: 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) ...',
  locale: 'en-US',
  timezoneId: 'America/New_York',
  colorScheme: 'light',
});

// Patch webdriver flag via addInitScript (runs before page scripts)
await context.addInitScript(() => {
  Object.defineProperty(navigator, 'webdriver', {
    get: () => undefined,
  });
  // Override permissions query
  const originalQuery = window.navigator.permissions.query;
  window.navigator.permissions.query = (parameters) =>
    parameters.name === 'notifications'
      ? Promise.resolve({ state: Notification.permission })
      : originalQuery(parameters);
});
```

### Rate Limiting and Request Spacing

Anti-detection is not just about fingerprinting. Behavioral patterns matter:

```javascript
// Randomized delays between actions
function randomDelay(min = 500, max = 2000) {
  return new Promise(resolve =>
    setTimeout(resolve, min + Math.random() * (max - min))
  );
}

// Human-like interaction patterns
async function humanClick(page, selector) {
  const element = page.locator(selector);
  await element.hover();                    // hover first
  await randomDelay(100, 300);             // brief pause
  await element.click();
  await randomDelay(300, 800);             // post-click pause
}
```

### HEADLESS vs HEADED

```javascript
// If detection is a concern, consider headed mode with Xvfb
// Xvfb provides a virtual display for headless environments
const browser = await chromium.launch({
  headless: false,  // headed mode
  // Run with: xvfb-run node script.js
});
```

---

## 6. DOM Monitoring: MutationObserver vs Polling

### MutationObserver (Recommended for Real-Time Monitoring)

Inject via `addInitScript` so it runs before page scripts and survives navigations:

```javascript
await context.addInitScript(() => {
  window.__mutationLog = [];

  const observer = new MutationObserver((mutations) => {
    for (const mutation of mutations) {
      if (mutation.type === 'childList') {
        mutation.addedNodes.forEach(node => {
          if (node.nodeType === Node.ELEMENT_NODE) {
            window.__mutationLog.push({
              type: 'added',
              selector: node.tagName,
              text: node.textContent?.slice(0, 100),
              timestamp: Date.now(),
            });
          }
        });
      }
      if (mutation.type === 'attributes') {
        window.__mutationLog.push({
          type: 'attribute',
          target: mutation.target.tagName,
          attr: mutation.attributeName,
          newValue: mutation.target.getAttribute(mutation.attributeName),
          timestamp: Date.now(),
        });
      }
    }
  });

  observer.observe(document.body, {
    childList: true,
    subtree: true,
    attributes: true,
    attributeFilter: ['class', 'data-status', 'aria-valuenow'],
  });
});

// Periodically drain the mutation log from Node.js
setInterval(async () => {
  const logs = await page.evaluate(() => {
    const entries = window.__mutationLog;
    window.__mutationLog = [];
    return entries;
  });
  if (logs.length > 0) {
    processMutations(logs);
  }
}, 1000);
```

### Polling via waitForFunction

For simpler cases where you just need to detect a state change:

```javascript
// Wait for a specific condition to become true
await page.waitForFunction(
  () => {
    const status = document.querySelector('[data-status]');
    return status?.textContent === 'Complete';
  },
  { polling: 'mutation', timeout: 60000 }  // efficient: only checks on DOM changes
);
```

### Comparison

| Approach | Latency | CPU Cost | Complexity | Best For |
|----------|---------|----------|------------|----------|
| MutationObserver | Real-time | Low (event-driven) | Medium-High | Tracking many changes, logging, event-driven pipelines |
| waitForFunction (mutation polling) | Near real-time | Low | Low | Waiting for a specific state |
| waitForFunction (interval polling) | Configurable | Medium | Low | When mutations are not the trigger |
| Periodic evaluate | Variable | High (constant polling) | Lowest | Simple checks, fallback |

### Recommendation for Monitoring Tools

Use **MutationObserver via addInitScript** for the core monitoring engine. It is event-driven, efficient, and captures changes as they happen. Drain the mutation buffer periodically via `page.evaluate()` from the Node.js side. Use `waitForFunction` with `polling: 'mutation'` for targeted state-change detection (e.g., "wait until order status changes").

---

## 7. Production Patterns Summary

### Error Taxonomy for Retry Decisions

| Error Type | Retry? | Action |
|------------|--------|--------|
| `TimeoutError` | Yes | Retry with longer timeout |
| `NavigationError` (5xx) | Yes | Retry after delay |
| `NavigationError` (4xx) | No | Log and skip (bad URL, auth required) |
| `Target closed` (crash) | Yes | Relaunch browser, restore state |
| `Selector not found` | Maybe | Check if page structure changed |
| `net::ERR_*` | Yes | Network issue, retry with backoff |

### Session Lifecycle

```
Launch browser
  -> Create context (with storageState if available)
    -> Add init scripts (stealth, monitoring)
      -> Navigate to target
        -> Validate page loaded correctly
          -> Execute monitoring/scraping loop
            -> Periodically save state (storageState + custom checkpoint)
              -> On error: classify -> retry or recover
                -> On shutdown: save final state, close context, close browser
```

### Key Configuration Defaults

```javascript
const RECOMMENDED_DEFAULTS = {
  // Navigation
  navigationTimeout: 30_000,
  actionTimeout: 10_000,

  // Retry
  maxRetries: 3,
  baseRetryDelay: 1_000,
  maxRetryDelay: 30_000,

  // State persistence
  stateCheckpointInterval: 60_000,

  // Monitoring
  mutationDrainInterval: 1_000,

  // Anti-detection
  minActionDelay: 200,
  maxActionDelay: 1_500,
};
```

---

## Sources

| Source | URL | Confidence |
|--------|-----|------------|
| Playwright Locators Docs | https://playwright.dev/docs/locators | HIGH |
| Playwright Actionability Docs | https://playwright.dev/docs/actionability | HIGH |
| Playwright Auth Docs | https://playwright.dev/docs/auth | HIGH |
| Playwright Test Retries | https://playwright.dev/docs/test-retries | HIGH |
| Playwright Page API (evaluate, exposeFunction) | https://playwright.dev/docs/api/class-page | HIGH |
| Playwright BrowserContext API (addInitScript, storageState) | https://playwright.dev/docs/api/class-browsercontext | HIGH |
| Playwright Tracing API | https://playwright.dev/docs/api/class-tracing | HIGH |
| playwright-extra / Stealth Plugin | https://github.com/berstend/puppeteer-extra | MEDIUM |
| Playwright BrowserType Launch Options | https://playwright.dev/docs/api/class-browsertype | HIGH |
