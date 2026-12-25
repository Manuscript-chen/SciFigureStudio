/* Offline-First Local Storage Runtime & Optional LAN PC Bridge for Android Hybrid APK */

const KEY_FIGS = "sfs_offline_v4_figures";
const KEY_SCENES = "sfs_offline_v4_scenes";
const KEY_TPLS = "sfs_offline_v4_templates";
const KEY_FAVS = "sfs_offline_v4_favs";
const KEY_HOST = "sfs_offline_v4_remote_host";
const KEY_COOKIE = "sfs_offline_v4_remote_cookie";
const IDB_NAME = "sfs_offline_idb_v4";
const IDB_STORE = "kv";
const _memStore = new Map();
let _idbHydrated = false;

function _openIdb() {
  return new Promise((resolve) => {
    if (typeof indexedDB === "undefined") { resolve(null); return; }
    try {
      const req = indexedDB.open(IDB_NAME, 1);
      req.onupgradeneeded = () => {
        const db = req.result;
        if (!db.objectStoreNames.contains(IDB_STORE)) db.createObjectStore(IDB_STORE);
      };
      req.onsuccess = () => resolve(req.result);
      req.onerror = () => resolve(null);
    } catch (err) {
      void err;
      resolve(null);
    }
  });
}

async function _hydrateFromIdbOnce() {
  if (_idbHydrated) return;
  _idbHydrated = true;
  const db = await _openIdb();
  if (!db) return;
  await Promise.all([KEY_FIGS, KEY_SCENES, KEY_TPLS, KEY_FAVS].map((k) => new Promise((resolve) => {
    try {
      const tx = db.transaction(IDB_STORE, "readonly");
      const req = tx.objectStore(IDB_STORE).get(k);
      req.onsuccess = () => { if (req.result !== undefined) _memStore.set(k, req.result); resolve(); };
      req.onerror = () => resolve();
    } catch (err) { void err; resolve(); }
  })));
}

function _writeIdbAsync(key, val) {
  return _openIdb().then((db) => {
    if (!db) return false;
    return new Promise((resolve) => {
      try {
        const tx = db.transaction(IDB_STORE, "readwrite");
        tx.objectStore(IDB_STORE).put(val, key);
        tx.oncomplete = () => resolve(true);
        tx.onerror = () => resolve(false);
      } catch (err) { void err; resolve(false); }
    });
  });
}

