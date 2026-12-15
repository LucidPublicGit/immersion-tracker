const { test } = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const vm = require("node:vm");
const path = require("node:path");

const ROOT = path.join(__dirname, "..");
const EXT_DIR = path.join(ROOT, "extension");
const langFilter = require(path.join(EXT_DIR, "lang-filter.js"));

// ---------------------------------------------------------------------------
// 1. Packaging & manifest wiring assertions
// ---------------------------------------------------------------------------

test("manifest.json registers lang-filter.js before content.js and background.js, and declares a valid semver version", () => {
  const manifest = JSON.parse(
    fs.readFileSync(path.join(EXT_DIR, "manifest.json"), "utf8")
  );
  assert.match(manifest.version, /^\d+\.\d+\.\d+$/);

  const isolatedScript = manifest.content_scripts.find(
    (cs) => Array.isArray(cs.js) && cs.js.includes("content.js")
  );
  assert.ok(isolatedScript, "expected content_scripts entry with content.js");
  const lfIdx = isolatedScript.js.indexOf("lang-filter.js");
  const contentIdx = isolatedScript.js.indexOf("content.js");
  assert.ok(lfIdx >= 0, "lang-filter.js must be registered in content_scripts");
  assert.ok(
    lfIdx < contentIdx,
    "lang-filter.js must load before content.js in content_scripts"
  );

  const bgScripts = manifest.background && manifest.background.scripts;
  assert.ok(Array.isArray(bgScripts), "background.scripts must be an array");
  const bgLfIdx = bgScripts.indexOf("lang-filter.js");
  const bgIdx = bgScripts.indexOf("background.js");
  assert.ok(bgLfIdx >= 0, "lang-filter.js must be registered in background.scripts");
  assert.ok(
    bgLfIdx < bgIdx,
    "lang-filter.js must load before background.js in background.scripts"
  );
});

