(() => {
  const api =
    typeof ImmersionExt !== "undefined"
      ? ImmersionExt
      : typeof browser !== "undefined"
        ? browser
        : typeof chrome !== "undefined"
          ? chrome
          : null;

  if (!api) {
    console.error("[immersion-tracker] content: no extension API");
    return;
  }

  // Settings must match popup: local only (webhook secret never goes to sync).
  const storage = api.storage && api.storage.local ? api.storage.local : null;
  const PAGE_SOURCE = "immersion-tracker-page-bridge";

  const DEFAULTS = {
    serverUrl: "http://127.0.0.1:8000",
    webhookSecret: "",
    threshold: 0.9,
    enabled: true,
    allowedViewers: "",
    channelMode: "all", // "all" | "allowlist"
    channelAllowlist: "",
    channelBlocklist: "",
    videoBlocklist: "",
    preferJapanese: true,
    languageUnknownPolicy: "log", // "log" | "skip"
    skipMusic: false,
    blockShorts: true,
    blockLive: true,
    minDurationSeconds: 60,
    /** Min content seconds actually advanced while playing (default 5 min). */
    minWatchedSeconds: 300,
    showStatusToast: true,
    trustedChannels: [],
    serverYoutubeRules: null,
  };

  const STATE = {
    videoId: null,
    maxRatio: 0,
    duration: 0,
    /** Accumulated content seconds (positive currentTime deltas while playing). */
    watchedContentSeconds: 0,
    lastSampleTime: null,
    lastSampleWallMs: null,
    reported: false,
    localStatus: "", // watching | pending | accepted | duplicate | error | rejected
    localReason: "",
    localKey: "",
    localLogId: null,
    title: "",
    channelId: "",
    canonicalChannelId: "",
    channelTitle: "",
    description: "",
    // Signed-in *viewer* only (never the video uploader)
    viewerChannelId: "",
    viewerHandle: "",
    viewerLoggedIn: null,
    viewerSource: "",
    // Media meta from page bridge / URL
    metaVideoId: "",
    language: "",
    languages: [],
    originalAudioLanguage: "",
    defaultAudioLanguage: "",
    asrLanguage: "",
    captionLanguages: [],
    languageConfidence: "",
    languageReason: "",
    isLiveNow: false,
    isLive: false,
    isLiveContent: false,
    isShort: false,
    category: "",
    metaSource: "",
    restorePending: false,
    lastProgressSentAt: 0,
    lastProgressRatio: 0,
  };

  let lastHref = location.href;

  function storageGet(defaults) {
    if (!storage) return Promise.resolve(defaults);
    try {
      const result = storage.get(defaults);
      if (result && typeof result.then === "function") return result;
      return new Promise((resolve) => storage.get(defaults, resolve));
    } catch (_) {
      return new Promise((resolve) => storage.get(defaults, resolve));
    }
  }

  function sendMessage(message) {
    try {
      const result = api.runtime.sendMessage(message);
      if (result && typeof result.then === "function") return result;
      return new Promise((resolve) => {
        api.runtime.sendMessage(message, (res) => {
          const err = api.runtime.lastError;
          if (err) resolve({ ok: false, error: err.message });
          else resolve(res);
        });
      });
    } catch (e) {
      return Promise.resolve({ ok: false, error: String(e) });
    }
  }

  function normAccount(value) {
    let v = String(value || "").trim();
    if (!v) return "";
    try {
      if (/%[0-9A-Fa-f]{2}/.test(v)) v = decodeURIComponent(v);
    } catch (_) {}
    if (/^uc[\w-]{20,}$/i.test(v)) return v.toLowerCase();
    const fold = (s) => s.replace(/[A-Za-z]+/g, (m) => m.toLowerCase());
    if (v.startsWith("@")) return "@" + fold(v.slice(1));
    if (!v.includes("/") && !v.includes(" ")) return "@" + fold(v);
    return v;
  }

  function parseList(raw) {
    if (!raw) return [];
    return String(raw)
      .split(/[\n,]+/)
      .map((s) => s.trim())
      .filter(Boolean);
  }

  function parseAccountList(raw) {
    return parseList(raw).map((s) => normAccount(s)).filter(Boolean);
  }

  function cleanRuleList(list) {
    if (!Array.isArray(list)) return [];
    const out = [];
    const seen = new Set();
    for (const item of list) {
      const raw =
        item && typeof item === "object"
          ? item.channel_id || item.channelId || item.id || ""
          : item;
      const v = String(raw || "").trim();
      if (!v) continue;
      const key = v.toLowerCase();
      if (seen.has(key)) continue;
      seen.add(key);
      out.push(v);
    }
    return out;
  }

  /**
   * Merge serverYoutubeRules snapshot (populated by background.js) with local
   * settings at evaluation time so server block/trust/filter updates — including
   * unblocks when removed from serverYoutubeRules — apply immediately.
   */
  function mergeServerRulesIntoCfg(cfg) {
    const out = Object.assign({}, cfg || {});
    const localTrusted = Array.isArray(out.trustedChannels)
      ? cleanRuleList(out.trustedChannels)
      : parseList(out.trustedChannels);
    const rules =
      out.serverYoutubeRules && typeof out.serverYoutubeRules === "object"
        ? out.serverYoutubeRules
        : null;
    if (!rules) {
      out.trustedChannels = localTrusted;
      return out;
    }
    const serverBlock = cleanRuleList(rules.channel_blocklist);
    const serverAllow = cleanRuleList(rules.channel_allowlist);
    const serverTrusted = cleanRuleList(rules.trusted_channels);
    const serverLearned = cleanRuleList(rules.learned_jp_channels);
    const blockedTokens = new Set(serverBlock.map((x) => normAccount(x)).filter(Boolean));
    const notBlocked = (x) => !blockedTokens.has(normAccount(x));

    out.channelBlocklist = cleanRuleList(
      parseList(out.channelBlocklist).concat(serverBlock)
    ).join("\n");
    if (serverAllow.length) {
      out.channelAllowlist = cleanRuleList(
        parseList(out.channelAllowlist).concat(serverAllow)
      )
        .filter(notBlocked)
        .join("\n");
    }
    out.trustedChannels = cleanRuleList(
      localTrusted.concat(serverTrusted, serverLearned)
    ).filter(notBlocked);
    if (rules.skip_music === true) out.skipMusic = true;
    if (rules.require_japanese === true) out.preferJapanese = true;
    return out;
  }

  function loadEffectiveConfig() {
    return storageGet(DEFAULTS).then((raw) => {
      toastPrefLoaded = true;
      toastEnabled = !raw || raw.showStatusToast !== false;
      if (!toastEnabled) dismissLoggedBadge();
      return mergeServerRulesIntoCfg(raw);
    });
  }

  function tokensFor(...parts) {
    const present = new Set();
    for (const p of parts) {
      const a = normAccount(p);
      if (!a) continue;
      present.add(a);
      if (a.startsWith("@")) present.add(a.slice(1));
      else present.add("@" + a);
    }
    return present;
  }

  function listMatches(list, ...ids) {
    if (!list.length) return false;
    const present = tokensFor(...ids);
    if (!present.size) return false;
    for (const token of list) {
      if (present.has(token)) return true;
      if (token.startsWith("@") && present.has(token.slice(1))) return true;
      if (!token.startsWith("@") && present.has("@" + token)) return true;
    }
    return false;
  }

  function viewerMatchesAllowlist(allowed, viewerChannelId, viewerHandle) {
    if (!allowed.length) return true;
    const present = tokensFor(viewerChannelId, viewerHandle);
    if (!present.size) return false;
    for (const token of allowed) {
      if (present.has(token)) return true;
      if (token.startsWith("@") && present.has(token.slice(1))) return true;
      if (!token.startsWith("@") && present.has("@" + token)) return true;
    }
    return false;
  }

  function channelMatchesList(list, channelId, channelTitle, channelHandle) {
    return listMatches(
      list,
      channelId,
      channelHandle || "",
      channelTitle && channelTitle.startsWith("@") ? channelTitle : ""
    );
  }

  function videoInBlocklist(list, videoId) {
    if (!list.length || !videoId) return false;
    const id = String(videoId).trim();
    return list.some((v) => String(v).trim() === id);
  }

  function getLangFilter() {
    return typeof ImmersionLangFilter !== "undefined" && ImmersionLangFilter
      ? ImmersionLangFilter
      : null;
  }

  function isShortsUrl(href) {
    try {
      return /\/shorts\//i.test(href || location.href);
    } catch (_) {
      return false;
    }
  }

  function hasJapaneseScript(text) {
    return /[\u3040-\u30ff\u3400-\u4dbf\u4e00-\u9fff]/.test(String(text || ""));
  }

  function normalizeLang(code) {
    const lf = getLangFilter();
    if (lf && typeof lf.normalizeLang === "function") return lf.normalizeLang(code);
    if (!code) return "";
    let c = String(code).trim().toLowerCase().replace(/_/g, "-");
    if (c === "jp") c = "ja";
    return c.split("-")[0] || "";
  }

  function resolveChannelId(domMeta) {
    if (STATE.canonicalChannelId && /^UC[\w-]{22}$/.test(STATE.canonicalChannelId)) {
      return STATE.canonicalChannelId;
    }
    if (STATE.channelId && /^UC[\w-]{22}$/.test(STATE.channelId)) {
      return STATE.channelId;
    }
    if (domMeta && domMeta.channelId && /^UC[\w-]{22}$/.test(domMeta.channelId)) {
      return domMeta.channelId;
    }
    return (domMeta && domMeta.channelId) || STATE.channelId || "";
  }

  function classifyCurrentVideo(meta, cfg) {
    const title = (meta && meta.title) || STATE.title || "";
    const channelTitle = (meta && meta.channelTitle) || STATE.channelTitle || "";
    const channelId = resolveChannelId(meta);
    const channelHandle =
      meta && meta.channelId && String(meta.channelId).startsWith("@")
        ? String(meta.channelId)
        : "";
    const lf = getLangFilter();
    if (lf && typeof lf.classifyVideoLanguage === "function") {
      return lf.classifyVideoLanguage(
        {
          originalAudioLanguage: STATE.originalAudioLanguage,
          defaultAudioLanguage: STATE.defaultAudioLanguage,
          asrLanguage: STATE.asrLanguage,
          title,
          channelTitle,
          channelId,
          channelHandle,
          description: STATE.description,
        },
        {
          trustedChannels: (cfg && cfg.trustedChannels) || [],
          allowlistedChannels: parseAccountList(cfg && cfg.channelAllowlist),
        }
      );
    }
    const lang = normalizeLang(
      STATE.originalAudioLanguage || STATE.defaultAudioLanguage || STATE.asrLanguage || STATE.language
    );
    if (lang) {
      return {
        language: lang,
        confidence: lang === "ja" ? "high" : "non_ja",
        reason: "audio:" + lang,
      };
    }
    if (hasJapaneseScript(title)) {
      return { language: "ja", confidence: "medium", reason: "title:kana" };
    }
    return { language: "", confidence: "unknown", reason: "unknown" };
  }

  /**
   * Returns skip reason string, or null if this watch may be logged.
   */
  function evaluateFilters(cfg, ctx) {
    if (cfg.enabled === false) return "extension off";

    const allowedViewers = parseAccountList(cfg.allowedViewers);
    if (
      allowedViewers.length &&
      !viewerMatchesAllowlist(allowedViewers, ctx.viewerChannelId, ctx.viewerHandle)
    ) {
      return "viewer not allowed";
    }

    const videoBlock = parseList(cfg.videoBlocklist);
    if (videoInBlocklist(videoBlock, ctx.videoId)) return "video blocked";

    const blocklist = parseAccountList(cfg.channelBlocklist);
    if (channelMatchesList(blocklist, ctx.channelId, ctx.channelTitle, ctx.channelHandle)) {
      return "channel blocked";
    }

    const mode = cfg.channelMode === "allowlist" ? "allowlist" : "all";
    const allowlist = parseAccountList(cfg.channelAllowlist);
    if (mode === "allowlist") {
      if (!allowlist.length) return "channel allowlist empty";
      if (!ctx.channelId && !ctx.channelTitle && !ctx.channelHandle) return "channel unknown";
      if (!channelMatchesList(allowlist, ctx.channelId, ctx.channelTitle, ctx.channelHandle)) {
        return "channel not on allowlist";
      }
    }

    if (cfg.blockShorts !== false && ctx.isShorts) return "Shorts off";
    // Block live broadcasts ONLY when currently live (never archived DVR VODs!)
    if (cfg.blockLive !== false && ctx.isLiveNow) return "Live off";

    const lf = getLangFilter();
    const isMusic =
      lf && typeof lf.isMusicCategory === "function"
        ? lf.isMusicCategory({ category: ctx.category })
        : String(ctx.category || "").trim().toLowerCase() === "music";
    if (cfg.skipMusic === true && isMusic) return "music category";

    const minDur = Number(cfg.minDurationSeconds);
    if (
      Number.isFinite(minDur) &&
      minDur > 0 &&
      ctx.durationSeconds > 0 &&
      ctx.durationSeconds < minDur
    ) {
      return "too short (<" + minDur + "s)";
    }

    if (cfg.preferJapanese !== false) {
      const res = ctx.langResult || classifyCurrentVideo(ctx, cfg);
      if (res.confidence === "non_ja" || (res.language && res.language !== "ja")) {
        return "language: " + (res.language || "non_ja");
      }
      if (res.language !== "ja") {
        if (res.confidence === "low") {
          return "language: " + (res.reason || "low");
        }
        const policy = cfg.languageUnknownPolicy === "skip" ? "skip" : "log";
        if (policy === "skip") return "language: unknown";
      }
    }

    return null;
  }

  function getVideoId() {
    try {
      const u = new URL(location.href);
      if (u.pathname === "/watch") return u.searchParams.get("v");
      const m = u.pathname.match(/\/(?:shorts|live)\/([^/?#]+)/i);
      if (m) return m[1];
    } catch (_) {}
    return null;
  }

  function getMeta() {
    const titleEl =
      document.querySelector("h1.ytd-watch-metadata yt-formatted-string") ||
      document.querySelector("h1.title") ||
      document.querySelector("yt-formatted-string.style-scope.ytd-watch-metadata") ||
      document.querySelector("h2.slim-video-information-title");
    const title =
      (titleEl && titleEl.textContent && titleEl.textContent.trim()) ||
      document.title.replace(/ - YouTube$/, "").trim();

    let channelId = "";
    let channelTitle = "";
    const channelLink =
      document.querySelector("ytd-video-owner-renderer a[href*='/@']") ||
      document.querySelector("ytd-video-owner-renderer a[href*='/channel/']") ||
      document.querySelector("#channel-name a") ||
      document.querySelector("a.ytp-title-channel-name") ||
      document.querySelector("a.slim-owner-channel-name");
    if (channelLink) {
      channelTitle = (channelLink.textContent || "").trim();
      const href = channelLink.getAttribute("href") || "";
      const cm = href.match(/\/channel\/([^/?]+)/);
      if (cm) channelId = cm[1];
      else {
        const hm = href.match(/\/@([^/?]+)/);
        if (hm) channelId = "@" + decodeHandlePart(hm[1]);
      }
    }
    return { title, channelId, channelTitle };
  }

  function isUploaderOrContentContext(el) {
    if (!el || !el.closest) return true;
    return !!(
      el.closest("ytd-video-owner-renderer") ||
      el.closest("#owner") ||
      el.closest("#upload-info") ||
      el.closest("ytd-watch-metadata") ||
      el.closest("ytd-video-meta-block") ||
      el.closest("ytd-video-secondary-info-renderer") ||
      el.closest("ytd-reel-player-header-renderer") ||
      el.closest("ytd-channel-renderer") ||
      el.closest("ytd-grid-video-renderer") ||
      el.closest("ytd-rich-item-renderer") ||
      el.closest("ytd-compact-video-renderer") ||
      el.closest("ytd-playlist-panel-video-renderer") ||
      el.closest("ytd-video-renderer") ||
      el.closest("ytd-channel-name") ||
      el.closest("#channel-name") ||
      el.closest("ytd-comment-renderer") ||
      el.closest("ytd-comment-view-model")
    );
  }

  function decodeHandlePart(raw) {
    if (!raw) return "";
    let s = String(raw).trim();
    try {
      if (/%[0-9A-Fa-f]{2}/.test(s)) s = decodeURIComponent(s);
    } catch (_) {}
    return s;
  }

  function extractChannelFromHref(href) {
    if (!href) return { channelId: "", handle: "" };
    const cm = href.match(/\/channel\/(UC[\w-]{22})/);
    if (cm) return { channelId: cm[1], handle: "" };
    const hm = href.match(/\/@([^/?#]+)/);
    if (hm) return { channelId: "", handle: "@" + decodeHandlePart(hm[1]) };
    return { channelId: "", handle: "" };
  }

  function detectViewerFromDom() {
    if (STATE.viewerChannelId && STATE.viewerHandle) return;

    const YOUR_CHANNEL = /your channel|あなたのチャンネル|我的頻道|我的频道|내 채널|ваш канал/i;

    const avatarRoots = document.querySelectorAll(
      "#avatar-btn, button#avatar-btn, ytd-topbar-menu-button-renderer#button, ytd-topbar-menu-button-renderer"
    );
    for (const root of avatarRoots) {
      if (isUploaderOrContentContext(root)) continue;
      const links = root.querySelectorAll('a[href*="/channel/UC"], a[href*="/@"]');
      for (const a of links) {
        if (isUploaderOrContentContext(a)) continue;
        const { channelId, handle } = extractChannelFromHref(a.getAttribute("href") || "");
        if (channelId && !STATE.viewerChannelId) {
          STATE.viewerChannelId = channelId;
          STATE.viewerSource = STATE.viewerSource || "dom-avatar";
        }
        if (handle && !STATE.viewerHandle) {
          STATE.viewerHandle = handle;
          STATE.viewerSource = STATE.viewerSource || "dom-avatar";
        }
      }
    }

    const guideEntries = document.querySelectorAll("ytd-guide-entry-renderer");
    for (const entry of guideEntries) {
      const label = (entry.textContent || "").trim();
      if (!YOUR_CHANNEL.test(label)) continue;
      const a = entry.querySelector('a[href*="/channel/UC"], a[href*="/@"]');
      if (!a || isUploaderOrContentContext(a)) continue;
      const { channelId, handle } = extractChannelFromHref(a.getAttribute("href") || "");
      if (channelId && !STATE.viewerChannelId) {
        STATE.viewerChannelId = channelId;
        STATE.viewerSource = STATE.viewerSource || "dom-guide-your-channel";
      }
      if (handle && !STATE.viewerHandle) {
        STATE.viewerHandle = handle;
        STATE.viewerSource = STATE.viewerSource || "dom-guide-your-channel";
      }
    }
  }

  function rejectIfLooksLikeUploader() {
    if (STATE.viewerSource === "ytcfg") return;
    const uploader = STATE.channelId || getMeta().channelId || "";
    const upNorm = normAccount(uploader);
    if (!upNorm) return;
    if (STATE.viewerChannelId && normAccount(STATE.viewerChannelId) === upNorm) {
      console.warn(
        "[immersion-tracker] ignoring viewer id that matches video uploader",
        STATE.viewerChannelId
      );
      STATE.viewerChannelId = "";
      STATE.viewerSource = "";
    }
    if (STATE.viewerHandle && normAccount(STATE.viewerHandle) === upNorm) {
      console.warn(
        "[immersion-tracker] ignoring viewer handle that matches video uploader",
        STATE.viewerHandle
      );
      STATE.viewerHandle = "";
    }
  }

  function getViewer() {
    detectViewerFromDom();
    const meta = getMeta();
    const resolvedCid = resolveChannelId(meta);
    if (resolvedCid) STATE.channelId = resolvedCid;
    if (!STATE.channelTitle && meta.channelTitle) STATE.channelTitle = meta.channelTitle;
    rejectIfLooksLikeUploader();
    return {
      viewerChannelId: STATE.viewerChannelId || "",
      viewerHandle: STATE.viewerHandle || "",
      source: STATE.viewerSource || "",
      uploaderChannelId: STATE.channelId || "",
      uploaderTitle: STATE.channelTitle || "",
    };
  }

  function applyLocalEntry(entry, fallbackReason) {
    if (!entry) return;
    STATE.localStatus = entry.status || "";
    STATE.localKey = entry.key || "";
    STATE.localLogId = entry.logId != null ? entry.logId : null;
    if (entry.serverReason || entry.lastError) {
      STATE.localReason = String(entry.serverReason || entry.lastError);
    } else if (fallbackReason) {
      STATE.localReason = String(fallbackReason);
    } else if (entry.status === "accepted" || entry.status === "duplicate") {
      STATE.localReason = "";
    }
    if (Number(entry.maxRatio) > STATE.maxRatio) {
      STATE.maxRatio = Number(entry.maxRatio) || 0;
    }
    if (Number(entry.watchedSeconds) > STATE.watchedContentSeconds) {
      STATE.watchedContentSeconds = Number(entry.watchedSeconds) || 0;
    }
    if (Number(entry.durationSeconds) > 0 && !STATE.duration) {
      STATE.duration = Number(entry.durationSeconds);
    }
    if (entry.title && !STATE.title) STATE.title = entry.title;
    if (entry.channelId && !STATE.channelId) STATE.channelId = entry.channelId;
    if (entry.channelTitle && !STATE.channelTitle) {
      STATE.channelTitle = entry.channelTitle;
    }
    // Already queued or delivered once — don't re-send (rejected can be retried after filter changes)
    if (
      entry.status === "accepted" ||
      entry.status === "duplicate" ||
      entry.status === "pending" ||
      entry.status === "error" ||
      entry.status === "ready"
    ) {
      STATE.reported = true;
    }
    updateLoggedBadge();
  }

  const TOAST_NORMAL_MS = 4000;
  const TOAST_ERROR_MS = 8000;
  const TOAST_FADE_MS = 250;
  let toastEnabled = true;
  let toastPrefLoaded = false;
  let toastFadeTimer = null;
  let toastHideTimer = null;
  let toastHovered = false;
  let toastFocused = false;
  let toastTimerStartedAt = 0;
  let toastRemainingMs = 0;
  let toastMsgEl = null;
  let toastDismissBtn = null;

  function prefersReducedMotion() {
    try {
      return !!(
        typeof window !== "undefined" &&
        window &&
        typeof window.matchMedia === "function" &&
        window.matchMedia("(prefers-reduced-motion: reduce)").matches
      );
    } catch (_) {
      return false;
    }
  }

  function getToastMountParent() {
    return (
      document.fullscreenElement ||
      document.webkitFullscreenElement ||
      document.documentElement ||
      document.body
    );
  }

  function mountBadgeInCurrentRoot(el) {
    if (!el) return;
    const target = getToastMountParent();
    if (!target || typeof target.appendChild !== "function") return;
    if (el.parentNode !== target && el.parentElement !== target) {
      target.appendChild(el);
    }
  }

  function clearToastTimers() {
    if (toastFadeTimer != null) {
      clearTimeout(toastFadeTimer);
      toastFadeTimer = null;
    }
    if (toastHideTimer != null) {
      clearTimeout(toastHideTimer);
      toastHideTimer = null;
    }
  }

  function dismissLoggedBadge() {
    clearToastTimers();
    toastHovered = false;
    toastFocused = false;
    toastRemainingMs = 0;
    const existing = document.getElementById("immersion-tracker-badge");
    if (existing) {
      existing.style.opacity = "0";
      existing.style.visibility = "hidden";
      existing.style.pointerEvents = "none";
      existing.hidden = true;
      if (toastMsgEl) toastMsgEl.textContent = "";
    }
  }

  function scheduleToastFade(remainingMs) {
    clearToastTimers();
    const el = document.getElementById("immersion-tracker-badge");
    if (!el || el.hidden) return;
    toastRemainingMs = Math.max(0, Number(remainingMs) || 0);
    if (toastHovered || toastFocused) return;
    toastTimerStartedAt = Date.now();
    const reduced = prefersReducedMotion();
    if (reduced) {
      toastHideTimer = setTimeout(() => {
        toastHideTimer = null;
        toastRemainingMs = 0;
        el.style.opacity = "0";
        el.style.visibility = "hidden";
        el.style.pointerEvents = "none";
        el.hidden = true;
        if (toastMsgEl) toastMsgEl.textContent = "";
      }, toastRemainingMs);
      return;
    }
    const fadeDelay = Math.max(0, toastRemainingMs - TOAST_FADE_MS);
    toastFadeTimer = setTimeout(() => {
      toastFadeTimer = null;
      el.style.opacity = "0";
      toastHideTimer = setTimeout(() => {
        toastHideTimer = null;
        toastRemainingMs = 0;
        el.style.visibility = "hidden";
        el.style.pointerEvents = "none";
        el.hidden = true;
        if (toastMsgEl) toastMsgEl.textContent = "";
      }, TOAST_FADE_MS);
    }, fadeDelay);
  }

  function pauseToastFade() {
    if (toastFadeTimer != null || toastHideTimer != null) {
      const elapsed = Math.max(0, Date.now() - toastTimerStartedAt);
      toastRemainingMs = Math.max(TOAST_FADE_MS + 250, toastRemainingMs - elapsed);
      clearToastTimers();
    }
    const el = document.getElementById("immersion-tracker-badge");
    if (el && !el.hidden) {
      el.style.opacity = "1";
    }
  }

  function resumeToastFade() {
    if (toastHovered || toastFocused) return;
    const el = document.getElementById("immersion-tracker-badge");
    if (!el || el.hidden) return;
    scheduleToastFade(toastRemainingMs > 0 ? toastRemainingMs : TOAST_NORMAL_MS);
  }

  function formatRejectedToast(reason) {
    const r = String(reason || "").trim();
    const lower = r.toLowerCase();
    if (!r) return "LiT · Rejected — open popup";
    if (lower.includes("non_japanese") || lower.includes("non-japanese")) {
      return "LiT · Rejected: non-Japanese";
    }
    if (lower.includes("music_category") || lower.includes("music category")) {
      return "LiT · Rejected: Music category";
    }
    if (lower.includes("channel_blocked") || lower.includes("channel blocked")) {
      return "LiT · Rejected: channel blocked";
    }
    if (
      lower.includes("channel_not_allowlisted") ||
      lower.includes("channel_unknown_with_allowlist")
    ) {
      return "LiT · Rejected: channel not allowed";
    }
    if (
      lower.includes("viewer_not_allowlisted") ||
      lower.includes("viewer_unknown_with_allowlist")
    ) {
      return "LiT · Rejected: viewer not allowed";
    }
    if (lower.includes("below_min_watched")) {
      return "LiT · Rejected: under min watch";
    }
    if (lower.includes("below_threshold")) {
      return "LiT · Rejected: under threshold";
    }
    const httpMatch = lower.match(/http_(\d{3})|\b(401|403|4\d\d|5\d\d)\b/);
    if (httpMatch) {
      const code = httpMatch[1] || httpMatch[2];
      return "LiT · Rejected (" + code + ") — open popup";
    }
    const clean = r.replace(/_/g, " ");
    return "LiT · Rejected: " + (clean.length > 28 ? clean.slice(0, 27) + "…" : clean);
  }

  function formatErrorToast(reason) {
    const r = String(reason || "").trim();
    const lower = r.toLowerCase();
    const httpMatch = lower.match(/http_(\d{3})|\b(401|403|4\d\d|5\d\d)\b/);
    if (httpMatch) {
      const code = httpMatch[1] || httpMatch[2];
      return "LiT · Log error (" + code + ") — open popup";
    }
    if (/offline|network|econn|fetch|timeout/i.test(lower)) {
      return "LiT · Log error (offline) — open popup";
    }
    return "LiT · Log error — open popup";
  }

  function buildToastDescriptor() {
    const st = STATE.localStatus || "";
    const reason = STATE.localReason || "";
    if (st === "accepted" || st === "duplicate") {
      let text = "LiT · Already logged";
      if (st !== "duplicate") {
        const durSec = Number(STATE.duration) || Number(STATE.watchedContentSeconds) || 0;
        const minText =
          durSec >= 60
            ? " " + Math.round(durSec / 60) + " min"
            : durSec > 0
              ? " " + Math.round(durSec) + "s"
              : "";
        text = "LiT · Logged" + minText;
      }
      return {
        text,
        bg: "#14532d",
        border: "#34d399",
        fg: "#ecfdf5",
        isError: false,
      };
    }
    if (st === "pending" || st === "ready") {
      const offline = /offline|network|econn|fetch|queued_offline/i.test(reason);
      return {
        text: offline ? "LiT · Queued offline" : "LiT · Queued…",
        bg: "#78350f",
        border: "#fbbf24",
        fg: "#fffbeb",
        isError: false,
      };
    }
    if (st === "rejected") {
      return {
        text: formatRejectedToast(reason),
        bg: "#881337",
        border: "#fb7185",
        fg: "#fff1f2",
        isError: true,
      };
    }
    if (st === "error") {
      return {
        text: formatErrorToast(reason),
        bg: "#881337",
        border: "#fb7185",
        fg: "#fff1f2",
        isError: true,
      };
    }
    if (STATE.reported) {
      const durSec = Number(STATE.duration) || Number(STATE.watchedContentSeconds) || 0;
      const minText =
        durSec >= 60
          ? " " + Math.round(durSec / 60) + " min"
          : durSec > 0
            ? " " + Math.round(durSec) + "s"
            : "";
      return {
        text: "LiT · Logged" + minText,
        bg: "#14532d",
        border: "#34d399",
        fg: "#ecfdf5",
        isError: false,
      };
    }
    return null;
  }

  /** On-page auto-fading toast so you can see logged / pending without opening the popup. */
  function ensureLoggedBadge() {
    let el = document.getElementById("immersion-tracker-badge");
    if (el) {
      mountBadgeInCurrentRoot(el);
      return el;
    }
    const reduced = prefersReducedMotion();
    el = document.createElement("div");
    el.id = "immersion-tracker-badge";
    el.setAttribute("role", "status");
    el.setAttribute("aria-live", "polite");
    el.setAttribute("aria-atomic", "true");
    el.tabIndex = -1;
    el.title = "Click to dismiss";
    el.hidden = true;
    Object.assign(el.style, {
      position: "fixed",
      top: "72px",
      right: "12px",
      zIndex: "2147483646",
      display: "inline-flex",
      visibility: "hidden",
      alignItems: "center",
      gap: "4px",
      padding: "4px 6px 4px 12px",
      borderRadius: "999px",
      border: "1px solid #313f59",
      fontFamily: '"IBM Plex Sans", "Segoe UI", system-ui, sans-serif',
      fontSize: "12px",
      fontWeight: "700",
      letterSpacing: "0.01em",
      boxShadow: "0 4px 16px rgba(0,0,0,0.45)",
      pointerEvents: "none",
      cursor: "pointer",
      opacity: "0",
      transition: reduced ? "opacity 0ms" : "opacity " + TOAST_FADE_MS + "ms ease",
      maxWidth: "min(340px, 85vw)",
      whiteSpace: "nowrap",
      overflow: "hidden",
    });

    toastMsgEl = document.createElement("span");
    toastMsgEl.id = "immersion-tracker-badge-msg";
    Object.assign(toastMsgEl.style, {
      overflow: "hidden",
      textOverflow: "ellipsis",
      whiteSpace: "nowrap",
    });

    toastDismissBtn = document.createElement("button");
    toastDismissBtn.id = "immersion-tracker-badge-dismiss";
    toastDismissBtn.type = "button";
    toastDismissBtn.setAttribute("aria-label", "Dismiss notification");
    toastDismissBtn.title = "Dismiss notification";
    toastDismissBtn.textContent = "×";
    Object.assign(toastDismissBtn.style, {
      appearance: "none",
      border: "none",
      background: "rgba(255,255,255,0.16)",
      color: "inherit",
      borderRadius: "999px",
      minWidth: "24px",
      minHeight: "24px",
      width: "24px",
      height: "24px",
      padding: "0",
      marginLeft: "4px",
      display: "inline-flex",
      alignItems: "center",
      justifyContent: "center",
      fontSize: "14px",
      fontWeight: "700",
      lineHeight: "1",
      cursor: "pointer",
      flexShrink: "0",
    });

    if (typeof toastDismissBtn.addEventListener === "function") {
      toastDismissBtn.addEventListener("click", (e) => {
        if (e && typeof e.stopPropagation === "function") e.stopPropagation();
        dismissLoggedBadge();
      });
      toastDismissBtn.addEventListener("keydown", (e) => {
        if (e && e.key === "Escape") {
          if (typeof e.preventDefault === "function") e.preventDefault();
          dismissLoggedBadge();
        }
      });
    }

    el.appendChild(toastMsgEl);
    el.appendChild(toastDismissBtn);

    if (typeof el.addEventListener === "function") {
      el.addEventListener("click", dismissLoggedBadge);
      el.addEventListener("mouseenter", () => {
        toastHovered = true;
        pauseToastFade();
      });
      el.addEventListener("mouseleave", () => {
        toastHovered = false;
        resumeToastFade();
      });
      el.addEventListener("focusin", () => {
        toastFocused = true;
        pauseToastFade();
      });
      el.addEventListener("focusout", () => {
        toastFocused = false;
        resumeToastFade();
      });
      el.addEventListener("keydown", (e) => {
        if (e && e.key === "Escape") {
          if (typeof e.preventDefault === "function") e.preventDefault();
          dismissLoggedBadge();
        }
      });
    }

    mountBadgeInCurrentRoot(el);
    return el;
  }

  function updateLoggedBadge() {
    clearToastTimers();
    if (!toastPrefLoaded || !toastEnabled || !STATE.videoId) {
      dismissLoggedBadge();
      return;
    }
    const desc = buildToastDescriptor();
    if (!desc) {
      dismissLoggedBadge();
      return;
    }
    const el = ensureLoggedBadge();
    mountBadgeInCurrentRoot(el);
    const reduced = prefersReducedMotion();
    el.style.transition = reduced ? "opacity 0ms" : "opacity " + TOAST_FADE_MS + "ms ease";
    el.style.background = desc.bg;
    el.style.borderColor = desc.border;
    el.style.color = desc.fg;
    el.hidden = false;
    el.style.display = "inline-flex";
    el.style.visibility = "visible";
    el.style.pointerEvents = "auto";
    el.style.opacity = "1";
    if (toastMsgEl) {
      toastMsgEl.textContent = desc.text;
    } else {
      el.textContent = desc.text;
    }
    el.setAttribute("data-message", desc.text);

    const lingerMs = desc.isError ? TOAST_ERROR_MS : TOAST_NORMAL_MS;
    scheduleToastFade(lingerMs);
  }

  /**
   * Accrue real content watch time from positive currentTime deltas.
   * Scales max accepted delta by playbackRate and elapsed wall-clock time so
   * 1.25x–2x speed-watching accumulates accurately while forward seeks are rejected.
   */
  function sampleWatchTime(video) {
    if (!video || !isFinite(video.currentTime)) return;
    const t = video.currentTime;
    const nowMs = Date.now();
    if (STATE.lastSampleTime != null && !video.paused && !video.ended) {
      const d = t - STATE.lastSampleTime;
      const rate = Math.max(0.5, Math.min(4, Number(video.playbackRate) || 1));
      const elapsedWallSec =
        STATE.lastSampleWallMs != null
          ? Math.min(15, Math.max(0.25, (nowMs - STATE.lastSampleWallMs) / 1000))
          : 2;
      const maxDelta = Math.max(2.5, elapsedWallSec * rate * 1.45);
      if (d > 0 && d <= maxDelta) {
        STATE.watchedContentSeconds += d;
      }
    }
    STATE.lastSampleTime = t;
    STATE.lastSampleWallMs = nowMs;
  }

  /**
   * True content watch seconds accrued while actually playing (anti-scrub floor).
   * Forward seeks are rejected by sampleWatchTime(), so seeking to 95% cannot
   * satisfy minWatchedSeconds without real playback.
   */
  function effectiveWatchedSeconds(duration) {
    const raw = Math.max(0, Number(STATE.watchedContentSeconds) || 0);
    return duration > 0 ? Math.min(duration, raw) : raw;
  }

  function restoreLocalForVideo(id) {
    STATE.restorePending = true;
    sendMessage({ type: "LOCAL_LOG_STATUS", videoId: id })
      .then((res) => {
        if (res && res.ok && res.entry && STATE.videoId === id) {
          applyLocalEntry(res.entry);
          console.info(
            "[immersion-tracker] restored local state",
            id,
            res.entry.status,
            Math.round((res.entry.maxRatio || 0) * 100) + "%"
          );
        }
      })
      .finally(() => {
        if (STATE.videoId === id) STATE.restorePending = false;
      });
  }

  function persistProgress(force) {
    if (!STATE.videoId) return;
    const now = Date.now();
    const ratio = STATE.maxRatio || 0;
    if (
      !force &&
      now - STATE.lastProgressSentAt < 4000 &&
      Math.abs(ratio - STATE.lastProgressRatio) < 0.03 &&
      ratio < 0.9
    ) {
      return;
    }
    STATE.lastProgressSentAt = now;
    STATE.lastProgressRatio = ratio;
    const meta = getMeta();
    const watched = effectiveWatchedSeconds(STATE.duration || 0);
    const viewer = getViewer();
    sendMessage({
      type: "YOUTUBE_PROGRESS",
      patch: {
        videoId: STATE.videoId,
        title: meta.title || STATE.title || STATE.videoId,
        channelId: resolveChannelId(meta),
        channelTitle: meta.channelTitle || STATE.channelTitle || "",
        url: location.href,
        durationSeconds: STATE.duration || 0,
        maxRatio: ratio,
        watchedSeconds: watched,
        force: !!force,
        viewerChannelId: viewer.viewerChannelId || STATE.viewerChannelId || "",
        viewerHandle: viewer.viewerHandle || STATE.viewerHandle || "",
      },
    }).then((res) => {
      if (res && res.entry && STATE.videoId === res.entry.videoId) {
        STATE.localStatus = res.entry.status || STATE.localStatus;
        STATE.localKey = res.entry.key || STATE.localKey;
        // Terminal once-ever — stop re-queueing
        if (
          res.entry.status === "accepted" ||
          res.entry.status === "duplicate" ||
          res.already
        ) {
          STATE.reported = true;
        }
      }
    });
  }

  function resetForVideo(id) {
    STATE.videoId = id;
    STATE.maxRatio = 0;
    STATE.duration = 0;
    STATE.watchedContentSeconds = 0;
    STATE.lastSampleTime = null;
    STATE.lastSampleWallMs = null;
    STATE.reported = false;
    STATE.localStatus = "";
    STATE.localReason = "";
    STATE.localKey = "";
    STATE.localLogId = null;
    STATE.metaVideoId = "";
    STATE.language = "";
    STATE.languages = [];
    STATE.originalAudioLanguage = "";
    STATE.defaultAudioLanguage = "";
    STATE.asrLanguage = "";
    STATE.captionLanguages = [];
    STATE.languageConfidence = "";
    STATE.languageReason = "";
    STATE.isLiveNow = false;
    STATE.isLive = false;
    STATE.isLiveContent = false;
    STATE.isShort = false;
    STATE.category = "";
    STATE.description = "";
    STATE.canonicalChannelId = "";
    STATE.metaSource = "";
    STATE.lastProgressSentAt = 0;
    STATE.lastProgressRatio = 0;
    const meta = getMeta();
    STATE.title = meta.title;
    STATE.channelId = meta.channelId;
    STATE.channelTitle = meta.channelTitle;
    updateLoggedBadge();
    restoreLocalForVideo(id);
  }

  function buildFilterContext(meta, durationSeconds, cfg) {
    const viewer = getViewer();
    const channelId = resolveChannelId(meta);
    const channelHandle =
      meta && meta.channelId && String(meta.channelId).startsWith("@")
        ? String(meta.channelId)
        : "";
    const lf = getLangFilter();
    const isShorts =
      lf && typeof lf.isShortVideo === "function"
        ? lf.isShortVideo({ url: location.href, isShort: STATE.isShort })
        : isShortsUrl(location.href) || !!STATE.isShort;
    const langResult = classifyCurrentVideo(meta, cfg);
    STATE.languageConfidence = langResult.confidence || "";
    STATE.languageReason = langResult.reason || "";
    return {
      videoId: STATE.videoId || getVideoId() || "",
      title: (meta && meta.title) || STATE.title || "",
      channelId,
      channelHandle,
      channelTitle: (meta && meta.channelTitle) || STATE.channelTitle || "",
      viewerChannelId: viewer.viewerChannelId,
      viewerHandle: viewer.viewerHandle,
      durationSeconds: durationSeconds || STATE.duration || 0,
      isShorts,
      isLiveNow: !!STATE.isLiveNow,
      isLive: !!STATE.isLiveNow,
      isLiveContent: !!STATE.isLiveContent,
      category: STATE.category || "",
      language: langResult.language || "",
      languageConfidence: langResult.confidence || "",
      languageReason: langResult.reason || "",
      langResult,
      languages: STATE.languages || [],
    };
  }

  function reportIfNeeded(video) {
    if (STATE.reported || !STATE.videoId || STATE.restorePending) return;
    const duration = video.duration;
    if (!duration || !isFinite(duration) || duration <= 0) return;

    STATE.duration = duration;
    const instantaneous = video.currentTime / duration;
    if (instantaneous > STATE.maxRatio) {
      const jump = instantaneous - STATE.maxRatio;
      if (jump <= 0.35 || STATE.maxRatio >= 0.5 || video.ended) {
        STATE.maxRatio = instantaneous;
      }
    }

    // Always keep progress durable (survives extension reload)
    persistProgress(false);

    loadEffectiveConfig().then((cfg) => {
      if (cfg.enabled === false) return;
      const thr = typeof cfg.threshold === "number" ? cfg.threshold : 0.9;
      const minWatched =
        cfg.minWatchedSeconds != null && cfg.minWatchedSeconds !== ""
          ? Number(cfg.minWatchedSeconds)
          : 300;
      const ratio = STATE.maxRatio;
      if (ratio < thr && video.ended !== true) return;
      const finalRatio = video.ended && ratio >= 0.5 ? Math.max(ratio, 0.99) : ratio;
      if (finalRatio < thr) return;

      const watched = effectiveWatchedSeconds(duration);
      // Require both ≥ threshold % and ≥ min watch time (default 5 min)
      if (Number.isFinite(minWatched) && minWatched > 0 && watched < minWatched) {
        return;
      }
      if (STATE.reported) return;

      const meta = getMeta();
      const ctx = buildFilterContext(meta, duration, cfg);
      const skip = evaluateFilters(cfg, ctx);
      if (skip) {
        console.info("[immersion-tracker] skip:", skip, ctx);
        // Still persist that we hit threshold so popup can show "ready but filtered"
        persistProgress(true);
        return;
      }

      // Mark reported immediately so we don't double-queue; local store is source of truth
      STATE.reported = true;
      STATE.localStatus = "pending";
      STATE.localReason = "";
      updateLoggedBadge();
      const payload = {
        video_id: STATE.videoId,
        title: ctx.title || STATE.videoId,
        channel_id: ctx.channelId || "",
        channel_title: ctx.channelTitle || "",
        duration_seconds: duration,
        watched_seconds: Math.min(duration, watched),
        ratio: finalRatio,
        url: location.href,
        finished_at: new Date().toISOString(),
        viewer_channel_id: ctx.viewerChannelId || "",
        viewer_handle: ctx.viewerHandle || "",
      };
      if (ctx.language) payload.detected_language = ctx.language;
      if (ctx.languageConfidence) payload.language_confidence = ctx.languageConfidence;
      if (ctx.languageReason) payload.language_reason = ctx.languageReason;
      if (ctx.category) payload.category = ctx.category;
      if (ctx.isShorts) payload.is_short = true;

      sendMessage({ type: "YOUTUBE_COMPLETE", payload, config: cfg }).then((res) => {
        console.info("[immersion-tracker] report result", res);
        const fallbackReason =
          (res && res.body && res.body.reason) ||
          (res && res.error) ||
          "";
        if (res && res.entry) {
          applyLocalEntry(res.entry, fallbackReason);
        }
        if (!res || res.ok === false) {
          const reason =
            (res && res.entry && (res.entry.serverReason || res.entry.lastError)) ||
            fallbackReason;
          // Permanent rejects stay reported; network/transient stay reported too
          // (background retries). Only clear if we never enqueued.
          if (reason === "extension_disabled" || reason === "no_video_id") {
            STATE.reported = false;
            STATE.localStatus = "";
            STATE.localReason = "";
          } else if (
            typeof reason === "string" &&
            reason.startsWith("below_min_watched")
          ) {
            // Can still earn more watch time — allow re-queue later
            STATE.reported = false;
            STATE.localStatus = "";
            STATE.localReason = "";
          } else if (res && res.entry) {
            STATE.reported = true;
            STATE.localStatus = res.entry.status || "error";
            STATE.localReason = String(reason || "");
          } else {
            // Message failed entirely — keep progress, allow re-queue next tick
            STATE.reported = false;
            STATE.localStatus = "error";
            STATE.localReason = String(reason || "");
          }
        } else {
          STATE.reported = true;
          const st =
            (res.entry && res.entry.status) ||
            (res.body && res.body.accepted ? "accepted" : "pending");
          STATE.localStatus = st;
          if (st === "accepted" || st === "duplicate") STATE.localReason = "";
        }
        updateLoggedBadge();
      });
    });
  }

  function tick() {
    const id = getVideoId();
    // Only track real watch pages — ignore homepage / feed (no /watch?v=)
    if (!id) {
      if (STATE.videoId) {
        // Left the watch page (homepage, search, …) — clear active tracking
        STATE.videoId = null;
        STATE.reported = false;
        STATE.localStatus = "";
        STATE.localReason = "";
        STATE.maxRatio = 0;
        STATE.watchedContentSeconds = 0;
        STATE.lastSampleTime = null;
        STATE.lastSampleWallMs = null;
        STATE.metaVideoId = "";
        STATE.canonicalChannelId = "";
        STATE.language = "";
        STATE.languages = [];
        STATE.originalAudioLanguage = "";
        STATE.defaultAudioLanguage = "";
        STATE.asrLanguage = "";
        STATE.captionLanguages = [];
        STATE.languageConfidence = "";
        STATE.languageReason = "";
        STATE.isLiveNow = false;
        STATE.isLive = false;
        STATE.isLiveContent = false;
        STATE.isShort = false;
        STATE.category = "";
        STATE.description = "";
        updateLoggedBadge();
      }
      return;
    }
    if (id !== STATE.videoId) resetForVideo(id);

    const video = document.querySelector("video");
    if (!video) return;

    sampleWatchTime(video);

    if (video.duration && isFinite(video.duration) && video.duration > 0) {
      const r = video.currentTime / video.duration;
      if (r > STATE.maxRatio) {
        const jump = r - STATE.maxRatio;
        if (jump <= 0.35 || STATE.maxRatio >= 0.5) STATE.maxRatio = r;
      }
    }

    reportIfNeeded(video);
  }

  window.addEventListener("message", (event) => {
    if (event.source !== window) return;
    const data = event.data;
    if (!data || data.source !== PAGE_SOURCE) return;

    if (data.type === "VIEWER_IDENTITY") {
      const p = data.payload || {};
      if (p.viewerChannelId && /^UC[\w-]{22}$/.test(String(p.viewerChannelId))) {
        STATE.viewerChannelId = String(p.viewerChannelId);
        STATE.viewerSource = p.source || "ytcfg";
      }
      if (p.viewerHandle) {
        const h = String(p.viewerHandle).trim();
        STATE.viewerHandle = h.startsWith("@") ? h : "@" + h;
        STATE.viewerSource = STATE.viewerSource || p.source || "ytcfg";
      }
      if (typeof p.loggedIn === "boolean") {
        STATE.viewerLoggedIn = p.loggedIn;
      }
      // Cache for history scan when no YouTube tab is active
      if (STATE.viewerChannelId || STATE.viewerHandle) {
        sendMessage({
          type: "CACHE_VIEWER",
          viewer: {
            viewerChannelId: STATE.viewerChannelId || "",
            viewerHandle: STATE.viewerHandle || "",
            source: STATE.viewerSource || "ytcfg",
          },
        }).catch(() => {});
      }
      return;
    }

    if (data.type === "VIDEO_META") {
      const p = data.payload || {};
      const incomingId = p.videoId ? String(p.videoId).trim() : "";
      const urlId = getVideoId() || "";
      if (urlId && urlId !== STATE.videoId) {
        lastHref = location.href;
        resetForVideo(urlId);
      }
      const currentId = urlId || STATE.videoId || "";
      // Guard against SPA contamination: discard mismatched or empty videoId payloads
      if (!incomingId || (currentId && incomingId !== currentId)) {
        return;
      }
      STATE.metaVideoId = incomingId;
      if (p.channelId && /^UC[\w-]{22}$/.test(String(p.channelId))) {
        STATE.canonicalChannelId = String(p.channelId);
        STATE.channelId = String(p.channelId);
      }
      if (p.channelTitle) STATE.channelTitle = String(p.channelTitle);
      if (p.title) STATE.title = String(p.title);
      if (typeof p.description === "string") STATE.description = p.description;
      if (p.originalAudioLanguage !== undefined) {
        STATE.originalAudioLanguage = normalizeLang(p.originalAudioLanguage);
      }
      if (p.defaultAudioLanguage !== undefined) {
        STATE.defaultAudioLanguage = normalizeLang(p.defaultAudioLanguage);
      }
      if (p.asrLanguage !== undefined) {
        STATE.asrLanguage = normalizeLang(p.asrLanguage);
      }
      if (Array.isArray(p.captionLanguages)) {
        STATE.captionLanguages = p.captionLanguages.map(normalizeLang).filter(Boolean);
      }
      if (p.language !== undefined) STATE.language = normalizeLang(p.language);
      if (Array.isArray(p.languages)) {
        STATE.languages = p.languages.map(normalizeLang).filter(Boolean);
      }
      if (typeof p.isLiveNow === "boolean") {
        STATE.isLiveNow = p.isLiveNow;
        STATE.isLive = p.isLiveNow;
      } else if (typeof p.isLive === "boolean") {
        STATE.isLiveNow = p.isLive;
        STATE.isLive = p.isLive;
      }
      if (typeof p.isLiveContent === "boolean") STATE.isLiveContent = p.isLiveContent;
      if (typeof p.isShort === "boolean") STATE.isShort = p.isShort;
      if (p.category !== undefined) STATE.category = String(p.category || "");
      if (Number(p.durationSeconds) > 0 && !STATE.duration) {
        STATE.duration = Number(p.durationSeconds);
      }
      if (p.source) STATE.metaSource = p.source;
    }
  });

  function getWatchSnapshot(cfg) {
    const meta = getMeta();
    const video = document.querySelector("video");
    let currentTime = 0;
    let duration = STATE.duration || 0;
    let maxRatio = STATE.maxRatio || 0;
    if (video && video.duration && isFinite(video.duration) && video.duration > 0) {
      duration = video.duration;
      currentTime = video.currentTime || 0;
      const r = currentTime / duration;
      if (r > maxRatio) maxRatio = r;
    }

    const ctx = buildFilterContext(meta, duration, cfg);
    const skipReason = cfg ? evaluateFilters(cfg, ctx) : null;
    const channelAllow = parseAccountList(cfg && cfg.channelAllowlist);
    const channelBlock = parseAccountList(cfg && cfg.channelBlocklist);
    const videoBlock = parseList(cfg && cfg.videoBlocklist);
    const mode = cfg && cfg.channelMode === "allowlist" ? "allowlist" : "all";

    const watchedSec = effectiveWatchedSeconds(duration || 0);
    const thr = cfg && typeof cfg.threshold === "number" ? cfg.threshold : 0.9;
    const minWatched =
      cfg && cfg.minWatchedSeconds != null && cfg.minWatchedSeconds !== ""
        ? Number(cfg.minWatchedSeconds)
        : 300;
    const meetsRatio = (maxRatio || 0) >= thr;
    const meetsWatch =
      !Number.isFinite(minWatched) || minWatched <= 0 || watchedSec >= minWatched;
    return {
      videoId: ctx.videoId,
      title: ctx.title,
      channelId: ctx.channelId,
      channelTitle: ctx.channelTitle,
      durationSeconds: duration || 0,
      currentTimeSeconds: currentTime || 0,
      maxRatio: maxRatio || 0,
      watchedSeconds: watchedSec,
      minWatchedSeconds: Number.isFinite(minWatched) ? minWatched : 300,
      reported: !!STATE.reported,
      localStatus: STATE.localStatus || "",
      localKey: STATE.localKey || "",
      localLogId: STATE.localLogId,
      href: location.href,
      isShorts: ctx.isShorts,
      isLive: ctx.isLiveNow,
      isLiveNow: ctx.isLiveNow,
      isLiveContent: ctx.isLiveContent,
      language: ctx.language || "",
      languageConfidence: ctx.languageConfidence || "",
      languageReason: ctx.languageReason || "",
      languages: ctx.languages || [],
      category: ctx.category || "",
      skipReason: skipReason,
      willLog: !skipReason && !STATE.reported && meetsRatio && meetsWatch,
      channelOnAllowlist: channelMatchesList(channelAllow, ctx.channelId, ctx.channelTitle, ctx.channelHandle),
      channelOnBlocklist: channelMatchesList(channelBlock, ctx.channelId, ctx.channelTitle, ctx.channelHandle),
      videoOnBlocklist: videoInBlocklist(videoBlock, ctx.videoId),
      channelMode: mode,
      filters: {
        preferJapanese: cfg ? cfg.preferJapanese !== false : true,
        skipMusic: cfg ? cfg.skipMusic === true : false,
        blockShorts: cfg ? cfg.blockShorts !== false : true,
        blockLive: cfg ? cfg.blockLive !== false : true,
        minDurationSeconds: cfg ? Number(cfg.minDurationSeconds) || 0 : 60,
        minWatchedSeconds: Number.isFinite(minWatched) ? minWatched : 300,
        languageUnknownPolicy: (cfg && cfg.languageUnknownPolicy) || "log",
      },
    };
  }

  function forceQueueCurrent(opts) {
    const video = document.querySelector("video");
    const videoId = STATE.videoId || getVideoId();
    if (!videoId) return Promise.resolve({ ok: false, error: "no_video" });

    return loadEffectiveConfig().then((cfg) => {
      if (cfg.enabled === false && !(opts && opts.ignoreEnabled)) {
        return { ok: false, error: "extension_disabled" };
      }
      const meta = getMeta();
      const duration =
        (video && video.duration && isFinite(video.duration) && video.duration > 0
          ? video.duration
          : 0) ||
        STATE.duration ||
        0;
      let ratio = STATE.maxRatio || 0;
      if (video && duration > 0) {
        const inst = video.currentTime / duration;
        if (inst > ratio) ratio = inst;
        if (video.ended) ratio = Math.max(ratio, 0.99);
      }
      if (opts && opts.minRatio != null) {
        ratio = Math.max(ratio, Number(opts.minRatio) || 0);
      }
      // Manual force from popup: treat as complete if user insists
      if (opts && opts.forceComplete) {
        ratio = Math.max(ratio, 0.99);
      }
      if (!duration || duration <= 0) {
        return { ok: false, error: "no_duration" };
      }

      const thr = typeof cfg.threshold === "number" ? cfg.threshold : 0.9;
      if (ratio < thr && !(opts && opts.forceComplete)) {
        return {
          ok: false,
          error: "below_threshold",
          ratio,
          threshold: thr,
        };
      }

      const minWatched =
        cfg.minWatchedSeconds != null && cfg.minWatchedSeconds !== ""
          ? Number(cfg.minWatchedSeconds)
          : 300;
      let watched = effectiveWatchedSeconds(duration);
      // Manual force from popup may bypass min watch time
      if (opts && opts.forceComplete && Number.isFinite(minWatched) && minWatched > 0) {
        watched = Math.max(watched, minWatched);
      } else if (
        Number.isFinite(minWatched) &&
        minWatched > 0 &&
        watched < minWatched &&
        !(opts && opts.forceComplete)
      ) {
        return {
          ok: false,
          error: "below_min_watched",
          watched,
          minWatched,
        };
      }

      const ctx = buildFilterContext(meta, duration, cfg);
      if (!(opts && opts.ignoreFilters)) {
        const skip = evaluateFilters(cfg, ctx);
        if (skip) return { ok: false, error: "filtered", skip };
      }

      const alreadyLogged =
        STATE.localStatus === "accepted" || STATE.localStatus === "duplicate";
      const allowRewatch = Boolean((opts && opts.allowRewatch) || alreadyLogged);
      if (!STATE.videoId) STATE.videoId = videoId;
      if (duration > 0) STATE.duration = duration;
      STATE.reported = true;
      STATE.localStatus = "pending";
      STATE.localReason = "";
      updateLoggedBadge();
      STATE.maxRatio = Math.max(STATE.maxRatio, ratio);
      // Force may pad watched_seconds up to minWatched, clamped to duration_seconds
      const rawWatchedOut =
        opts && opts.forceComplete
          ? Math.max(watched, Number(minWatched) || 0)
          : watched;
      const watchedOut =
        duration > 0 ? Math.min(duration, rawWatchedOut) : rawWatchedOut;
      const payload = {
        video_id: videoId,
        title: ctx.title || videoId,
        channel_id: ctx.channelId || "",
        channel_title: ctx.channelTitle || "",
        duration_seconds: duration,
        watched_seconds: watchedOut,
        ratio: Math.min(1, ratio),
        url: location.href,
        finished_at: new Date().toISOString(),
        viewer_channel_id: ctx.viewerChannelId || "",
        viewer_handle: ctx.viewerHandle || "",
      };
      if (ctx.language) payload.detected_language = ctx.language;
      if (ctx.languageConfidence) payload.language_confidence = ctx.languageConfidence;
      if (ctx.languageReason) payload.language_reason = ctx.languageReason;
      if (ctx.category) payload.category = ctx.category;
      if (ctx.isShorts) payload.is_short = true;
      if (allowRewatch) {
        payload.allow_rewatch = true;
      }

      // forceRedeliver: ignore stale local "duplicate"/"accepted" and re-POST
      return sendMessage({
        type: "YOUTUBE_COMPLETE",
        payload,
        config: cfg,
        force: true,
        forceRedeliver: true,
      }).then((res) => {
        console.info("[immersion-tracker] force queue result", res);
        const fallbackReason =
          (res && res.body && res.body.reason) ||
          (res && res.error) ||
          "";
        if (res && res.entry) {
          applyLocalEntry(res.entry, fallbackReason);
        } else if (res && res.ok === false) {
          STATE.localStatus = "error";
          STATE.localReason = String(fallbackReason || "");
          updateLoggedBadge();
        }
        return res || { ok: false, error: "no_response" };
      });
    });
  }

  api.runtime.onMessage.addListener((msg, _sender, sendResponse) => {
    if (!msg) return false;

    if (msg.type === "FORCE_QUEUE") {
      forceQueueCurrent(msg.opts || { forceComplete: true })
        .then(sendResponse)
        .catch((e) => sendResponse({ ok: false, error: String(e) }));
      return true;
    }

    if (msg.type !== "GET_VIEWER" && msg.type !== "GET_PAGE_STATUS") {
      return false;
    }
    loadEffectiveConfig().then((cfg) => {
      const viewer = getViewer();
      const watch = getWatchSnapshot(cfg);
      sendResponse({
        ok: true,
        viewerChannelId: viewer.viewerChannelId,
        viewerHandle: viewer.viewerHandle,
        source: viewer.source,
        uploaderChannelId: viewer.uploaderChannelId,
        uploaderTitle: viewer.uploaderTitle,
        loggedIn: STATE.viewerLoggedIn,
        href: location.href,
        watch,
        config: {
          channelMode: cfg.channelMode === "allowlist" ? "allowlist" : "all",
          preferJapanese: cfg.preferJapanese !== false,
          blockShorts: cfg.blockShorts !== false,
          blockLive: cfg.blockLive !== false,
          minDurationSeconds: Number(cfg.minDurationSeconds) || 0,
          minWatchedSeconds:
            cfg.minWatchedSeconds != null && cfg.minWatchedSeconds !== ""
              ? Number(cfg.minWatchedSeconds)
              : 300,
          languageUnknownPolicy: cfg.languageUnknownPolicy || "log",
          enabled: cfg.enabled !== false,
          threshold: typeof cfg.threshold === "number" ? cfg.threshold : 0.9,
        },
      });
    });
    return true;
  });

  setInterval(() => {
    if (location.href !== lastHref) {
      lastHref = location.href;
      const id = getVideoId();
      if (id) resetForVideo(id);
    }
    tick();
  }, 2000);

  document.addEventListener(
    "ended",
    (e) => {
      if (e.target && e.target.tagName === "VIDEO") reportIfNeeded(e.target);
    },
    true
  );

  function onFullscreenChange() {
    const existing = document.getElementById("immersion-tracker-badge");
    if (existing) mountBadgeInCurrentRoot(existing);
  }
  document.addEventListener("fullscreenchange", onFullscreenChange);
  document.addEventListener("webkitfullscreenchange", onFullscreenChange);

  storageGet({ showStatusToast: true }).then((res) => {
    toastPrefLoaded = true;
    toastEnabled = !res || res.showStatusToast !== false;
    if (!toastEnabled) {
      dismissLoggedBadge();
    } else if (STATE.videoId && (STATE.localStatus || STATE.reported)) {
      updateLoggedBadge();
    }
  });

  if (
    api.storage &&
    api.storage.onChanged &&
    typeof api.storage.onChanged.addListener === "function"
  ) {
    api.storage.onChanged.addListener((changes, areaName) => {
      if (areaName && areaName !== "local") return;
      if (changes && Object.prototype.hasOwnProperty.call(changes, "showStatusToast")) {
        toastPrefLoaded = true;
        toastEnabled = changes.showStatusToast.newValue !== false;
        if (!toastEnabled) {
          dismissLoggedBadge();
        }
      }
    });
  }

  console.info("[immersion-tracker] YouTube content script loaded (Firefox/Chromium)");
})();