const STARTER_FIGURE = {
  id: "fig_1",
  name: "fig1_starter_architecture",
  fileName: "fig1_starter_architecture.svg",
  width: 900,
  height: 540,
  viewBox: "0 0 900 540",
  defs: "",
  passiveUnder: "",
  passiveOver: "",
  blocks: [
    { id: "fig1_el_1", label: "感知与数据采集层", kind: "plate", group: "感知层", svg: '<rect x="44" y="38" width="812" height="122" rx="10" fill="#f8fafc" stroke="#cbd5e1" stroke-width="1.3"/>' },
    { id: "fig1_el_2", label: "感知与数据采集层", origText: "感知与数据采集层", kind: "text", group: "感知层", svg: '<text x="68" y="68" font-family="sans-serif" font-size="14" font-weight="700" fill="#1e3a5f">感知与数据采集层</text>' },
    { id: "fig1_el_3", label: "多模态信号输入模块", kind: "module", group: "感知层", svg: '<g><rect x="82" y="84" width="210" height="56" rx="8" fill="#eff6ff" stroke="#2563eb" stroke-width="1.4"/><text x="187" y="117" text-anchor="middle" font-family="sans-serif" font-size="13" font-weight="600" fill="#0f172a">多模态信号输入模块</text></g>' },
    { id: "fig1_el_4", label: "时空特征对齐与去噪", kind: "module", group: "感知层", svg: '<g><rect x="345" y="84" width="210" height="56" rx="8" fill="#ecfdf5" stroke="#0f766e" stroke-width="1.4"/><text x="450" y="117" text-anchor="middle" font-family="sans-serif" font-size="13" font-weight="600" fill="#0f172a">时空特征对齐与去噪</text></g>' },
    { id: "fig1_el_5", label: "结构化证据编码输出", kind: "module", group: "感知层", svg: '<g><rect x="608" y="84" width="210" height="56" rx="8" fill="#fff7ed" stroke="#c85a32" stroke-width="1.4"/><text x="713" y="117" text-anchor="middle" font-family="sans-serif" font-size="13" font-weight="600" fill="#0f172a">结构化证据编码输出</text></g>' },
    { id: "fig1_el_6", label: "核心推理与协同控制层", kind: "plate", group: "核心层", svg: '<rect x="44" y="196" width="812" height="132" rx="10" fill="#ffffff" stroke="#94a3b8" stroke-width="1.3" stroke-dasharray="6 4"/>' },
    { id: "fig1_el_7", label: "双轨知识检索与约束校验", kind: "module", group: "核心层", svg: '<g><rect x="112" y="246" width="286" height="62" rx="8" fill="#f0fdf9" stroke="#0f766e" stroke-width="1.5"/><text x="255" y="282" text-anchor="middle" font-family="sans-serif" font-size="13.5" font-weight="600" fill="#0f172a">双轨知识检索与约束校验</text></g>' },
    { id: "fig1_el_8", label: "自适应策略生成与可解释输出", kind: "module", group: "核心层", svg: '<g><rect x="502" y="246" width="286" height="62" rx="8" fill="#eff6ff" stroke="#1e3a5f" stroke-width="1.5"/><text x="645" y="282" text-anchor="middle" font-family="sans-serif" font-size="13.5" font-weight="600" fill="#0f172a">自适应策略生成与可解释输出</text></g>' },
    { id: "fig1_el_9", label: "消融实验与显著性检验", kind: "module", group: "交付层", svg: '<g><rect x="130" y="406" width="248" height="56" rx="8" fill="#ffffff" stroke="#475569" stroke-width="1.3"/><text x="254" y="439" text-anchor="middle" font-family="sans-serif" font-size="13" font-weight="600" fill="#0f172a">消融实验与显著性检验</text></g>' },
    { id: "fig1_el_10", label: "矢量 SVG 与高清 PNG 交付", kind: "module", group: "交付层", svg: '<g><rect x="522" y="406" width="248" height="56" rx="8" fill="#ffffff" stroke="#475569" stroke-width="1.3"/><text x="646" y="439" text-anchor="middle" font-family="sans-serif" font-size="13" font-weight="600" fill="#0f172a">矢量 SVG 与高清 PNG 交付</text></g>' },
  ],
};

function readJson(key, fallback) {
  if (_memStore.has(key)) return JSON.parse(JSON.stringify(_memStore.get(key)));
  try {
    const raw = localStorage.getItem(key);
    return raw ? JSON.parse(raw) : fallback;
  } catch (err) {
    void err;
    return fallback;
  }
}

function writeJson(key, val) {
  _memStore.set(key, JSON.parse(JSON.stringify(val)));
  let lsOk = false;
  try {
    localStorage.setItem(key, JSON.stringify(val));
    lsOk = true;
  } catch (err) {
    void err;
    lsOk = false;
  }
  _writeIdbAsync(key, val);
  return lsOk || typeof indexedDB !== "undefined";
}

function emptyScene(figId) {
  return {
    schema: "sci-figure-studio-scene-v1",
    figId,
    version: 1,
    paletteId: "original",
    canvasBgId: "pure_white",
    blocks: {},
    addedItems: [],
    groups: [],
    aiRegions: [],
    geometry: {},
    aiUndoCount: 0,
    aiHistory: [],
  };
}

export function isOfflineApp() {
  return Boolean(window.__SFS_OFFLINE_APP__ || window.SciFigureAndroid);
}

