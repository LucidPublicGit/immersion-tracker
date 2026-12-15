/**
 * Runs in the page MAIN world so we can read ytcfg (signed-in *viewer* channel)
 * and player response metadata (language, live).
 * Must never report the video uploader as the viewer.
 */
(function () {
  const SOURCE = "immersion-tracker-page-bridge";

  function cfgGet(cfg, k) {
    try {
      if (typeof cfg.get === "function") {
        const v = cfg.get(k);
        if (v != null && v !== "") return v;
      }
    } catch (_) {}
    try {
      if (cfg.data_ && cfg.data_[k] != null && cfg.data_[k] !== "") return cfg.data_[k];
    } catch (_) {}
    return undefined;
  }

  function readIdentity() {
    const out = {
      viewerChannelId: "",
      viewerHandle: "",
      loggedIn: false,
      source: "",
    };

    try {
      const cfg = window.ytcfg;
      if (cfg) {
        const logged = cfgGet(cfg, "LOGGED_IN");
        out.loggedIn = logged === true || logged === 1 || logged === "true" || logged === "1";

        // CHANNEL_ID in ytcfg is the signed-in account's channel (not the video owner).
        const cid = cfgGet(cfg, "CHANNEL_ID") || cfgGet(cfg, "CHANNEL_ID_ENCODED") || "";
        if (typeof cid === "string" && /^UC[\w-]{22}$/.test(cid)) {
          out.viewerChannelId = cid;
          out.source = "ytcfg";
        }
      }
    } catch (_) {}

    // Optional: handle from open account switcher / masthead only (never watch metadata).
    try {
      if (!out.viewerHandle) {
        const avatarRoot =
          document.querySelector("ytd-topbar-menu-button-renderer#button") ||
          document.querySelector("#avatar-btn") ||
          document.querySelector("button#avatar-btn");
        if (avatarRoot) {
          const a = avatarRoot.querySelector('a[href^="/@"], a[href*="/@"]');
          if (a) {
            const href = a.getAttribute("href") || "";
            const m = href.match(/\/@([^/?#]+)/);
            if (m) {
              let h = m[1];
              try {
                if (/%[0-9A-Fa-f]{2}/.test(h)) h = decodeURIComponent(h);
              } catch (_) {}
              out.viewerHandle = "@" + h;
              out.source = out.source || "avatar-dom";
            }
          }
        }
      }
    } catch (_) {}

    return out;
  }

  function getCurrentUrlVideoId() {
    try {
      const u = new URL(window.location.href);
      if (u.pathname === "/watch") {
        return String(u.searchParams.get("v") || "").trim();
      }
      const m = u.pathname.match(/\/(?:shorts|live)\/([^/?#]+)/i);
      if (m && m[1]) return String(m[1]).trim();
    } catch (_) {}
    return "";
  }

  function playerMatchesUrl(pr, wantId) {
    if (!pr || typeof pr !== "object") return false;
    const vd = pr.videoDetails || {};
    const prId = vd.videoId ? String(vd.videoId).trim() : "";
    if (!wantId) return !!prId;
    return !!prId && prId === wantId;
  }

  function getPlayerResponse() {
    const wantId = getCurrentUrlVideoId();

    // 1. Live player element FIRST (always reflects current SPA video)
    try {
      const players = [
        document.querySelector("#movie_player"),
        document.querySelector("#shorts-player"),
      ];
      for (const p of players) {
        if (p && typeof p.getPlayerResponse === "function") {
          const pr = p.getPlayerResponse();
          if (playerMatchesUrl(pr, wantId)) return pr;
        }
      }
    } catch (_) {}

    // 2. Fallback to ytInitialPlayerResponse ONLY if its videoId matches current URL
    try {
      if (
        window.ytInitialPlayerResponse &&
        typeof window.ytInitialPlayerResponse === "object" &&
        playerMatchesUrl(window.ytInitialPlayerResponse, wantId)
      ) {
        return window.ytInitialPlayerResponse;
      }
    } catch (_) {}

    // 3. Fallback to ytplayer.config.args ONLY if its videoId matches current URL
    try {
      const raw = window.ytplayer && window.ytplayer.config && window.ytplayer.config.args;
      if (raw && raw.player_response) {
        const pr =
          typeof raw.player_response === "string"
            ? JSON.parse(raw.player_response)
            : raw.player_response;
        if (playerMatchesUrl(pr, wantId)) return pr;
      }
      if (raw && raw.raw_player_response && playerMatchesUrl(raw.raw_player_response, wantId)) {
        return raw.raw_player_response;
      }
    } catch (_) {}

    return null;
  }

  function normalizeLang(code) {
    if (!code) return "";
    let c = String(code).trim().toLowerCase();
    if (!c) return "";
    c = c.replace(/^[a-z]\./, "").replace(/^\./, "").replace(/\.\d+$/, "");
    c = c.replace(/_/g, "-");
    const base = c.split("-")[0].trim();
    if (!base || !/^[a-z]{2,3}$/.test(base)) return "";
    if (base === "und" || base === "zxx" || base === "mul" || base === "qaa") return "";
    if (base === "jp" || base === "jpn") return "ja";
    if (base === "eng") return "en";
    if (base === "zho" || base === "chi" || base === "cmn" || base === "yue") return "zh";
    if (base === "kor") return "ko";
    return base;
  }

  function parseAudioTrackLang(trackId, fallbackCode) {
    const raw = String(trackId || "").trim();
    if (raw) {
      const m = raw.match(/^([a-z]{2,3})(?:[-_][a-z0-9]+)?(?:\.|$)/i);
      if (m) {
        const norm = normalizeLang(m[1]);
        if (norm) return norm;
      }
    }
    return normalizeLang(fallbackCode);
  }

  function extractOriginalAudioLanguage(pr) {
    const tracks = [];
    const seen = new Set();
    try {
      const sd = pr.streamingData || {};
      const formats = []
        .concat(Array.isArray(sd.adaptiveFormats) ? sd.adaptiveFormats : [])
        .concat(Array.isArray(sd.formats) ? sd.formats : []);
      for (const fmt of formats) {
        const at = fmt && fmt.audioTrack;
        if (!at || typeof at !== "object") continue;
        const lang = parseAudioTrackLang(at.id || at.audioTrackId, at.languageCode);
        if (!lang) continue;
        const display = String(at.displayName || "");
        const isAutoDubbed = at.isAutoDubbed === true || /auto[- ]?dub/i.test(display);
        const isOriginalDisplay = /\boriginal\b|オリジナル|原音|原始/i.test(display);
        const audioIsDefault = at.audioIsDefault === true;
        const key = `${lang}|${isAutoDubbed ? 1 : 0}|${audioIsDefault ? 1 : 0}|${isOriginalDisplay ? 1 : 0}`;
        if (seen.has(key)) continue;
        seen.add(key);
        tracks.push({ lang, isAutoDubbed, audioIsDefault, isOriginalDisplay });
      }
    } catch (_) {}

    if (tracks.length) {
      const nonAuto = tracks.filter((t) => !t.isAutoDubbed);
      const originalMarked = nonAuto.filter((t) => t.isOriginalDisplay);
      if (originalMarked.length) {
        const origDefault = originalMarked.find((t) => t.audioIsDefault);
        return (origDefault || originalMarked[0]).lang;
      }
      const defTrack = nonAuto.find((t) => t.audioIsDefault);
      if (defTrack) return defTrack.lang;
      const distinct = new Set(nonAuto.map((t) => t.lang));
      if (distinct.size === 1) return nonAuto[0].lang;
    }

    // Fallback to captions audioTracks only if streamingData lacked audioTrack entries
    try {
      const cap = pr.captions && pr.captions.playerCaptionsTracklistRenderer;
      if (cap && Array.isArray(cap.audioTracks) && cap.audioTracks.length) {
        const idx = typeof cap.defaultAudioTrackIndex === "number" ? cap.defaultAudioTrackIndex : 0;
        const chosen = cap.audioTracks[idx] || cap.audioTracks[0];
        if (chosen) {
          const lang = parseAudioTrackLang(chosen.audioTrackId || chosen.id, "");
          if (lang) return lang;
        }
      }
    } catch (_) {}

    return "";
  }

  function readVideoMeta() {
    const out = {
      videoId: "",
      channelId: "",
      channelTitle: "",
      title: "",
      description: "",
      category: "",
      defaultAudioLanguage: "",
      originalAudioLanguage: "",
      asrLanguage: "",
      captionLanguages: [],
      language: "",
      languages: [],
      isLiveNow: false,
      isLive: false,
      isLiveContent: false,
      isShort: false,
      durationSeconds: 0,
      source: "",
    };

    const pr = getPlayerResponse();
    if (!pr) return out;
    out.source = "playerResponse";

    const vd = pr.videoDetails || {};
    const mf = (pr.microformat && pr.microformat.playerMicroformatRenderer) || {};

    try {
      if (vd.videoId) out.videoId = String(vd.videoId).trim();
      out.channelId = String(vd.channelId || mf.externalChannelId || "").trim();
      out.channelTitle = String(vd.author || mf.ownerChannelName || "").trim();
      out.title = String(vd.title || (mf.title && mf.title.simpleText) || "").trim();
      out.description = String(
        vd.shortDescription || (mf.description && mf.description.simpleText) || ""
      ).slice(0, 800);
      const len = parseInt(vd.lengthSeconds, 10) || parseInt(mf.lengthSeconds, 10) || 0;
      if (Number.isFinite(len) && len > 0) out.durationSeconds = len;

      // Live broadcast: ONLY currently live (never archived DVR VODs!)
      const liveNow =
        vd.isLive === true ||
        vd.isLive === "true" ||
        Boolean(mf.liveBroadcastDetails && mf.liveBroadcastDetails.isLiveNow === true);
      out.isLiveNow = liveNow;
      out.isLive = liveNow;
      out.isLiveContent = vd.isLiveContent === true || vd.isLiveContent === "true";

      out.isShort =
        vd.isShort === true ||
        /\/shorts\//i.test(String((window.location && window.location.pathname) || ""));
    } catch (_) {}

    try {
      if (mf.category) out.category = String(mf.category).trim();
    } catch (_) {}

    const captionCodes = new Set();
    const allCodes = new Set();

    try {
      out.originalAudioLanguage = extractOriginalAudioLanguage(pr);
      if (out.originalAudioLanguage) allCodes.add(out.originalAudioLanguage);
    } catch (_) {}

    try {
      const defAudio = normalizeLang(vd.defaultAudioLanguage || mf.audioLanguage || "");
      if (defAudio) {
        out.defaultAudioLanguage = defAudio;
        allCodes.add(defAudio);
      }
    } catch (_) {}

    try {
      const cap = pr.captions && pr.captions.playerCaptionsTracklistRenderer;
      if (cap) {
        const tracks = Array.isArray(cap.captionTracks) ? cap.captionTracks : [];
        for (const t of tracks) {
          if (!t || typeof t !== "object") continue;
          const lc = normalizeLang(t.languageCode || t.vssId);
          if (lc) {
            captionCodes.add(lc);
            allCodes.add(lc);
          }
          if (t.kind === "asr" || (t.vssId && String(t.vssId).startsWith("a."))) {
            const asr = normalizeLang(t.languageCode || t.vssId);
            if (asr && !out.asrLanguage) {
              out.asrLanguage = asr;
              allCodes.add(asr);
            }
          }
        }
      }
    } catch (_) {}

    out.captionLanguages = Array.from(captionCodes);
    out.languages = Array.from(allCodes);
    // Spoken-only summary; NEVER fall back to manual/translated caption tracks.
    out.language = out.originalAudioLanguage || out.defaultAudioLanguage || out.asrLanguage || "";

    return out;
  }

  function publish() {
    window.postMessage(
      { source: SOURCE, type: "VIEWER_IDENTITY", payload: readIdentity() },
      "*"
    );
    const meta = readVideoMeta();
    if (meta && meta.videoId) {
      window.postMessage(
        { source: SOURCE, type: "VIDEO_META", payload: meta },
        "*"
      );
    }
  }

  function publishWithRetry() {
    publish();
    setTimeout(publish, 500);
    setTimeout(publish, 1500);
  }

  publish();
  setTimeout(publish, 800);
  setTimeout(publish, 2500);
  setTimeout(publish, 6000);
  document.addEventListener("yt-navigate-finish", publishWithRetry, true);
  window.addEventListener("yt-page-data-updated", publishWithRetry, true);
})();