test("pack-extension.ps1 packages lang-filter.js and background.js imports it for service workers", () => {
  const ps1 = fs.readFileSync(
    path.join(ROOT, "scripts", "pack-extension.ps1"),
    "utf8"
  );
  const filesBlockMatch = ps1.match(/\$files\s*=\s*@\(([\s\S]*?)\)/);
  assert.ok(filesBlockMatch, "expected $files allowlist in pack-extension.ps1");
  assert.match(
    filesBlockMatch[1],
    /"lang-filter\.js"/,
    "lang-filter.js must be listed in pack-extension.ps1 $files allowlist"
  );

  const bgSrc = fs.readFileSync(path.join(EXT_DIR, "background.js"), "utf8");
  assert.match(
    bgSrc,
    /importScripts\(["']lang-filter\.js["']\)/,
    "background.js must importScripts('lang-filter.js') for Chromium MV3 service workers"
  );
});

// ---------------------------------------------------------------------------
// 2. Shared multi-signal Japanese classifier unit tests
// ---------------------------------------------------------------------------

test("spoken audio & ASR priority: JP video with manual EN captions classifies ja(high)", () => {
  const playerResponse = {
    videoDetails: {
      videoId: "holo1234567",
      title: "Dogen Japanese Pitch Accent Lesson #12",
      author: "Dogen",
      channelId: "UCSX-2wP9h12345678901234",
      lengthSeconds: "720",
      isLive: false,
      isLiveContent: false,
    },
    captions: {
      playerCaptionsTracklistRenderer: {
        captionTracks: [
          { languageCode: "en", vssId: ".en", name: { simpleText: "English" } },
          { languageCode: "ja", vssId: "a.ja", kind: "asr" },
        ],
      },
    },
  };

  const sig = langFilter.extractSpokenSignalsFromPlayer(playerResponse);
  assert.equal(sig.asrLanguage, "ja");
  assert.deepEqual(sig.captionLanguages.sort(), ["en", "ja"]);

  const cls = langFilter.classifyVideoLanguage(sig);
  assert.equal(cls.language, "ja");
  assert.equal(cls.confidence, "high");
  assert.equal(cls.reason, "asr:ja");
});

test("originalAudioLanguage ignores auto-dubbed English track and selects original Japanese", () => {
  const playerResponse = {
    videoDetails: {
      videoId: "dub12345678",
      title: "Cooking Vlog in Tokyo",
      author: "Kimagure Cook",
      channelId: "UCaak9sggUeIBPOd8iK_BXcQ",
      lengthSeconds: "900",
    },
    streamingData: {
      adaptiveFormats: [
        {
          mimeType: 'audio/mp4; codecs="mp4a.40.2"',
          audioTrack: {
            id: "en.1",
            displayName: "English (auto-dubbed)",
            audioIsDefault: true,
            isAutoDubbed: true,
          },
        },
        {
          mimeType: 'audio/mp4; codecs="mp4a.40.2"',
          audioTrack: {
            id: "ja.4",
            displayName: "Japanese (original)",
            audioIsDefault: false,
            isAutoDubbed: false,
          },
        },
      ],
    },
  };

  const orig = langFilter.extractOriginalAudioLanguage(playerResponse);
  assert.equal(orig, "ja");

  const sig = langFilter.extractSpokenSignalsFromPlayer(playerResponse);
  const cls = langFilter.classifyVideoLanguage(sig);
  assert.equal(cls.language, "ja");
  assert.equal(cls.confidence, "high");
  assert.equal(cls.reason, "audio:ja");
});

test("explicit non-JP spoken audio/ASR overrides JP title & translated JP manual captions", () => {
  const playerResponse = {
    videoDetails: {
      videoId: "enjp1234567",
      title: "日本語を30日間勉強してみた！My Japanese Journey",
      author: "English Polyglot",
      channelId: "UCenglish12345678901234",
      defaultAudioLanguage: "en-US",
      lengthSeconds: "600",
    },
    captions: {
      playerCaptionsTracklistRenderer: {
        captionTracks: [
          // Manual translated Japanese subtitles must NEVER override spoken English!
          { languageCode: "ja", vssId: ".ja" },
          { languageCode: "en", vssId: "a.en", kind: "asr" },
        ],
      },
    },
  };

  const sig = langFilter.extractSpokenSignalsFromPlayer(playerResponse);
  const cls = langFilter.classifyVideoLanguage(sig);
  assert.equal(cls.language, "en");
  assert.equal(cls.confidence, "non_ja");
  assert.equal(cls.reason, "audio:en");
});

test("manual translated JP captions alone (no spoken/ASR) never mark English video as ja", () => {
  const playerResponse = {
    videoDetails: {
      videoId: "mansub12345",
      title: "How Rocket Engines Work",
      author: "Everyday Science",
      channelId: "UCscience12345678901234",
      lengthSeconds: "900",
    },
    captions: {
      playerCaptionsTracklistRenderer: {
        captionTracks: [{ languageCode: "ja", vssId: ".ja" }],
      },
    },
  };
  const sig = langFilter.extractSpokenSignalsFromPlayer(playerResponse);
  assert.equal(sig.asrLanguage, "");
  assert.equal(sig.originalAudioLanguage, "");
  assert.equal(sig.defaultAudioLanguage, "");

  const cls = langFilter.classifyVideoLanguage(sig);
  assert.equal(cls.language, "");
  assert.equal(cls.confidence, "unknown");
});

test("kana vs hanzi fallback: accepts genuine JP, rejects clickbait & Chinese, rescues pure-Kanji JP on JP channel", () => {
  // Genuine short Japanese titles
  const jp1 = langFilter.classifyVideoLanguage({ title: "日本語で雑談" });
  assert.equal(jp1.language, "ja");
  assert.equal(jp1.confidence, "high");

  const jp2 = langFilter.classifyVideoLanguage({ title: "東京ラーメン巡り" });
  assert.equal(jp2.language, "ja");
  assert.equal(jp2.confidence, "high");

  // English clickbait with incidental katakana -> rejected as low
  const clickbait1 = langFilter.classifyVideoLanguage({
    title: "I tried ラーメン in Tokyo",
    channelTitle: "Abroad in Japan",
  });
  assert.equal(clickbait1.language, "");
  assert.equal(clickbait1.confidence, "low");

  const clickbait2 = langFilter.classifyVideoLanguage({
    title: "Trying ラーメン in Tokyo",
    channelTitle: "Food Traveler",
  });
  assert.equal(clickbait2.language, "");
  assert.equal(clickbait2.confidence, "low");

  // Pure Chinese (zero kana, non-JP channel) -> rejected as hanzi_no_kana
  const chinese = langFilter.classifyVideoLanguage({
    title: "今天去東京旅遊",
    channelTitle: "小明旅遊頻道",
  });
  assert.equal(chinese.language, "");
  assert.equal(chinese.confidence, "low");
  assert.equal(chinese.reason, "hanzi_no_kana");

  // Pure-Kanji Japanese title on kana-named JP channel -> accepted
  const kanjiKanaCh = langFilter.classifyVideoLanguage({
    title: "東京散歩",
    channelTitle: "東京さんぽチャンネル",
  });
  assert.equal(kanjiKanaCh.language, "ja");
  assert.equal(kanjiKanaCh.confidence, "medium");

  // Pure-Kanji Japanese title on trusted/allowlisted JP channel -> accepted (high)
  const kanjiTrusted = langFilter.classifyVideoLanguage(
    {
      title: "東京散歩",
      channelId: "UCtrustedjp123456789012",
      channelTitle: "Tokyo Walk",
    },
    { trustedChannels: ["UCtrustedjp123456789012"] }
  );
  assert.equal(kanjiTrusted.language, "ja");
  assert.equal(kanjiTrusted.confidence, "high");
  assert.equal(kanjiTrusted.reason, "trusted_channel");

  // Latin title on kana-named JP channel or with JP description -> accepted (medium)
  const latinJpChannel = langFilter.classifyVideoLanguage({
    title: "Minecraft #12",
    channelTitle: "ホロライブ切り抜き",
  });
  assert.equal(latinJpChannel.language, "ja");
  assert.equal(latinJpChannel.confidence, "medium");

  const latinJpDesc = langFilter.classifyVideoLanguage({
    title: "Minecraft #12",
    channelTitle: "Kuzuha",
    description: "今日はマインクラフトをやりながら雑談していきます！ぜひ見てね。",
  });
  assert.equal(latinJpDesc.language, "ja");
  assert.equal(latinJpDesc.confidence, "medium");
  assert.equal(latinJpDesc.reason, "channel_or_desc:kana");
});

test("content-type helpers: archived DVR VODs are not live, Shorts up to 180s without false-blocking landscape, opt-in Music category", () => {
  // Archived DVR VOD: isLive=false, isLiveContent=true, isLiveDvrEnabled=true -> NOT live!
  const vodSig = langFilter.extractSpokenSignalsFromPlayer({
    videoDetails: {
      videoId: "vod12345678",
      title: "アーカイブ雑談配信",
      isLive: false,
      isLiveContent: true,
      isLiveDvrEnabled: true,
      lengthSeconds: "7200",
    },
    microformat: {
      playerMicroformatRenderer: {
        category: "Entertainment",
        liveBroadcastDetails: { isLiveNow: false },
      },
    },
  });
  assert.equal(vodSig.isLiveNow, false);
  assert.equal(vodSig.isLive, false);
  assert.equal(vodSig.isLiveContent, true);
  assert.equal(langFilter.isCurrentlyLive(vodSig), false);

  // Active livestream -> IS live!
  const liveSig = langFilter.extractSpokenSignalsFromPlayer({
    videoDetails: {
      videoId: "live1234567",
      title: "生放送中！",
      isLive: true,
      isLiveContent: true,
    },
  });
  assert.equal(liveSig.isLiveNow, true);
  assert.equal(langFilter.isCurrentlyLive(liveSig), true);

  // Shorts up to 180s vs normal 150s landscape video
  assert.equal(
    langFilter.isShortVideo({
      url: "https://www.youtube.com/shorts/abc12345678",
      durationSeconds: 150,
    }),
    true
  );
  assert.equal(
    langFilter.isShortVideo({
      url: "https://www.youtube.com/watch?v=abc12345678",
      durationSeconds: 150,
      isShort: false,
    }),
    false
  );

  // Music category strictly matches category === "Music", never zatsudan with BGM/karaoke in title
  assert.equal(
    langFilter.isMusicCategory({
      title: "深夜の雑談 BGM karaoke 歌枠",
      category: "Entertainment",
    }),
    false
  );
  assert.equal(
    langFilter.isMusicCategory({
      title: "Official MV",
      category: "Music",
    }),
    true
  );
});

test("enrichment prioritization & needsLanguageEnrichment", () => {
  // Pure Hanzi & clickbait MUST enrich even when duration is known
  assert.equal(
    langFilter.needsLanguageEnrichment({
      videoId: "cn123456789",
      title: "今天去東京旅遊",
      durationSeconds: 600,
    }),
    true
  );
  assert.equal(
    langFilter.needsLanguageEnrichment({
      videoId: "cb123456789",
      title: "I tried ラーメン in Tokyo",
      durationSeconds: 600,
    }),
    true
  );
  // High-confidence kana title with known duration does NOT need slow enrichment
  assert.equal(
    langFilter.needsLanguageEnrichment({
      videoId: "jp123456789",
      title: "東京ラーメン巡りレビュー動画",
      durationSeconds: 600,
    }),
    false
  );

  const latinUnknown = { videoId: "lat1", title: "Random Vlog", durationSeconds: 600 };
  const kanaHighProg = {
    videoId: "jp1",
    title: "日本語の雑談",
    durationSeconds: 600,
    percentWatched: 95,
  };
  const trustedCh = {
    videoId: "tr1",
    title: "Minecraft #99",
    channelId: "UCtrusted12345678901234",
    durationSeconds: 600,
  };
  const opts = { trustedChannels: ["UCtrusted12345678901234"], threshold: 0.9 };
  assert.ok(
    langFilter.enrichmentPriority(kanaHighProg, opts) >
      langFilter.enrichmentPriority(latinUnknown, opts)
  );
  assert.ok(
    langFilter.enrichmentPriority(trustedCh, opts) >
      langFilter.enrichmentPriority(latinUnknown, opts)
  );
});

// ---------------------------------------------------------------------------
// 3. page-bridge.js + content.js SPA contamination, DVR VOD & canonical UC IDs
// ---------------------------------------------------------------------------

test("page-bridge.js prefers #movie_player over stale ytInitialPlayerResponse and verifies videoId", () => {
  const bridgeSrc = fs.readFileSync(path.join(EXT_DIR, "page-bridge.js"), "utf8");
  const posted = [];
  const listeners = {};
  let currentHref = "https://www.youtube.com/watch?v=jpVideoId22";
  let playerResp = {
    videoDetails: {
      videoId: "jpVideoId22",
      channelId: "UCcanonicalJp1234567890",
      author: "日本語チャンネル",
      title: "アーカイブ配信テスト",
      shortDescription: "日本語のアーカイブ動画です",
      lengthSeconds: "3600",
      defaultAudioLanguage: "ja",
      isLive: false,
      isLiveContent: true,
      isLiveDvrEnabled: true,
    },
    microformat: {
      playerMicroformatRenderer: {
        category: "Gaming",
        liveBroadcastDetails: { isLiveNow: false },
      },
    },
  };

  const ctx = vm.createContext({
    URL,
    console: { info() {}, warn() {}, error() {} },
    setTimeout: () => 1,
    window: {
      get location() {
        return { href: currentHref, pathname: new URL(currentHref).pathname };
      },
      // Stale ytInitialPlayerResponse from an earlier English video!
      ytInitialPlayerResponse: {
        videoDetails: {
          videoId: "enVideoId11",
          channelId: "UCstaleEn12345678901234",
          title: "Stale English Video",
          defaultAudioLanguage: "en",
          isLive: true,
        },
      },
      postMessage(msg) {
        posted.push(msg);
      },
      addEventListener(ev, fn) {
        listeners[ev] = fn;
      },
    },
    document: {
      querySelector(sel) {
        if (sel === "#movie_player") {
          return { getPlayerResponse: () => playerResp };
        }
        return null;
      },
      addEventListener(ev, fn) {
        listeners[ev] = fn;
      },
    },
  });

  vm.runInContext(bridgeSrc, ctx);

  const metaMsg = posted.find((m) => m.type === "VIDEO_META");
  assert.ok(metaMsg, "expected VIDEO_META message");
  assert.equal(metaMsg.payload.videoId, "jpVideoId22");
  assert.equal(metaMsg.payload.channelId, "UCcanonicalJp1234567890");
  assert.equal(metaMsg.payload.defaultAudioLanguage, "ja");
  assert.equal(metaMsg.payload.isLiveNow, false);
  assert.equal(metaMsg.payload.isLive, false);
  assert.equal(metaMsg.payload.isLiveContent, true);

  // Now simulate SPA navigation to a 3rd video BEFORE #movie_player updates:
  // both #movie_player and ytInitialPlayerResponse are stale -> must NOT post VIDEO_META!
  posted.length = 0;
  currentHref = "https://www.youtube.com/watch?v=newVideo333";
  listeners["yt-navigate-finish"]();
  const staleMsg = posted.find((m) => m.type === "VIDEO_META");
  assert.equal(staleMsg, undefined, "must not publish stale VIDEO_META for mismatched videoId");
});

test("content.js discards mismatched VIDEO_META, prefers canonical UC channelId over DOM @handle, and allows archived DVR VODs", async () => {
  const lfSrc = fs.readFileSync(path.join(EXT_DIR, "lang-filter.js"), "utf8");
  const contentSrc = fs.readFileSync(path.join(EXT_DIR, "content.js"), "utf8");

  let messageHandler = null;
  let onRuntimeMessage = null;
  let intervalFn = null;
  const sentMessages = [];

  const video = {
    currentTime: 3500,
    duration: 3600,
    playbackRate: 1.0,
    paused: false,
    ended: false,
  };

  const elStub = () => ({
    style: {},
    textContent: "",
    hidden: true,
    setAttribute() {},
    appendChild() {},
    querySelectorAll: () => [],
    closest: () => null,
  });

  const channelLink = {
    textContent: "My JP Channel",
    getAttribute: () => "/@myjphandle",
  };

  const windowObj = {
    addEventListener(ev, fn) {
      if (ev === "message") messageHandler = fn;
    },
  };

  const ctx = vm.createContext({
    console: { info() {}, warn() {}, error() {} },
    URL,
    Date,
    isFinite,
    Number,
    Math,
    String,
    Array,
    Set,
    Boolean,
    Promise,
    setInterval(fn) {
      intervalFn = fn;
      return 1;
    },
    clearInterval() {},
    setTimeout: () => 1,
    clearTimeout() {},
    location: { href: "https://www.youtube.com/watch?v=vodVid12345" },
    window: windowObj,
    document: {
      title: "Archived Stream VOD - YouTube",
      documentElement: elStub(),
      body: elStub(),
      getElementById: () => null,
      createElement: () => elStub(),
      querySelector(sel) {
        if (sel === "video") return video;
        if (sel.includes("ytd-video-owner-renderer a[href*='/@']")) return channelLink;
        return null;
      },
      querySelectorAll: () => [],
      addEventListener() {},
    },
    chrome: {
      storage: {
        local: {
          get: (defaults) =>
            Promise.resolve(
              Object.assign({}, defaults, {
                enabled: true,
                preferJapanese: true,
                blockLive: true,
                threshold: 0.9,
                // Zero-tick fixture tests VOD/channelId metadata only (anti-scrub tested in extension-live-ux.test.cjs)
                minWatchedSeconds: 0,
              })
            ),
        },
      },
      runtime: {
        onMessage: {
          addListener(fn) {
            onRuntimeMessage = fn;
          },
        },
        sendMessage(msg) {
          sentMessages.push(msg);
          return Promise.resolve({ ok: true, entry: null });
        },
      },
    },
  });

  vm.runInContext(lfSrc, ctx);
  vm.runInContext(contentSrc, ctx);

  // Initial tick initializes STATE.videoId = "vodVid12345"
  intervalFn();
  await new Promise((r) => setImmediate(r));

  // Send a STALE VIDEO_META from a different video (English, live) -> MUST be discarded!
  messageHandler({
    source: windowObj,
    data: {
      source: "immersion-tracker-page-bridge",
      type: "VIDEO_META",
      payload: {
        videoId: "staleEnVid99",
        channelId: "UCstale0000000000000000",
        defaultAudioLanguage: "en",
        isLiveNow: true,
        isLive: true,
      },
    },
  });

  // Send matching VIDEO_META for the archived DVR VOD with canonical UC channelId & JA ASR
  messageHandler({
    source: windowObj,
    data: {
      source: "immersion-tracker-page-bridge",
      type: "VIDEO_META",
      payload: {
        videoId: "vodVid12345",
        channelId: "UCcanonicalJp98765432100",
        channelTitle: "My JP Channel",
        title: "Archived Stream VOD",
        asrLanguage: "ja",
        category: "Gaming",
        isLiveNow: false,
        isLive: false,
        isLiveContent: true,
        isShort: false,
        durationSeconds: 3600,
      },
    },
  });

  // Query GET_PAGE_STATUS -> must NOT be blocked as Live, must report canonical UC channelId & ja(high)
  const status = await new Promise((resolve) => {
    onRuntimeMessage({ type: "GET_PAGE_STATUS" }, null, resolve);
  });
  assert.equal(status.watch.videoId, "vodVid12345");
  assert.equal(status.watch.channelId, "UCcanonicalJp98765432100");
  assert.equal(status.watch.isLive, false);
  assert.equal(status.watch.isLiveNow, false);
  assert.equal(status.watch.isLiveContent, true);
  assert.equal(status.watch.language, "ja");
  assert.equal(status.watch.languageConfidence, "high");
  assert.equal(status.watch.skipReason, null);

  // Trigger completion report -> payload must send canonical UC channel_id + language metadata
  video.ended = true;
  intervalFn();
  await new Promise((r) => setImmediate(r));
  await new Promise((r) => setImmediate(r));

  const completeMsg = sentMessages.find((m) => m.type === "YOUTUBE_COMPLETE");
  assert.ok(completeMsg, "archived DVR VOD should report YOUTUBE_COMPLETE");
  assert.equal(completeMsg.payload.channel_id, "UCcanonicalJp98765432100");
  assert.equal(completeMsg.payload.detected_language, "ja");
  assert.equal(completeMsg.payload.language_confidence, "high");
  assert.equal(completeMsg.payload.category, "Gaming");
});

// ---------------------------------------------------------------------------
// 4. background.js: lockupViewModel channelId, cache v2 migration & enrichment
// ---------------------------------------------------------------------------

test("background.js extracts lockupViewModel UC channelId, migrates v1 cache, and classifies via lang-filter", async () => {
  const lfSrc = fs.readFileSync(path.join(EXT_DIR, "lang-filter.js"), "utf8");
  const sharedSrc = fs.readFileSync(path.join(EXT_DIR, "shared.js"), "utf8");
  const bgSrc = fs.readFileSync(path.join(EXT_DIR, "background.js"), "utf8");

  let onMessageListener = null;
  const playerFetchedIds = [];

  // Seed a stale v1 cache entry (no v: 2) for "dogenVid123" that was poisoned as "en"
  const store = {
    serverUrl: "http://127.0.0.1:8000",
    webhookSecret: "sec",
    enabled: true,
    preferJapanese: true,
    blockLive: true,
    blockShorts: true,
    threshold: 0.9,
    minWatchedSeconds: 300,
    ytVideoMetaCache: {
      dogenVid123: {
        durationSeconds: 900,
        language: "en",
        title: "Dogen Pitch Accent",
        at: Date.now(),
      },
    },
  };

  // Build synthetic /feed/history HTML containing lockupViewModel cards
  const initialData = {
    contents: {
      itemSectionRenderer: {
        header: {
          itemSectionHeaderRenderer: { title: { simpleText: "Today" } },
        },
        contents: [
          // 1. Hololive/Dogen lockupViewModel with UC browseId + stale v1 cache -> must re-fetch & pass as ja!
          {
            lockupViewModel: {
              contentId: "dogenVid123",
              metadata: {
                lockupMetadataViewModel: {
                  title: { content: "Dogen Pitch Accent #5" },
                  image: {
                    decoratedAvatarViewModel: {
                      rendererContext: {
                        commandContext: {
                          onTap: {
                            innertubeCommand: {
                              browseEndpoint: {
                                browseId: "UCdogen1234567890123456",
                              },
                            },
                          },
                        },
                      },
                    },
                  },
                  contentMetadata: {
                    metadataRows: [{ metadataParts: [{ text: { content: "Dogen" } }] }],
                  },
                },
              },
              contentImage: {
                thumbnailViewModel: {
                  overlays: [
                    { thumbnailOverlayTimeStatusRenderer: { text: { simpleText: "15:00" } } },
                    { thumbnailOverlayResumePlaybackRenderer: { percentDurationWatched: 95 } },
                  ],
                },
              },
            },
          },
          // 2. Chinese video -> must be rejected!
          {
            lockupViewModel: {
              contentId: "cnVideo1234",
              metadata: {
                lockupMetadataViewModel: {
                  title: { content: "今天去東京旅遊" },
                  contentMetadata: {
                    metadataRows: [{ metadataParts: [{ text: { content: "小明頻道" } }] }],
                  },
                },
              },
              contentImage: {
                thumbnailViewModel: {
                  overlays: [
                    { thumbnailOverlayTimeStatusRenderer: { text: { simpleText: "12:00" } } },
                    { thumbnailOverlayResumePlaybackRenderer: { percentDurationWatched: 100 } },
                  ],
                },
              },
            },
          },
          // 3. Clickbait EN video with ramen katakana -> must be rejected!
          {
            lockupViewModel: {
              contentId: "ramenEn1234",
              metadata: {
                lockupMetadataViewModel: {
                  title: { content: "Trying ラーメン in Tokyo" },
                  contentMetadata: {
                    metadataRows: [{ metadataParts: [{ text: { content: "Food Vlog" } }] }],
                  },
                },
              },
              contentImage: {
                thumbnailViewModel: {
                  overlays: [
                    { thumbnailOverlayTimeStatusRenderer: { text: { simpleText: "10:00" } } },
                    { thumbnailOverlayResumePlaybackRenderer: { percentDurationWatched: 95 } },
                  ],
                },
              },
            },
          },
          // 4. Archived DVR VOD (isLiveContent=true, isLive=false) -> must NOT be blocked!
          {
            lockupViewModel: {
              contentId: "vodArch1234",
              metadata: {
                lockupMetadataViewModel: {
                  title: { content: "雑談アーカイブ配信" },
                  contentMetadata: {
                    metadataRows: [{ metadataParts: [{ text: { content: "JP VTuber" } }] }],
                  },
                },
              },
              contentImage: {
                thumbnailViewModel: {
                  overlays: [
                    { thumbnailOverlayTimeStatusRenderer: { text: { simpleText: "1:00:00" } } },
                    { thumbnailOverlayResumePlaybackRenderer: { percentDurationWatched: 95 } },
                  ],
                },
              },
            },
          },
        ],
      },
    },
  };

  const historyHtml =
    '<html><script>ytcfg.set({"LOGGED_IN":true,"INNERTUBE_API_KEY":"TESTKEY","INNERTUBE_CLIENT_VERSION":"2.20260101.00.00"});' +
    "var ytInitialData = " +
    JSON.stringify(initialData) +
    ";</script></html>";

  const playerResponses = {
    dogenVid123: {
      videoDetails: {
        videoId: "dogenVid123",
        title: "Dogen Pitch Accent #5",
        channelId: "UCdogen1234567890123456",
        author: "Dogen",
        lengthSeconds: "900",
      },
      microformat: { playerMicroformatRenderer: { category: "Education" } },
      captions: {
        playerCaptionsTracklistRenderer: {
          captionTracks: [
            { languageCode: "en", vssId: ".en" },
            { languageCode: "ja", vssId: "a.ja", kind: "asr" },
          ],
        },
      },
    },
    cnVideo1234: {
      videoDetails: {
        videoId: "cnVideo1234",
        title: "今天去東京旅遊",
        channelId: "UCchina1234567890123456",
        author: "小明頻道",
        lengthSeconds: "720",
        defaultAudioLanguage: "zh-TW",
      },
      microformat: { playerMicroformatRenderer: { category: "Travel" } },
    },
    ramenEn1234: {
      videoDetails: {
        videoId: "ramenEn1234",
        title: "Trying ラーメン in Tokyo",
        channelId: "UCfood12345678901234567",
        author: "Food Vlog",
        lengthSeconds: "600",
        defaultAudioLanguage: "en",
      },
      microformat: { playerMicroformatRenderer: { category: "Entertainment" } },
    },
    vodArch1234: {
      videoDetails: {
        videoId: "vodArch1234",
        title: "雑談アーカイブ配信",
        channelId: "UCvtuber123456789012345",
        author: "JP VTuber",
        lengthSeconds: "3600",
        isLive: false,
        isLiveContent: true,
        isLiveDvrEnabled: true,
      },
      microformat: {
        playerMicroformatRenderer: {
          category: "Entertainment",
          liveBroadcastDetails: { isLiveNow: false },
        },
      },
    },
  };

  const chromeMock = {
    runtime: {
      onInstalled: { addListener() {} },
      onStartup: { addListener() {} },
      onMessage: {
        addListener(fn) {
          onMessageListener = fn;
        },
      },
    },
    action: {
      setIcon: () => Promise.resolve(),
      setTitle: () => Promise.resolve(),
      setBadgeText: () => Promise.resolve(),
      setBadgeBackgroundColor: () => Promise.resolve(),
    },
    alarms: {
      create() {},
      clear: () => Promise.resolve(true),
      onAlarm: { addListener() {} },
    },
    storage: {
      local: {
        get: (keys) => {
          if (keys == null) return Promise.resolve(Object.assign({}, store));
          if (typeof keys === "object" && !Array.isArray(keys)) {
            const out = Object.assign({}, keys);
            for (const k of Object.keys(keys)) {
              if (Object.prototype.hasOwnProperty.call(store, k)) out[k] = store[k];
            }
            return Promise.resolve(out);
          }
          return Promise.resolve(Object.assign({}, store));
        },
        set: (patch) => {
          Object.assign(store, patch);
          return Promise.resolve();
        },
      },
      onChanged: { addListener() {} },
    },
  };

  const ctx = vm.createContext({
    console: { info() {}, warn() {}, error() {} },
    URL,
    Date,
    Map,
    Set,
    Math,
    Number,
    String,
    Array,
    Object,
    Boolean,
    JSON,
    Promise,
    setTimeout: () => 1,
    clearTimeout() {},
    chrome: chromeMock,
    fetch: (url, opts) => {
      const s = String(url);
      if (s.includes("/feed/history")) {
        return Promise.resolve({
          ok: true,
          status: 200,
          text: () => Promise.resolve(historyHtml),
        });
      }
      if (s.includes("/youtubei/v1/player")) {
        const body = JSON.parse(opts.body);
        playerFetchedIds.push(body.videoId);
        return Promise.resolve({
          ok: true,
          status: 200,
          json: () => Promise.resolve(playerResponses[body.videoId] || {}),
        });
      }
      if (s.includes("/api/youtube/check-ids")) {
        const body = JSON.parse(opts.body);
        return Promise.resolve({
          ok: true,
          status: 200,
          json: () => Promise.resolve({ known: {}, unknown: body.video_ids || [] }),
        });
      }
      return Promise.resolve({
        ok: true,
        status: 200,
        json: () => Promise.resolve({}),
      });
    },
  });

  vm.runInContext(lfSrc, ctx);
  vm.runInContext(sharedSrc, ctx);
  vm.runInContext(bgSrc, ctx);

  const scanRes = await new Promise((resolve) => {
    onMessageListener(
      { type: "HISTORY_SCAN", opts: { lookbackDays: 7, applyFilters: true } },
      null,
      resolve
    );
  });

  assert.equal(scanRes.ok, true);
  // Stale v1 cache for dogenVid123 MUST have been invalidated and re-fetched
  assert.ok(
    playerFetchedIds.includes("dogenVid123"),
    "stale v1 cache entry must be re-fetched"
  );
  // Pure Hanzi & clickbait MUST have been enriched
  assert.ok(playerFetchedIds.includes("cnVideo1234"));
  assert.ok(playerFetchedIds.includes("ramenEn1234"));

  const readyIds = scanRes.candidates.map((c) => c.videoId);
  assert.ok(readyIds.includes("dogenVid123"), "Dogen JP video with manual EN subs must be ready");
  assert.ok(readyIds.includes("vodArch1234"), "archived DVR VOD must NOT be blocked");
  assert.ok(!readyIds.includes("cnVideo1234"), "Chinese video must be rejected");
  assert.ok(!readyIds.includes("ramenEn1234"), "English ramen clickbait must be rejected");

  const dogenRow = scanRes.candidates.find((c) => c.videoId === "dogenVid123");
  assert.equal(dogenRow.channelId, "UCdogen1234567890123456");
  assert.equal(dogenRow.language, "ja");
  assert.equal(dogenRow.languageConfidence, "high");
  assert.equal(dogenRow.category, "Education");

  // Saved cache entry must be v2 with confidence & category
  const cachedDogen = store.ytVideoMetaCache && store.ytVideoMetaCache.dogenVid123;
  assert.ok(cachedDogen);
  assert.equal(cachedDogen.v, 2);
  assert.equal(cachedDogen.language, "ja");
  assert.equal(cachedDogen.languageConfidence, "high");
  assert.equal(cachedDogen.category, "Education");
});

// ---------------------------------------------------------------------------
// 5. Regression tests: SPA VIDEO_META race, case-insensitive uc... matching,
//    cache @handle -> UC upgrade, and permanent rejects for lang/music
// ---------------------------------------------------------------------------

test("content.js SPA race: accepts Video B VIDEO_META arriving before 2000ms interval and discards stale Video A", async () => {
  const lfSrc = fs.readFileSync(path.join(EXT_DIR, "lang-filter.js"), "utf8");
  const contentSrc = fs.readFileSync(path.join(EXT_DIR, "content.js"), "utf8");

  let messageHandler = null;
  let onRuntimeMessage = null;
  let intervalFn = null;
  const loc = { href: "https://www.youtube.com/watch?v=vidA1111111" };

  const video = {
    currentTime: 100,
    duration: 1200,
    playbackRate: 1.0,
    paused: false,
    ended: false,
  };

  const elStub = () => ({
    style: {},
    textContent: "",
    hidden: true,
    setAttribute() {},
    appendChild() {},
    querySelectorAll: () => [],
    closest: () => null,
  });

  const windowObj = {
    addEventListener(ev, fn) {
      if (ev === "message") messageHandler = fn;
    },
  };

  const ctx = vm.createContext({
    console: { info() {}, warn() {}, error() {} },
    URL,
    Date,
    isFinite,
    Number,
    Math,
    String,
    Array,
    Set,
    Boolean,
    Promise,
    setInterval(fn) {
      intervalFn = fn;
      return 1;
    },
    clearInterval() {},
    setTimeout: () => 1,
    clearTimeout() {},
    location: loc,
    window: windowObj,
    document: {
      title: "Video A - YouTube",
      documentElement: elStub(),
      body: elStub(),
      getElementById: () => null,
      createElement: () => elStub(),
      querySelector: (sel) => (sel === "video" ? video : null),
      querySelectorAll: () => [],
      addEventListener() {},
    },
    chrome: {
      storage: {
        local: {
          get: (defaults) =>
            Promise.resolve(
              Object.assign({}, defaults, {
                enabled: true,
                preferJapanese: true,
                // Legacy lowercased uc... in blocklist tests case-insensitive matching too
                channelBlocklist: "ucblockedmix123456789012",
              })
            ),
        },
      },
      runtime: {
        onMessage: {
          addListener(fn) {
            onRuntimeMessage = fn;
          },
        },
        sendMessage: () => Promise.resolve({ ok: true, entry: null }),
      },
    },
  });

  vm.runInContext(lfSrc, ctx);
  vm.runInContext(contentSrc, ctx);

  // Initialize on Video A (English)
  intervalFn();
  await new Promise((r) => setImmediate(r));
  messageHandler({
    source: windowObj,
    data: {
      source: "immersion-tracker-page-bridge",
      type: "VIDEO_META",
      payload: {
        videoId: "vidA1111111",
        channelId: "UCvideoAChan123456789012",
        defaultAudioLanguage: "en",
        isLiveNow: true,
      },
    },
  });

  // SPA navigation changes location.href to Video B BEFORE 2000ms interval ticks!
  loc.href = "https://www.youtube.com/watch?v=vidB2222222";

  // 1) Stale Video A VIDEO_META arrives after navigation -> MUST be discarded!
  messageHandler({
    source: windowObj,
    data: {
      source: "immersion-tracker-page-bridge",
      type: "VIDEO_META",
      payload: {
        videoId: "vidA1111111",
        channelId: "UCvideoAChan123456789012",
        defaultAudioLanguage: "en",
        isLiveNow: true,
      },
    },
  });

  // 2) Fresh Video B VIDEO_META arrives at 0ms/500ms BEFORE 2000ms interval -> MUST be accepted!
  messageHandler({
    source: windowObj,
    data: {
      source: "immersion-tracker-page-bridge",
      type: "VIDEO_META",
      payload: {
        videoId: "vidB2222222",
        channelId: "UCvideoBChan123456789012",
        channelTitle: "JP Creator B",
        title: "日本語動画B",
        originalAudioLanguage: "ja",
        category: "Education",
        isLiveNow: false,
      },
    },
  });

  // 3) Now the 2000ms interval fires -> must NOT reset/wipe Video B's accepted metadata!
  intervalFn();
  await new Promise((r) => setImmediate(r));

  const snap = await new Promise((resolve) => {
    onRuntimeMessage({ type: "GET_PAGE_STATUS" }, null, resolve);
  });
  assert.equal(snap.watch.videoId, "vidB2222222");
  assert.equal(snap.watch.channelId, "UCvideoBChan123456789012");
  assert.equal(snap.watch.language, "ja");
  assert.equal(snap.watch.languageConfidence, "high");
  assert.equal(snap.watch.isLiveNow, false);
  assert.equal(snap.watch.skipReason, null);

  // 4) Navigate to Video C whose canonical mixed-case UC matches legacy lowercased uc... blocklist!
  loc.href = "https://www.youtube.com/watch?v=vidC3333333";
  messageHandler({
    source: windowObj,
    data: {
      source: "immersion-tracker-page-bridge",
      type: "VIDEO_META",
      payload: {
        videoId: "vidC3333333",
        channelId: "UCBlockedMix123456789012",
        originalAudioLanguage: "ja",
        isLiveNow: false,
      },
    },
  });
  const snapC = await new Promise((resolve) => {
    onRuntimeMessage({ type: "GET_PAGE_STATUS" }, null, resolve);
  });
  assert.equal(snapC.watch.videoId, "vidC3333333");
  assert.equal(snapC.watch.channelOnBlocklist, true);
  assert.equal(snapC.watch.skipReason, "channel blocked");
});

test("case-insensitive uc... <-> UC... matching in lang-filter.js", () => {
  // Legacy lowercased uc... in trustedChannels matches canonical mixed-case UC...
  const cls1 = langFilter.classifyVideoLanguage(
    { title: "東京散歩", channelId: "UCMixedCase1234567890123" },
    { trustedChannels: ["ucmixedcase1234567890123"] }
  );
  assert.equal(cls1.language, "ja");
  assert.equal(cls1.confidence, "high");
  assert.equal(cls1.reason, "trusted_channel");

  // Mixed-case UC... in trustedChannels matches legacy lowercased uc...
  const cls2 = langFilter.classifyVideoLanguage(
    { title: "Minecraft #1", channelId: "ucmixedcase1234567890123" },
    { trustedChannels: ["UCMixedCase1234567890123"] }
  );
  assert.equal(cls2.language, "ja");
  assert.equal(cls2.confidence, "high");
  assert.equal(cls2.reason, "trusted_channel");
});

test("background.js treats non_japanese_language & music_category as permanent rejects and upgrades @handle from v2 cache", async () => {
  const lfSrc = fs.readFileSync(path.join(EXT_DIR, "lang-filter.js"), "utf8");
  const sharedSrc = fs.readFileSync(path.join(EXT_DIR, "shared.js"), "utf8");
  const bgSrc = fs.readFileSync(path.join(EXT_DIR, "background.js"), "utf8");

  let onMessageListener = null;
  const store = {
    serverUrl: "http://127.0.0.1:8000",
    webhookSecret: "sec",
    enabled: true,
    preferJapanese: true,
    channelBlocklist: "ucblockedlegacy123456789",
    ytVideoMetaCache: {
      cacheUpg123: {
        v: 2,
        durationSeconds: 900,
        language: "ja",
        languageConfidence: "high",
        languageReason: "audio:ja",
        originalAudioLanguage: "ja",
        channelId: "UCUpgradedCan12345678901",
        channelTitle: "Upgraded Channel",
        category: "Entertainment",
        isLiveNow: false,
        at: Date.now(),
      },
    },
  };

  const initialData = {
    contents: {
      itemSectionRenderer: {
        header: { itemSectionHeaderRenderer: { title: { simpleText: "Today" } } },
        contents: [
          // History card only has @handle -> v2 cache must upgrade channelId to canonical UC...
          {
            lockupViewModel: {
              contentId: "cacheUpg123",
              metadata: {
                lockupMetadataViewModel: {
                  title: { content: "日本語の雑談配信" },
                  contentMetadata: {
                    metadataRows: [
                      {
                        metadataParts: [
                          {
                            text: {
                              content: "Upgraded Channel",
                              commandRuns: [
                                {
                                  onTap: {
                                    innertubeCommand: {
                                      browseEndpoint: { canonicalBaseUrl: "/@upgradedhandle" },
                                    },
                                  },
                                },
                              ],
                            },
                          },
                        ],
                      },
                    ],
                  },
                },
              },
              contentImage: {
                thumbnailViewModel: {
                  overlays: [
                    { thumbnailOverlayTimeStatusRenderer: { text: { simpleText: "15:00" } } },
                    { thumbnailOverlayResumePlaybackRenderer: { percentDurationWatched: 95 } },
                  ],
                },
              },
            },
          },
          // History card with mixed-case UC matching legacy lowercased uc... blocklist -> must be filtered
          {
            lockupViewModel: {
              contentId: "blkLegacy12",
              metadata: {
                lockupMetadataViewModel: {
                  title: { content: "日本語のブロック対象" },
                  image: {
                    decoratedAvatarViewModel: {
                      rendererContext: {
                        commandContext: {
                          onTap: {
                            innertubeCommand: {
                              browseEndpoint: { browseId: "UCBlockedLegacy123456789" },
                            },
                          },
                        },
                      },
                    },
                  },
                  contentMetadata: {
                    metadataRows: [{ metadataParts: [{ text: { content: "Blocked Ch" } }] }],
                  },
                },
              },
              contentImage: {
                thumbnailViewModel: {
                  overlays: [
                    { thumbnailOverlayTimeStatusRenderer: { text: { simpleText: "15:00" } } },
                    { thumbnailOverlayResumePlaybackRenderer: { percentDurationWatched: 95 } },
                  ],
                },
              },
            },
          },
        ],
      },
    },
  };

  const historyHtml =
    '<html><script>ytcfg.set({"LOGGED_IN":true,"INNERTUBE_API_KEY":"TESTKEY"});' +
    "var ytInitialData = " +
    JSON.stringify(initialData) +
    ";</script></html>";

  const chromeMock = {
    runtime: {
      onInstalled: { addListener() {} },
      onStartup: { addListener() {} },
      onMessage: { addListener(fn) { onMessageListener = fn; } },
    },
    action: {
      setIcon: () => Promise.resolve(),
      setTitle: () => Promise.resolve(),
      setBadgeText: () => Promise.resolve(),
      setBadgeBackgroundColor: () => Promise.resolve(),
    },
    alarms: {
      create() {},
      clear: () => Promise.resolve(true),
      onAlarm: { addListener() {} },
    },
    storage: {
      local: {
        get: (keys) => {
          if (keys == null) return Promise.resolve(Object.assign({}, store));
          if (typeof keys === "object" && !Array.isArray(keys)) {
            const out = Object.assign({}, keys);
            for (const k of Object.keys(keys)) {
              if (Object.prototype.hasOwnProperty.call(store, k)) out[k] = store[k];
            }
            return Promise.resolve(out);
          }
          return Promise.resolve(Object.assign({}, store));
        },
        set: (patch) => {
          Object.assign(store, patch);
          return Promise.resolve();
        },
      },
      onChanged: { addListener() {} },
    },
  };

  const ctx = vm.createContext({
    console: { info() {}, warn() {}, error() {} },
    URL,
    Date,
    Map,
    Set,
    Math,
    Number,
    String,
    Array,
    Object,
    Boolean,
    JSON,
    Promise,
    setTimeout: () => 1,
    clearTimeout() {},
    chrome: chromeMock,
    fetch: (url, opts) => {
      const s = String(url);
      if (s.includes("/feed/history")) {
        return Promise.resolve({ ok: true, status: 200, text: () => Promise.resolve(historyHtml) });
      }
      if (s.includes("/api/youtube/check-ids")) {
        const body = JSON.parse(opts.body);
        return Promise.resolve({
          ok: true,
          status: 200,
          json: () => Promise.resolve({ known: {}, unknown: body.video_ids || [] }),
        });
      }
      if (s.includes("/api/webhooks/youtube")) {
        const body = JSON.parse(opts.body);
        const reason =
          body.video_id === "permLang123" ? "non_japanese_language:en" : "music_category";
        return Promise.resolve({
          ok: true,
          status: 200,
          json: () => Promise.resolve({ accepted: false, reason }),
        });
      }
      return Promise.resolve({ ok: true, status: 200, json: () => Promise.resolve({}) });
    },
  });

  vm.runInContext(lfSrc, ctx);
  vm.runInContext(sharedSrc, ctx);
  vm.runInContext(bgSrc, ctx);

  // 1) History scan upgrades @handle to canonical UC from v2 cache & blocks case-insensitive uc...
  const scanRes = await new Promise((resolve) => {
    onMessageListener(
      { type: "HISTORY_SCAN", opts: { lookbackDays: 7, applyFilters: true } },
      null,
      resolve
    );
  });
  assert.equal(scanRes.ok, true);
  assert.equal(scanRes.candidates.length, 1);
  assert.equal(scanRes.candidates[0].videoId, "cacheUpg123");
  assert.equal(scanRes.candidates[0].channelId, "UCUpgradedCan12345678901");

  // 2) Permanent reject for non_japanese_language:en and music_category -> status === "rejected"
  const rLang = await new Promise((resolve) => {
    onMessageListener(
      {
        type: "YOUTUBE_COMPLETE",
        payload: {
          video_id: "permLang123",
          title: "EN vid",
          duration_seconds: 600,
          watched_seconds: 600,
          ratio: 1.0,
        },
      },
      null,
      resolve
    );
  });
  assert.equal(rLang.entry.status, "rejected");
  assert.match(rLang.entry.lastError, /non-Japanese/i);

  const rMusic = await new Promise((resolve) => {
    onMessageListener(
      {
        type: "YOUTUBE_COMPLETE",
        payload: {
          video_id: "permMus1234",
          title: "MV",
          duration_seconds: 600,
          watched_seconds: 600,
          ratio: 1.0,
        },
      },
      null,
      resolve
    );
  });
  assert.equal(rMusic.entry.status, "rejected");
  assert.match(rMusic.entry.lastError, /Music category/i);
});