export function getRemoteHost() {
  return (localStorage.getItem(KEY_HOST) || "").trim().replace(/\/+$/, "");
}

export function getRemoteCookie() {
  return (localStorage.getItem(KEY_COOKIE) || "").trim();
}

export function setRemoteConnection(host, cookie = "") {
  const clean = String(host || "").trim().replace(/\/+$/, "");
  if (!clean) {
    localStorage.removeItem(KEY_HOST);
    localStorage.removeItem(KEY_COOKIE);
    return;
  }
  localStorage.setItem(KEY_HOST, clean);
  if (cookie) localStorage.setItem(KEY_COOKIE, cookie);
}

function ensureLocalState() {
  let figs = readJson(KEY_FIGS, null);
  if (!Array.isArray(figs) || !figs.length) {
    figs = [JSON.parse(JSON.stringify(STARTER_FIGURE))];
    writeJson(KEY_FIGS, figs);
  }
  const scenes = readJson(KEY_SCENES, {});
  for (const f of figs) {
    if (!scenes[f.id]) scenes[f.id] = emptyScene(f.id);
  }
  writeJson(KEY_SCENES, scenes);
  return { figs, scenes };
}

async function callRemote(method, path, bodyObj) {
  const host = getRemoteHost();
  if (!host) return null;
  const url = `${host}${path}`;
  const cookie = getRemoteCookie();
  if (window.SciFigureAndroid && typeof window.SciFigureAndroid.proxyHttp === "function") {
    try {
      const raw = window.SciFigureAndroid.proxyHttp(method, url, bodyObj ? JSON.stringify(bodyObj) : "", cookie);
      const res = JSON.parse(raw);
      if (res.cookie) localStorage.setItem(KEY_COOKIE, res.cookie);
      if (res.body) {
        const parsed = JSON.parse(res.body);
        if (res.status >= 400 && parsed && parsed.ok === undefined) parsed.ok = false;
        return parsed;
      }
      return { ok: false, code: "ERR_NETWORK", error: res.error || "电脑端连接中断" };
    } catch (err) {
      return { ok: false, code: "ERR_NETWORK", error: String(err) };
    }
  }
  try {
    const r = await fetch(url, {
      method,
      headers: method === "POST" ? { "Content-Type": "application/json" } : undefined,
      body: method === "POST" ? JSON.stringify(bodyObj || {}) : undefined,
      credentials: "include",
    });
    return await r.json();
  } catch (err) {
    return { ok: false, code: "ERR_NETWORK", error: String(err) };
  }
}

