import http from "node:http";
import fs from "node:fs";
import path from "node:path";
import { createRequire } from "node:module";

// Reproduction of original/bench.mjs. Changes from the original are limited to:
// paths from the environment, a bundled-Chromium default, and the retained-memory
// step, which now records the heap, node and listener counts after each batch of
// thread switches instead of once at the end.
const REPLOID_ROOT = process.env.REPLOID_ROOT;
const BUILDS = process.env.BUILDS;
const OUT = process.env.OUT || "results.json";
const BATCHES = Number(process.env.BATCHES || 8);
if (!REPLOID_ROOT || !BUILDS) throw new Error("Set REPLOID_ROOT (for Playwright) and BUILDS (holding react/ and vanilla/)");
const require = createRequire(path.join(REPLOID_ROOT, "package.json"));
const { chromium } = require("playwright");

const MIME = {
  ".html": "text/html; charset=utf-8",
  ".js": "application/javascript; charset=utf-8",
  ".mjs": "application/javascript; charset=utf-8",
  ".css": "text/css; charset=utf-8",
  ".json": "application/json; charset=utf-8",
  ".svg": "image/svg+xml",
  ".png": "image/png",
  ".woff2": "font/woff2",
  ".wasm": "application/wasm",
};

function startStaticServer(rootDir) {
  return new Promise((resolve) => {
    const server = http.createServer((req, res) => {
      const urlPath = decodeURIComponent((req.url || "/").split("?")[0]);
      if (urlPath === "/config/partition-releases.json") {
        res.writeHead(200, { "Content-Type": "application/json" });
        res.end(JSON.stringify({
          approvals: [{
            modelId: "qwen-3-5-0-8b-q4k-ef16-af32-vf16",
            modelIdentity: "sha256:cdda7ddc748f581e3c79b5067fc8647a20d43c7030644e0c48b1560a1ac30d7d",
            adapterIdentities: [],
            evidence: "Benchmark fixture",
            partition: { planId: "bench", participantA: "peer:" + "a".repeat(24), participantB: "peer:" + "b".repeat(24) }
          }]
        }));
        return;
      }
      const repoRoot = path.resolve(rootDir, "../..");
      let filePath;
      if (urlPath.startsWith("/shared/")) {
        filePath = path.join(repoRoot, urlPath.slice(1));
      } else if (urlPath.startsWith("/vendor/")) {
        filePath = path.join(repoRoot, "shared", urlPath.slice(1));
      } else {
        filePath = path.join(rootDir, urlPath === "/" ? "index.html" : urlPath);
      }
      if (!fs.existsSync(filePath) || fs.statSync(filePath).isDirectory()) {
        filePath = path.join(rootDir, "index.html");
      }
      const ext = path.extname(filePath);
      res.writeHead(200, {
        "Content-Type": MIME[ext] || "application/octet-stream",
        "Cache-Control": "no-store",
      });
      fs.createReadStream(filePath).pipe(res);
    });
    server.listen(0, "127.0.0.1", () => {
      const addr = server.address();
      resolve({ server, url: `http://127.0.0.1:${addr.port}` });
    });
  });
}

function percentile(arr, p) {
  if (!arr.length) return 0;
  const sorted = [...arr].sort((a, b) => a - b);
  const idx = Math.min(sorted.length - 1, Math.max(0, Math.ceil((p / 100) * sorted.length) - 1));
  return sorted[idx];
}

function median(arr) {
  const s = [...arr].sort((a, b) => a - b);
  const m = Math.floor(s.length / 2);
  return s.length % 2 ? s[m] : (s[m - 1] + s[m]) / 2;
}

async function getJsHeapMB(cdp) {
  return (await getRetained(cdp)).heapMB;
}

// Same collection and settling as the original, plus the node and listener counts.
async function getRetained(cdp) {
  await cdp.send("HeapProfiler.collectGarbage");
  await new Promise((r) => setTimeout(r, 40));
  await cdp.send("HeapProfiler.collectGarbage");
  await new Promise((r) => setTimeout(r, 40));
  const { metrics } = await cdp.send("Performance.getMetrics");
  const value = (name) => metrics.find((m) => m.name === name)?.value ?? 0;
  return {
    heapMB: +(value("JSHeapUsedSize") / (1024 * 1024)).toFixed(3),
    nodes: value("Nodes"),
    listeners: value("JSEventListeners"),
  };
}

