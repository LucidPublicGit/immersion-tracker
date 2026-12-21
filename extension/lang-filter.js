/**
 * Shared multi-signal Japanese language & content-type classifier for YouTube.
 *
 * Loaded in:
 * - Isolated-world content scripts (manifest.json content_scripts before content.js)
 * - Firefox background event pages (manifest.json background.scripts before background.js)
 * - Chromium MV3 service workers (importScripts("lang-filter.js") in background.js)
 * - Node.js unit tests (CommonJS module.exports)
 */
(function initLangFilter(root) {
  "use strict";

  const NON_LINGUISTIC_CODES = new Set(["und", "zxx", "mul", "qaa"]);

  /**
   * Normalize a BCP-47 language code or YouTube track id into a base ISO code.
   * Examples: "ja-JP" -> "ja", "jp" -> "ja", "en-US" -> "en", "a.ja" -> "ja", "ja.4" -> "ja".
   */
  function normalizeLang(code) {
    if (!code) return "";
    let c = String(code).trim().toLowerCase();
    if (!c) return "";
    // Strip YouTube vssId prefixes ("a.ja", ".en", "t.ja") and audioTrack suffixes ("ja.4")
    c = c.replace(/^[a-z]\./, "").replace(/^\./, "");
    c = c.replace(/\.\d+$/, "");
    c = c.replace(/_/g, "-");
    const base = c.split("-")[0].trim();
    if (!base || !/^[a-z]{2,3}$/.test(base)) return "";
    if (NON_LINGUISTIC_CODES.has(base)) return "";
    if (base === "jp" || base === "jpn") return "ja";
    if (base === "eng") return "en";
    if (base === "zho" || base === "chi" || base === "cmn" || base === "yue") return "zh";
    if (base === "kor") return "ko";
    return base;
  }

  /**
   * Parse language code from a YouTube audioTrack.id / audioTrackId (e.g. "ja.4", "en-US.2").
   */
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

  /**
   * Extract original spoken audio language from playerResponse streamingData.adaptiveFormats
   * (preferring non-auto-dubbed tracks marked original or default), with fallback to
   * playerCaptionsTracklistRenderer.audioTracks when streamingData lacks audioTrack metadata.
   */
  function extractOriginalAudioLanguage(playerResponse) {
    if (!playerResponse || typeof playerResponse !== "object") return "";

    const tracks = [];
    const seen = new Set();
    try {
      const sd = playerResponse.streamingData || {};
      const formats = []
        .concat(Array.isArray(sd.adaptiveFormats) ? sd.adaptiveFormats : [])
        .concat(Array.isArray(sd.formats) ? sd.formats : []);
      for (const fmt of formats) {
        const at = fmt && fmt.audioTrack;
        if (!at || typeof at !== "object") continue;
        const lang = parseAudioTrackLang(at.id || at.audioTrackId, at.languageCode);
        if (!lang) continue;
        const display = String(at.displayName || "");
        const isAutoDubbed =
          at.isAutoDubbed === true ||
          /auto[- ]?dub/i.test(display);
        const isOriginalDisplay =
          /\boriginal\b|オリジナル|原音|原始/i.test(display);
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
      const distinctLangs = new Set(nonAuto.map((t) => t.lang));
      if (distinctLangs.size === 1) {
        return nonAuto[0].lang;
      }
    }

    // Fallback when streamingData is absent (e.g. trimmed player payload)
    try {
      const cap =
        playerResponse.captions &&
        playerResponse.captions.playerCaptionsTracklistRenderer;
      if (cap && Array.isArray(cap.audioTracks) && cap.audioTracks.length) {
        const idx =
          typeof cap.defaultAudioTrackIndex === "number"
            ? cap.defaultAudioTrackIndex
            : 0;
        const chosen = cap.audioTracks[idx] || cap.audioTracks[0];
        if (chosen) {
          const lang = parseAudioTrackLang(chosen.audioTrackId || chosen.id, "");
          if (lang) return lang;
        }
      }
    } catch (_) {}

    return "";
  }

  /**
   * Extract spoken audio/ASR, metadata, live status, and Shorts signals from a YouTube
   * playerResponse JSON object. NEVER treats manual/translated captions as spoken language.
   */
  function extractSpokenSignalsFromPlayer(playerResponse, opts) {
    const out = {
      videoId: "",
      channelId: "",
      channelTitle: "",
      title: "",
      description: "",
      category: "",
      durationSeconds: 0,
      originalAudioLanguage: "",
      defaultAudioLanguage: "",
      asrLanguage: "",
      captionLanguages: [],
      isLiveNow: false,
      isLive: false,
      isLiveContent: false,
      isLiveDvrEnabled: false,
      isShort: false,
    };
    if (!playerResponse || typeof playerResponse !== "object") return out;

    const vd = playerResponse.videoDetails || {};
    const mf =
      (playerResponse.microformat &&
        playerResponse.microformat.playerMicroformatRenderer) ||
      {};

    if (vd.videoId) out.videoId = String(vd.videoId).trim();
    out.channelId = String(vd.channelId || mf.externalChannelId || "").trim();
    out.channelTitle = String(vd.author || mf.ownerChannelName || "").trim();
    out.title = String(
      vd.title || (mf.title && mf.title.simpleText) || ""
    ).trim();
    out.description = String(
      vd.shortDescription || (mf.description && mf.description.simpleText) || ""
    ).slice(0, 1200);
    if (mf.category) out.category = String(mf.category).trim();

    const len =
      parseInt(vd.lengthSeconds, 10) ||
      parseInt(mf.lengthSeconds, 10) ||
      0;
    out.durationSeconds = Number.isFinite(len) && len > 0 ? len : 0;

    // Live broadcast status: ONLY currently live, never archived DVR VODs.
    const liveNow =
      vd.isLive === true ||
      vd.isLive === "true" ||
      Boolean(mf.liveBroadcastDetails && mf.liveBroadcastDetails.isLiveNow === true);
    out.isLiveNow = liveNow;
    out.isLive = liveNow;
    out.isLiveContent = vd.isLiveContent === true || vd.isLiveContent === "true";
    out.isLiveDvrEnabled =
      vd.isLiveDvrEnabled === true || vd.isLiveDvrEnabled === "true";

    const url = (opts && opts.url) || "";
    out.isShort =
      vd.isShort === true ||
      /\/shorts\//i.test(String(url));

    out.originalAudioLanguage = extractOriginalAudioLanguage(playerResponse);
    out.defaultAudioLanguage = normalizeLang(
      vd.defaultAudioLanguage || mf.audioLanguage || ""
    );

    const captionSet = new Set();
    try {
      const cap =
        playerResponse.captions &&
        playerResponse.captions.playerCaptionsTracklistRenderer;
      const tracks = (cap && Array.isArray(cap.captionTracks) && cap.captionTracks) || [];
      for (const t of tracks) {
        if (!t || typeof t !== "object") continue;
        const lc = normalizeLang(t.languageCode || t.vssId);
        if (lc) captionSet.add(lc);
        const isAsr =
          t.kind === "asr" ||
          (t.vssId && String(t.vssId).startsWith("a."));
        if (isAsr && !out.asrLanguage) {
          const asr = normalizeLang(t.languageCode || t.vssId);
          if (asr) out.asrLanguage = asr;
        }
      }
    } catch (_) {}
    out.captionLanguages = Array.from(captionSet);

    return out;
  }

  /**
   * Separate Hiragana/Katakana from CJK Ideographs (Hanzi/Kanji) and count letters.
   */
  function analyzeScript(text) {
    const s = String(text || "");
    if (!s) {
      return {
        hiraganaCount: 0,
        katakanaCount: 0,
        kanaCount: 0,
        hanziCount: 0,
        jpChars: 0,
        otherLetters: 0,
        totalLetters: 0,
        jpLetterRatio: 0,
        kanaRatio: 0,
      };
    }
    const hiraganaMatches = s.match(/[\u3041-\u3096\u309d-\u309f]/g);
    const katakanaMatches = s.match(/[\u30a1-\u30fa\u30fc-\u30ff]/g);
    const hanziMatches = s.match(/[\u3400-\u4dbf\u4e00-\u9fff]/g);
    const hiraganaCount = hiraganaMatches ? hiraganaMatches.length : 0;
    const katakanaCount = katakanaMatches ? katakanaMatches.length : 0;
    const kanaCount = hiraganaCount + katakanaCount;
    const hanziCount = hanziMatches ? hanziMatches.length : 0;
    const jpChars = kanaCount + hanziCount;

    let letterMatches = null;
    try {
      letterMatches = s.match(/\p{L}/gu);
    } catch (_) {
      letterMatches = s.match(
        /[A-Za-z\u00c0-\u024f\u0400-\u04ff\u3041-\u3096\u309d-\u309f\u30a1-\u30fa\u30fc-\u30ff\u3400-\u4dbf\u4e00-\u9fff\uac00-\ud7af]/g
      );
    }
    const rawTotal = letterMatches ? letterMatches.length : 0;
    const totalLetters = Math.max(jpChars, rawTotal);
    const otherLetters = Math.max(0, totalLetters - jpChars);
    const jpLetterRatio = totalLetters > 0 ? jpChars / totalLetters : 0;
    const kanaRatio = totalLetters > 0 ? kanaCount / totalLetters : 0;

    return {
      hiraganaCount,
      katakanaCount,
      kanaCount,
      hanziCount,
      jpChars,
      otherLetters,
      totalLetters,
      jpLetterRatio,
      kanaRatio,
    };
  }

  function normChannelToken(value) {
    let v = String(value || "").trim();
    if (!v) return "";
    try {
      if (/%[0-9A-Fa-f]{2}/.test(v)) v = decodeURIComponent(v);
    } catch (_) {}
    if (/^uc[\w-]{20,}$/i.test(v)) return v.toLowerCase();
    const fold = v.replace(/[A-Za-z]+/g, (m) => m.toLowerCase());
    if (fold.startsWith("@")) return fold;
    if (!fold.includes("/") && !fold.includes(" ")) return "@" + fold;
    return fold;
  }

  function buildChannelSet(list) {
    const out = new Set();
    if (!list) return out;
    const items =
      list instanceof Set
        ? Array.from(list)
        : Array.isArray(list)
          ? list
          : String(list).split(/[\n,]+/);
    for (const item of items) {
      const raw =
        item && typeof item === "object"
          ? item.channel_id || item.channelId || item.id || ""
          : item;
      const t = normChannelToken(raw);
      if (!t) continue;
      out.add(t);
      if (t.startsWith("@")) out.add(t.slice(1));
    }
    return out;
  }

  function isChannelTrusted(meta, opts) {
    if (!opts || typeof opts !== "object") return false;
    if (opts.isTrustedChannel === true) return true;
    const trustedSet = buildChannelSet(opts.trustedChannels);
    const allowSet = buildChannelSet(opts.allowlistedChannels);
    if (!trustedSet.size && !allowSet.size) return false;

    const candidates = [];
    if (meta && meta.channelId) candidates.push(normChannelToken(meta.channelId));
    if (meta && meta.channelHandle) candidates.push(normChannelToken(meta.channelHandle));
    if (meta && meta.channelTitle && String(meta.channelTitle).trim().startsWith("@")) {
      candidates.push(normChannelToken(meta.channelTitle));
    }

    for (const c of candidates) {
      if (!c) continue;
      const bare = c.startsWith("@") ? c.slice(1) : c;
      if (trustedSet.has(c) || trustedSet.has(bare)) return true;
      if (allowSet.has(c) || allowSet.has(bare)) return true;
    }
    return false;
  }

  function hasHighTitleKana(stats) {
    if (!stats || stats.kanaCount <= 0) return false;
    return (
      (stats.kanaCount >= 4 && stats.jpLetterRatio >= 0.4) ||
      (stats.kanaCount >= 2 && stats.jpLetterRatio >= 0.5) ||
      (stats.kanaCount >= 1 && stats.hanziCount >= 2 && stats.jpLetterRatio >= 0.6)
    );
  }

  function hasMediumTitleKana(stats) {
    if (!stats || stats.kanaCount <= 0) return false;
    return (
      hasHighTitleKana(stats) ||
      (stats.kanaCount >= 2 && stats.jpLetterRatio >= 0.25) ||
      (stats.kanaCount >= 6 && stats.jpLetterRatio >= 0.15) ||
      (stats.kanaCount >= 1 && stats.hanziCount >= 2 && stats.jpLetterRatio >= 0.4)
    );
  }

  function hasChannelKana(stats) {
    if (!stats || stats.kanaCount <= 0) return false;
    return (
      (stats.kanaCount >= 2 && stats.jpLetterRatio >= 0.25) ||
      (stats.kanaCount >= 1 && stats.hanziCount >= 2 && stats.jpLetterRatio >= 0.5)
    );
  }

  function hasDescriptionKana(stats) {
    if (!stats) return false;
    return stats.kanaCount >= 6 && stats.jpLetterRatio >= 0.2;
  }

  /**
   * Multi-signal Japanese language classifier.
   *
   * @param {object} meta
   * @param {object} [opts]
   * @returns {{ language: string, confidence: "high"|"medium"|"low"|"non_ja"|"unknown", reason: string }}
   */
  function classifyVideoLanguage(meta, opts) {
    const m = meta && typeof meta === "object" ? meta : {};

    // Signal 1: Spoken audio & ASR (highest confidence; never uses manual captions).
    const orig = normalizeLang(m.originalAudioLanguage);
    if (orig) {
      return orig === "ja"
        ? { language: "ja", confidence: "high", reason: "audio:ja" }
        : { language: orig, confidence: "non_ja", reason: "audio:" + orig };
    }

    const defAudio = normalizeLang(m.defaultAudioLanguage);
    if (defAudio) {
      return defAudio === "ja"
        ? { language: "ja", confidence: "high", reason: "audio:ja" }
        : { language: defAudio, confidence: "non_ja", reason: "audio:" + defAudio };
    }

    const asr = normalizeLang(m.asrLanguage);
    if (asr) {
      return asr === "ja"
        ? { language: "ja", confidence: "high", reason: "asr:ja" }
        : { language: asr, confidence: "non_ja", reason: "asr:" + asr };
    }

    // Signal 2: Kana vs Hanzi & channel-aware script fallback (only when spoken/ASR absent).
    const trusted = isChannelTrusted(m, opts);
    const titleStats = analyzeScript(m.title);
    const chStats = analyzeScript(m.channelTitle);
    const descStats = analyzeScript(m.description);
    const kanaChannel = hasChannelKana(chStats);
    const kanaDesc = hasDescriptionKana(descStats);

    if (titleStats.kanaCount > 0) {
      if (hasHighTitleKana(titleStats)) {
        return { language: "ja", confidence: "high", reason: "title:kana" };
      }
      if (hasMediumTitleKana(titleStats)) {
        return { language: "ja", confidence: "medium", reason: "title:kana" };
      }
      if (trusted) {
        return { language: "ja", confidence: "high", reason: "trusted_channel" };
      }
      if (kanaChannel || kanaDesc) {
        return { language: "ja", confidence: "medium", reason: "channel_or_desc:kana" };
      }
      return { language: "", confidence: "low", reason: "title:low_kana" };
    }

    // Pure Hanzi (zero kana in title): only Japanese if channel is trusted or kana-evidenced.
    if (titleStats.hanziCount > 0) {
      if (trusted) {
        return { language: "ja", confidence: "high", reason: "trusted_channel" };
      }
      if (kanaChannel || kanaDesc) {
        return { language: "ja", confidence: "medium", reason: "channel_or_desc:kana" };
      }
      return { language: "", confidence: "low", reason: "hanzi_no_kana" };
    }

    // Latin / romaji / symbol titles
    if (trusted) {
      return { language: "ja", confidence: "high", reason: "trusted_channel" };
    }
    if (kanaChannel || kanaDesc) {
      return { language: "ja", confidence: "medium", reason: "channel_or_desc:kana" };
    }

    return { language: "", confidence: "unknown", reason: "unknown" };
  }

  /**
   * Determine whether a history video should undergo Innertube player enrichment.
   * Always enriches missing duration, pure-CJK/Hanzi, low-kana (< 4 kana), or ambiguous titles.
   */
  function needsLanguageEnrichment(v, opts) {
    if (!v || !v.videoId) return false;
    if (!(Number(v.durationSeconds) > 0)) return true;
    if (opts && opts.skipMusic === true && !v.category && !v.metaEnriched) return true;
    const preferJa = !opts || opts.preferJapanese !== false;
    if (!preferJa) return false;

    // Already has definitive spoken audio/ASR signal (or v2 cache entry with high/non_ja)
    if (
      normalizeLang(v.originalAudioLanguage) ||
      normalizeLang(v.defaultAudioLanguage) ||
      normalizeLang(v.asrLanguage)
    ) {
      return false;
    }
    if (v.metaEnriched) {
      if (v.languageConfidence === "high" || v.languageConfidence === "non_ja") {
        return false;
      }
      // Already fetched player metadata and no spoken track existed — don't re-fetch
      return false;
    }

    const stats = analyzeScript(v.title);
    // Pure Hanzi (0 kana) -> ALWAYS enrich (Chinese vs pure-Kanji JP)
    if (stats.hanziCount > 0 && stats.kanaCount === 0) return true;
    // Low kana (< 4) -> ALWAYS enrich (includes Latin and short/incidental kana)
    if (stats.kanaCount < 4) return true;
    // >= 4 kana but weak JP letter ratio (e.g. "I tried ラーメン in Tokyo") -> ALWAYS enrich
    if (!hasHighTitleKana(stats)) return true;
    return false;
  }

  /**
   * Priority score for history enrichment queue (higher = enriched first).
   * Prioritizes videos with kana, trusted/allowlisted channels, or high watch progress
   * before unknown Latin titles so English history does not starve Japanese enrichment.
   */
  function enrichmentPriority(v, opts) {
    if (!v) return 0;
    let score = 0;
    const titleStats = analyzeScript(v.title);
    const chStats = analyzeScript(v.channelTitle);
    const trusted = isChannelTrusted(v, opts);
    const hasKana = titleStats.kanaCount > 0 || chStats.kanaCount > 0;
    const missingDuration = !(Number(v.durationSeconds) > 0);
    const pct =
      v.percentWatched != null && Number.isFinite(Number(v.percentWatched))
        ? Number(v.percentWatched)
        : null;
    const thrPct =
      opts && Number.isFinite(Number(opts.threshold))
        ? Number(opts.threshold) * 100
        : 80;

    if (trusted) score += 60;
    if (hasKana) score += 50;
    if (titleStats.hanziCount > 0 && titleStats.kanaCount === 0) score += 25;
    if (pct != null && pct >= thrPct) score += 40;
    else if (pct != null && pct > 0) score += 20;
    if (missingDuration) score += hasKana || trusted ? 30 : 10;
    return score;
  }

  /**
   * Detect YouTube Shorts (supports Shorts up to 180s without false-blocking normal
   * 2-3 minute landscape videos).
   */
  function isShortVideo(meta) {
    if (!meta || typeof meta !== "object") return false;
    if (meta.isShort === true) return true;
    if (meta.isShortsUrl === true) return true;
    if (meta.hasReelWatchEndpoint === true) return true;
    if (meta.isShortsLockup === true) return true;
    if (meta.url && /\/shorts\//i.test(String(meta.url))) return true;
    if (meta.durationText && /^shorts?$/i.test(String(meta.durationText).trim())) return true;
    return false;
  }

  /**
   * Strictly match YouTube's "Music" category (opt-in skipMusic, default false).
   * Never matches titles containing "BGM" or "karaoke".
   */
  function isMusicCategory(meta) {
    if (!meta || typeof meta !== "object") return false;
    return String(meta.category || "").trim().toLowerCase() === "music";
  }

  /**
   * True ONLY when a broadcast is currently live (never archived DVR VODs).
   */
  function isCurrentlyLive(meta) {
    if (!meta || typeof meta !== "object") return false;
    if (typeof meta.isLiveNow === "boolean") return meta.isLiveNow;
    return meta.isLive === true;
  }

  const api = {
    normalizeLang,
    parseAudioTrackLang,
    extractOriginalAudioLanguage,
    extractSpokenSignalsFromPlayer,
    analyzeScript,
    normChannelToken,
    classifyVideoLanguage,
    needsLanguageEnrichment,
    enrichmentPriority,
    isChannelTrusted,
    isShortVideo,
    isMusicCategory,
    isCurrentlyLive,
  };

  if (root && typeof root === "object") {
    root.ImmersionLangFilter = api;
  }
  if (typeof globalThis !== "undefined") {
    globalThis.ImmersionLangFilter = api;
  }
  if (typeof self !== "undefined") {
    self.ImmersionLangFilter = api;
  }
  if (typeof module !== "undefined" && module.exports) {
    module.exports = api;
  }
})(
  typeof globalThis !== "undefined"
    ? globalThis
    : typeof self !== "undefined"
      ? self
      : typeof window !== "undefined"
        ? window
        : this
);