export async function testAndConnectRemote(rawHost, pin = "") {
  let host = String(rawHost || "").trim().replace(/\/+$/, "");
  if (!host) return { ok: false, error: "请填写电脑局域网地址，例如 http://192.168.1.5:8788" };
  if (!/^https?:\/\//i.test(host)) host = `http://${host}`;
  setRemoteConnection(host, "");
  const health = await callRemote("GET", "/api/health", null);
  if (!health || !health.ok || health.app !== "SciFigureStudio") {
    setRemoteConnection("", "");
    return { ok: false, error: "无法连上该电脑地址，请确认电脑已启动局域网手机同连模式且在同一 Wi-Fi 下。" };
  }
  const cleanPin = String(pin || "").replace(/\D/g, "");
  if (cleanPin.length === 6) {
    const claim = await callRemote("POST", "/api/mobile/claim", { pin: cleanPin });
    if (!claim || !claim.ok) {
      return { ok: true, partialPinError: claim?.error || "已连上电脑画布，但 6 位配对码未通过。" };
    }
  }
  return { ok: true, health };
}

export async function offlineApiGet(path) {
  const cleanPath = String(path || "").split("?")[0];
  if (cleanPath === "/api/mobile/pairing") {
    return { ok: true, offlineApp: true, lanMode: false, remoteHost: getRemoteHost(), paired: Boolean(getRemoteCookie()) };
  }
  const remoteHost = getRemoteHost();
  if (remoteHost) {
    const remoteRes = await callRemote("GET", path, null);
    if (remoteRes && (remoteRes.ok || remoteRes.payload || remoteRes.code !== "ERR_NETWORK")) {
      return remoteRes;
    }
  }
  if (cleanPath === "/api/bootstrap") {
    await _hydrateFromIdbOnce();
    const { figs, scenes } = ensureLocalState();
    return {
      ok: true,
      version: "4.0.0",
      offlineApp: true,
      remoteHost,
      projectName: remoteHost ? "电脑端离线回退" : "手机本地工作区",
      projectDir: "local://workspace",
      activeFigId: figs[0].id,
      agyAvailable: false,
      aiConfig: {
        ok: true,
        agyAvailable: false,
        model: "",
        effort: "",
        models: [{ id: "", label: "跟随 Antigravity 默认" }],
        efforts: [{ value: "", label: "自动（随模型默认）" }],
        figId: figs[0].id,
        sessionId: "",
      },
      lanMode: false,
      isLoopback: false,
      mobilePaired: false,
      aiAuthorized: false,
      payload: { figures: figs, swapAssets: [] },
      scenes,
      customTemplates: readJson(KEY_TPLS, []),
      favoriteIcons: readJson(KEY_FAVS, []),
      memories: { projectRules: [], userPreferences: [], pendingSkillProposals: 0 },
    };
  }
  if (cleanPath === "/api/ai/config") {
    return {
      ok: true,
      agyAvailable: false,
      model: "",
      effort: "",
      models: [{ id: "", label: "跟随 Antigravity 默认" }],
      modelsLive: false,
      modelsNote: "手机离线模式，连接同一 Wi-Fi 下的电脑端后可切换模型",
      efforts: [{ value: "", label: "自动（随模型默认）" }],
      figId: "",
      sessionId: "",
    };
  }
  if (cleanPath === "/api/templates") {
    await _hydrateFromIdbOnce();
    const list = readJson(KEY_TPLS, []);
    const isSummary = String(path || "").includes("summary=1");
    const templates = isSummary
      ? list.map((t) => ({ ...t, items: undefined, itemCount: Array.isArray(t.items) ? t.items.length : 0, summaryOnly: true }))
      : list;
    return { ok: true, templates, favorites: readJson(KEY_FAVS, []) };
  }
  if (cleanPath === "/api/templates/item") {
    await _hydrateFromIdbOnce();
    const qStr = String(path || "").split("?")[1] || "";
    const tid = new URLSearchParams(qStr).get("id") || "";
    const hit = readJson(KEY_TPLS, []).find((t) => t.id === tid);
    return hit ? { ok: true, template: hit } : { ok: false, code: "ERR_NOT_FOUND", error: "未找到该模板" };
  }
  if (cleanPath === "/api/trace") {
    return { ok: true, lessons: [] };
  }
  return { ok: false, code: "ERR_PC_REQUIRED", error: "当前为手机离线独立模式，请在设置中连接同一 Wi-Fi 下的电脑端后使用此功能。" };
}

export async function offlineApiPost(path, body = {}) {
  const cleanPath = String(path || "").split("?")[0];
  const remoteHost = getRemoteHost();
  if (remoteHost) {
    const remoteRes = await callRemote("POST", path, body);
    if (remoteRes && remoteRes.code !== "ERR_NETWORK") return remoteRes;
  }

  await _hydrateFromIdbOnce();
  const { figs, scenes } = ensureLocalState();
  if (cleanPath === "/api/scene") {
    const fid = body.figId || figs[0].id;
    scenes[fid] = body.scene || emptyScene(fid);
    const ok = writeJson(KEY_SCENES, scenes);
    if (!ok) return { ok: false, code: "ERR_STORAGE_FULL", error: "离线存储空间已满，请先导出 SVG 备份。" };
    return { ok: true, saved: true, version: scenes[fid].version || 1 };
  }
  if (cleanPath === "/api/figures/new") {
    const id = `fig_mob_${Date.now().toString(36)}`;
    const fig = {
      id,
      name: String(body.name || "新建手机画布").slice(0, 40),
      fileName: `${id}.svg`,
      width: Number(body.width || 900),
      height: Number(body.height || 540),
      viewBox: `0 0 ${Number(body.width || 900)} ${Number(body.height || 540)}`,
      defs: "",
      passiveUnder: "",
      passiveOver: "",
      blocks: [],
    };
    figs.push(fig);
    const sc = emptyScene(id);
    scenes[id] = sc;
    writeJson(KEY_FIGS, figs);
    writeJson(KEY_SCENES, scenes);
    return { ok: true, figure: fig, scene: sc };
  }
  if (cleanPath === "/api/templates") {
    const list = readJson(KEY_TPLS, []);
    const item = { id: `utpl_${Date.now().toString(36)}`, name: String(body.name || "我的模板"), category: body.category || "个人", items: body.items || [], width: body.width || 900, height: body.height || 540 };
    list.unshift(item);
    writeJson(KEY_TPLS, list.slice(0, 40));
    return { ok: true, template: item, templates: list };
  }
  if (cleanPath === "/api/templates/delete") {
    const list = readJson(KEY_TPLS, []).filter((t) => t.id !== body.id);
    writeJson(KEY_TPLS, list);
    return { ok: true, templates: list };
  }
  if (cleanPath === "/api/icons/favorite") {
    const favs = new Set(readJson(KEY_FAVS, []));
    const id = String(body.iconId || "");
    if (favs.has(id)) favs.delete(id); else if (id) favs.add(id);
    const arr = Array.from(favs);
    writeJson(KEY_FAVS, arr);
    return { ok: true, favorites: arr };
  }
  if (cleanPath === "/api/ai/config") {
    return {
      ok: true,
      agyAvailable: false,
      model: String(body.model || ""),
      effort: String(body.effort || ""),
      models: [{ id: "", label: "跟随 Antigravity 默认" }],
      efforts: [{ value: "", label: "自动（随模型默认）" }],
      figId: String(body.figId || figs[0].id),
      sessionId: "",
    };
  }
  if (cleanPath === "/api/learn") {
    return { ok: true, saved: { project: 0, user_pref: 0, skill_proposal: 0 } };
  }
  return {
    ok: false,
    code: "ERR_PC_REQUIRED",
    error: "当前为手机离线独立模式：模板、图库、形状、文本框与 SVG/PNG 导出均已本地可用；Python 数据图表、LaTeX 公式、AI 共绘及 600 DPI / PPTX 导出请在设置中连接电脑端。",
  };
}

export async function renderSvgToPngBlobOffline(svgText, scale = 3) {
  const vb = /viewBox="([^"]+)"/.exec(svgText);
  let w = 900;
  let h = 540;
  if (vb) {
    const p = vb[1].trim().split(/[\s,]+/).map(Number);
    if (p.length === 4 && p[2] > 0 && p[3] > 0) { w = Math.round(p[2]); h = Math.round(p[3]); }
  }
  const svgBlob = new Blob([svgText], { type: "image/svg+xml;charset=utf-8" });
  const url = URL.createObjectURL(svgBlob);
  try {
    const img = await new Promise((resolve, reject) => {
      const el = new Image();
      el.onload = () => resolve(el);
      el.onerror = reject;
      el.src = url;
    });
    const canvas = document.createElement("canvas");
    canvas.width = Math.round(w * scale);
    canvas.height = Math.round(h * scale);
    const ctx = canvas.getContext("2d");
    ctx.fillStyle = "#ffffff";
    ctx.fillRect(0, 0, canvas.width, canvas.height);
    ctx.scale(scale, scale);
    ctx.drawImage(img, 0, 0, w, h);
    return await new Promise((resolve) => canvas.toBlob(resolve, "image/png"));
  } finally {
    URL.revokeObjectURL(url);
  }
}