async function runSingle(browser, label, baseUrl) {
  const context = await browser.newContext({ viewport: { width: 1280, height: 800 } });
  const page = await context.newPage();
  const cdp = await context.newCDPSession(page);
  await cdp.send("Performance.enable");
  await cdp.send("HeapProfiler.enable");

  // Block any non-localhost traffic so zero network noise enters the run.
  await page.route("**/*", (route) => {
    const u = route.request().url();
    if (u.startsWith(baseUrl) || u.startsWith("data:") || u.startsWith("blob:")) {
      return route.continue();
    }
    return route.abort();
  });

  // 1) Cold-load time until composer accepts input
  const t0 = performance.now();
  await page.goto(baseUrl + "/", { waitUntil: "domcontentloaded" });
  const composer = page.locator("[data-composer-input]");
  await composer.waitFor({ state: "visible", timeout: 60000 });
  await composer.click();
  await page.keyboard.type("x");
  await page.waitForFunction(() => {
    const el = document.querySelector("[data-composer-input]");
    return el && el.value === "x";
  }, { timeout: 60000 });
  const coldLoadMs = performance.now() - t0;

  // 2) Mount scripted local session with a pre-seeded long thread (20 Q&A turns) + second thread
  const setupInfo = await page.evaluate(async () => {
    window.dispatchEvent(new PageTransitionEvent("pagehide", { persisted: false }));
    const { createChatSession, CANONICAL_CHAT_MODELS } = await import("/host/chat-session.js");
    const { createWorkSwarm } = await import("/host/work-swarm.js");
    const { mountPoolday } = await import("/ui/react/app.js");
    const { createExecutionPolicy, partitionPrivacyBinding } = await import("/vendor/reploid/chat/execution-policy.js");

    const listeners = new Set();
    const jobs = new Map();
    const partition = { planId: "bench", participantA: "peer:" + "a".repeat(24), participantB: "peer:" + "b".repeat(24) };
    const model = { ...CANONICAL_CHAT_MODELS[0], selectionId: "bench-local", availability: "ready", partition };

    const partitions = {
      getModels: () => [model],
      subscribe(fn) { listeners.add(fn); return () => listeners.delete(fn); },
      async generate(request, controls) {
        const ids = { threadId: request.threadId, attemptId: request.attemptId };
        const privacyBinding = await partitionPrivacyBinding(request, [model.partition.participantA, model.partition.participantB], model.partition);
        const approved = await controls.requestApproval({
          ...ids, id: crypto.randomUUID(), peerId: model.partition.participantA, privacyBinding,
          recipientIdentity: model.partition.participantA, participantA: model.partition.participantA,
          participantB: model.partition.participantB, planId: model.partition.planId,
          operation: "generate-partition", disclosure: "partition-activations-and-tokens",
          modelId: model.id, modelIdentity: model.identity, adapterIdentities: [],
          input: { messages: request.messages, recipients: [model.partition.participantA, model.partition.participantB] },
          expiresAt: Date.now() + 60000,
        });
        if (!approved) throw new Error("Disclosure declined");
        controls.onState({
          ...ids,
          status: "executing",
          execution: { provider: "peer", placement: "two-device-layer-partition", participantA: model.partition.participantA, participantB: model.partition.participantB },
        });
        let content = "";
        let sequence = 0;
        await new Promise((resolve, reject) => {
          const cleanup = () => { controls.signal.removeEventListener("abort", abort); jobs.delete(ids.threadId); };
          const abort = () => { cleanup(); reject(controls.signal.reason); };
          controls.signal.addEventListener("abort", abort, { once: true });
          jobs.set(ids.threadId, {
            delta(text) { content += text; controls.onDelta({ ...ids, sequence: sequence++, text }); },
            finish() { cleanup(); resolve(); },
          });
        });
        return { ...ids, modelId: model.id, modelIdentity: model.identity, adapterIdentities: [], content };
      },
    };

    localStorage.clear();
    const swarm = createWorkSwarm({ storage: localStorage });
    const session = createChatSession({
      partitions,
      swarm: { ...swarm, async connect() {} },
      storage: localStorage,
    });

    // Seed a short thread first, then create the long thread (20 Q&A turns)
    const privacy = createExecutionPolicy({ placement: "network-allowed", recipients: { kind: "open", ids: [] } });
    const shortThread = session.createThread({ model, executionLocation: "network", privacy });
    const shortThreadId = typeof shortThread === "string" ? shortThread : (shortThread?.id ?? shortThread?.threadId ?? session.getState().selectedId);
    const longThread = session.createThread({ model, executionLocation: "network", privacy });
    const longThreadId = typeof longThread === "string" ? longThread : (longThread?.id ?? longThread?.threadId ?? session.getState().selectedId);
    if (session.getState().selectedId !== longThreadId) session.select(longThreadId);

    const root = document.createElement("div");
    document.body.replaceChildren(root);
    mountPoolday(root, {
      host: { chat: session, async close() { await session.close(); await swarm.close(); } },
      viewState: { privacy, chosenModel: model, executionLocation: "network" },
    });

    // Seed 16 completed Q&A turns into longThread using the real session API
    const samplePara = "Direct DOM updates mutate the exact element that changed instead of diffusing a virtual tree on every token. ";
    for (let i = 0; i < 16; i++) {
      const req = session.send(longThreadId, `Question ${i + 1}: explain step ${i + 1} of the runtime comparison.`);
      // wait for job to register
      for (let w = 0; w < 50 && !jobs.has(longThreadId); w++) {
        await new Promise((r) => setTimeout(r, 2));
      }
      const job = jobs.get(longThreadId);
      if (job) {
        job.delta(`Answer ${i + 1}:\n\n${samplePara.repeat(3)}\n\n\`\`\`ts\nconst step${i + 1} = ${i + 1};\n\`\`\`\n`);
        job.finish();
      }
      await req.catch(() => {});
    }

    window.__bench = { session, jobs, model, shortThreadId, longThreadId };
    return {
      shortThreadId,
      longThreadId,
      messageCount: document.querySelectorAll("[data-message-stream] article").length,
    };
  });

  // Wait for UI to settle
  await page.waitForTimeout(150);

  // 3) Replay 500 tokens at fixed 8ms cadence into the long thread while typing in the composer
  const perfBefore = (await cdp.send("Performance.getMetrics")).metrics;
  const getMetric = (list, name) => list.find((m) => m.name === name)?.value ?? 0;
  const streamMetrics = await page.evaluate(async () => {
    const { session, jobs, model, longThreadId } = window.__bench;
    const input = document.querySelector("[data-composer-input]");
    input.focus();

    const req = session.send(longThreadId, "Stream a 500-token response into this long thread.");
    for (let w = 0; w < 100 && !jobs.has(longThreadId); w++) {
      await new Promise((r) => setTimeout(r, 2));
    }
    const job = jobs.get(longThreadId);
    if (!job) throw new Error("Streaming job did not start");

    const tokens = [];
    const words = ["direct ", "DOM ", "updates ", "mutate ", "only ", "the ", "node ", "that ", "changed ", "without ", "reconciling ", "every ", "row ", "in ", "the ", "transcript. "];
    for (let i = 0; i < 500; i++) {
      tokens.push(i > 0 && i % 40 === 0 ? "\n\n" + words[i % words.length] : words[i % words.length]);
    }

    const frameDeltas = [];
    let rafActive = true;
    let lastTs = performance.now();
    function tick(now) {
      frameDeltas.push(now - lastTs);
      lastTs = now;
      if (rafActive) requestAnimationFrame(tick);
    }
    requestAnimationFrame(tick);

    const typingChars = "typing a follow-up while tokens stream into the long thread without dropping frames ";
    let typeIdx = 0;
    const start = performance.now();
    for (let i = 0; i < 500; i++) {
      job.delta(tokens[i]);
      if (i % 5 === 0) {
        input.value += typingChars[typeIdx % typingChars.length];
        input.dispatchEvent(new Event("input", { bubbles: true }));
        typeIdx++;
      }
      const target = start + (i + 1) * 8;
      const wait = target - performance.now();
      if (wait > 0) await new Promise((r) => setTimeout(r, wait));
    }
    job.finish();
    await req.catch(() => {});
    await new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(r)));
    rafActive = false;

    return {
      frameCount: frameDeltas.length,
      frameDeltas: frameDeltas.slice(1),
      typedLen: input.value.length,
    };
  });

  const perfAfter = (await cdp.send("Performance.getMetrics")).metrics;
  const streamScriptMs = (getMetric(perfAfter, "ScriptDuration") - getMetric(perfBefore, "ScriptDuration")) * 1000;
  const streamTaskMs = (getMetric(perfAfter, "TaskDuration") - getMetric(perfBefore, "TaskDuration")) * 1000;
  const streamP50Ms = percentile(streamMetrics.frameDeltas, 50);
  const streamP95Ms = percentile(streamMetrics.frameDeltas, 95);
  const streamMaxMs = percentile(streamMetrics.frameDeltas, 100);

  // 4) Retained JS heap after repeatedly opening and closing the long thread (20 cycles)
  const baseline = await getRetained(cdp);
  const baselineHeapMB = baseline.heapMB;
  const batches = [];
  for (let batch = 0; batch < BATCHES; batch++) {
  for (let i = 0; i < 20; i++) {
    await page.locator("[data-toggle-thread-rail]").click();
    await page.locator(`[data-thread-item-id="${setupInfo.shortThreadId}"]`).waitFor({ state: "visible", timeout: 60000 });
    await page.locator(`[data-thread-item-id="${setupInfo.shortThreadId}"]`).click();
    await page.locator("[data-toggle-thread-rail]").click();
    await page.locator(`[data-thread-item-id="${setupInfo.longThreadId}"]`).waitFor({ state: "visible", timeout: 60000 });
    await page.locator(`[data-thread-item-id="${setupInfo.longThreadId}"]`).click();
  }
  batches.push(await getRetained(cdp));
  }
  // The original reported the heap after the first 20 switches only.
  const retainedHeapMB = batches[0].heapMB;

  await context.close();
  return {
    label,
    coldLoadMs: +coldLoadMs.toFixed(1),
    streamP50Ms: +streamP50Ms.toFixed(2),
    streamP95Ms: +streamP95Ms.toFixed(2),
    streamMaxMs: +streamMaxMs.toFixed(2),
    streamScriptMs: +streamScriptMs.toFixed(1),
    streamTaskMs: +streamTaskMs.toFixed(1),
    baselineHeapMB: +baselineHeapMB.toFixed(2),
    retainedHeapMB: +retainedHeapMB.toFixed(2),
    heapDeltaMB: +(retainedHeapMB - baselineHeapMB).toFixed(2),
    baseline,
    batches,
    messageCount: setupInfo.messageCount,
    frameCount: streamMetrics.frameCount,
  };
}

const pairs = Number(process.argv[2] || 6);
const reactSrv = await startStaticServer(path.join(BUILDS, "react/apps/poolday"));
const vanillaSrv = await startStaticServer(path.join(BUILDS, "vanilla/apps/poolday"));

const browser = await chromium.launch({
  ...(process.env.CHROME ? { executablePath: process.env.CHROME } : {}),
  headless: true,
  args: ["--js-flags=--expose-gc", "--no-sandbox"],
});

try {
  // 1 warmup pair (discarded)
  console.error("Warmup...");
  const wR = await runSingle(browser, "react", reactSrv.url);
  const wV = await runSingle(browser, "vanilla", vanillaSrv.url);
  console.error("Warmup done:", JSON.stringify({ wR, wV }));

  const schedule = [];
  for (let i = 0; i < pairs; i++) {
    if (i % 2 === 0) schedule.push(["react", reactSrv.url], ["vanilla", vanillaSrv.url]);
    else schedule.push(["vanilla", vanillaSrv.url], ["react", reactSrv.url]);
  }

  const runs = [];
  for (let i = 0; i < schedule.length; i++) {
    const [label, url] = schedule[i];
    const r = await runSingle(browser, label, url);
    runs.push(r);
    console.error(`[${i + 1}/${schedule.length}]`, JSON.stringify(r));
  }

  const byLabel = (l) => runs.filter((r) => r.label === l);
  const summarize = (l) => {
    const rows = byLabel(l);
    return {
      n: rows.length,
      coldLoadMs: +median(rows.map((r) => r.coldLoadMs)).toFixed(1),
      streamP50Ms: +median(rows.map((r) => r.streamP50Ms)).toFixed(2),
      streamP95Ms: +median(rows.map((r) => r.streamP95Ms)).toFixed(2),
      streamMaxMs: +median(rows.map((r) => r.streamMaxMs)).toFixed(2),
      streamScriptMs: +median(rows.map((r) => r.streamScriptMs)).toFixed(1),
      streamTaskMs: +median(rows.map((r) => r.streamTaskMs)).toFixed(1),
      baselineHeapMB: +median(rows.map((r) => r.baselineHeapMB)).toFixed(2),
      retainedHeapMB: +median(rows.map((r) => r.retainedHeapMB)).toFixed(2),
      heapDeltaMB: +median(rows.map((r) => r.heapDeltaMB)).toFixed(2),
    };
  };

  const out = {
    chrome: browser.version(),
    pairs,
    summary: { react: summarize("react"), vanilla: summarize("vanilla") },
    runs,
  };
  fs.writeFileSync(OUT, JSON.stringify(out, null, 2));
  console.log(JSON.stringify(out.summary, null, 2));
} finally {
  await browser.close();
  reactSrv.server.close();
  vanillaSrv.server.close();
}
