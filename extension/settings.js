/* Settings page — advanced filters, connection, viewer allowlist. */

function setDetectPanel(state, title, detail) {
  const panel = document.getElementById("secViewer");
  if (!panel) return;
  panel.classList.remove("ok", "warn", "err");
  panel.classList.add("settings-block", "detect-panel");
  if (state) panel.classList.add(state);
  const det = document.getElementById("detected");
  const detD = document.getElementById("detectDetail");
  if (det) det.textContent = title;
  if (detD) detD.textContent = detail || "";
}

function setUseEnabled(on) {
  const btn = document.getElementById("useDetected");
  if (btn) btn.disabled = !on;
}

function fillHistoryAccountSelect(accounts, pinnedValue) {
  const select = document.getElementById("historyAuthUser");
  if (!select) return;
  const keep = pinnedValue != null ? String(pinnedValue) : select.value;
  select.replaceChildren();
  const auto = document.createElement("option");
  auto.value = "";
  auto.textContent = "Auto — match the viewer list";
  select.appendChild(auto);
  const seen = new Set([""]);
  for (const account of accounts || []) {
    if (account == null || account.authUser == null || account.authUser === "") continue;
    const value = String(account.authUser);
    if (seen.has(value)) continue;
    seen.add(value);
    const label =
      account.handle || account.channelId || account.email || account.name || "Account " + value;
    const opt = document.createElement("option");
    opt.value = value;
    opt.textContent =
      label + " · session " + value + (account.selected ? " · tab default" : "");
    select.appendChild(opt);
  }
  if (keep && !seen.has(keep)) {
    const opt = document.createElement("option");
    opt.value = keep;
    opt.textContent = "Session " + keep;
    select.appendChild(opt);
  }
  select.value = keep && [...select.options].some((opt) => opt.value === keep) ? keep : "";
}

async function detectViewer() {
  lastDetected = { handle: "", channelId: "" };
  setUseEnabled(false);

  setDetectPanel(
    "warn",
    "Checking…",
    "Listing signed-in YouTube accounts. The active YouTube tab stays as it is."
  );
  setStatus("Listing accounts…");

  const btn = document.getElementById("detect");
  if (btn) btn.disabled = true;
  try {
    const res = await runtimeSend({ type: "LIST_YOUTUBE_ACCOUNTS" });
    const accounts = (res && res.accounts) || [];
    fillHistoryAccountSelect(accounts, document.getElementById("historyAuthUser")?.value || "");
    const handle = ((res && res.viewerHandle) || "").trim();
    const channelId = ((res && res.viewerChannelId) || "").trim();
    const listed = accounts
      .map((account) => {
        const label = account.handle || account.channelId || account.email || account.name;
        if (!label && account.authUser == null) return "";
        return (label || "Account") + " (session " + account.authUser + ")";
      })
      .filter(Boolean);

    if (handle || channelId) {
      lastDetected = { handle, channelId };
      const lines = [];
      if (handle) lines.push("History import: " + handle);
      if (channelId) lines.push("Channel id: " + channelId);
      if (res && res.authUser != null) lines.push("Session index: " + res.authUser);
      if (listed.length) lines.push("", "Signed in: " + listed.join(", "));
      lines.push("", "The YouTube tab is left on whichever account is already active.");
      setDetectPanel("ok", handle || channelId, lines.join("\n"));
      setUseEnabled(true);
      setStatus("History account: " + (handle || channelId), "ok");
      return;
    }

    if (listed.length || (res && res.error)) {
      setDetectPanel(
        "err",
        "Immersion account is not signed in here",
        (listed.length ? "Signed in now: " + listed.join(", ") + "\n\n" : "") +
          "Add the Japanese account in this browser and leave the other one active, then List accounts again."
      );
      setStatus("History account is not in this browser", "err");
      return;
    }

    // Fallback: open YouTube tabs (content script may have richer DOM)
    if (api && api.tabs) {
      const tabs = await findYoutubeTabs();
      let lastErr = "";
      for (const tab of tabs) {
        if (!tab.id) continue;
        const page = await tabsSendMessage(tab.id, { type: "GET_PAGE_STATUS" });
        if (!page || page._error) {
          lastErr = (page && page._error) || "no response";
          continue;
        }
        const h = (page.viewerHandle || "").trim();
        const c = (page.viewerChannelId || "").trim();
        if (!h && !c) {
          lastErr = "signed-in channel not found yet on this tab";
          continue;
        }
        lastDetected = { handle: h, channelId: c };
        setDetectPanel(
          "ok",
          h || c,
          [h && "Handle: " + h, c && "Channel id: " + c, "Source: open-tab"]
            .filter(Boolean)
            .join("\n")
        );
        setUseEnabled(true);
        setStatus("Detected: " + (h || c), "ok");
        return;
      }
      if (tabs.length && lastErr) {
        setDetectPanel(
          "err",
          "Could not read signed-in account",
          "Detail: " + lastErr + "\n\nReload a YouTube tab, or type @handle manually / Pull from server."
        );
        setStatus("Detect failed — try Pull from server", "err");
        return;
      }
    }

    setDetectPanel(
      "err",
      "Could not detect account",
      "Sign into YouTube in this browser (any tab is fine), or set the viewer list manually / Pull from server."
    );
    setStatus("Detect failed — type handle or pull server config", "err");
  } finally {
    if (btn) btn.disabled = false;
  }
}

/**
 * Fill empty viewer / channel lists from tracker server config.
 * force=true overwrites local lists with server values.
 */
async function pullServerAllowlists(opts) {
  const force = !!(opts && opts.force);
  setStatus(force ? "Pulling server lists (overwrite)…" : "Pulling server lists…");
  const res = await runtimeSend({
    type: "PULL_SERVER_YOUTUBE_CONFIG",
    opts: { force },
  });
  if (!res || !res.ok) {
    setStatus("Pull failed: " + ((res && res.error) || "unknown"), "err");
    return false;
  }
  const merged = await loadSettingsIntoCache();
  applyConfigToForm(merged);
  const applied = (res.applied && res.applied.length) || 0;
  if (!applied) {
    setStatus("Server config loaded; local lists already set (use force to overwrite).", "ok");
  } else {
    setStatus("Updated from server: " + res.applied.join(", "), "ok");
  }
  return true;
}

async function useDetectedInAllowlist() {
  const parts = [];
  if (lastDetected.handle) parts.push(lastDetected.handle);
  if (lastDetected.channelId) parts.push(lastDetected.channelId);
  if (!parts.length) {
    setStatus("Nothing detected to use", "err");
    return;
  }
  addToListField("allowedViewers", parts);
  try {
    await persistSettings();
    setStatus("Viewer list updated.", "ok");
  } catch (e) {
    setStatus("Save failed: " + e, "err");
  }
}

function formatAutoScanMeta(state, enabled, hours) {
  if (!state || typeof state !== "object" || !state.lastScanAt) {
    return enabled
      ? "Scheduled every " + hours + "h — no background scan yet."
      : "Disabled. Enable to check YouTube watch history automatically for phone/TV watches.";
  }
  const when = typeof formatWhen === "function" ? formatWhen(state.lastScanAt) : state.lastScanAt;
  if (!state.ok) {
    return "Last scan " + when + " — error: " + (state.error || "scan_failed");
  }
  const ready = Number(state.readyCount) || 0;
  const unf = Number(state.unfinishedCount) || 0;
  return (
    "Last scan " +
    when +
    " · " +
    ready +
    " ready" +
    (unf ? " · " + unf + " unfinished" : "")
  );
}

function formatAutoForwardMeta(state, enabled) {
  const prefix = enabled ? "Auto-forward on" : "Auto-forward off";
  if (!state || typeof state !== "object" || (!state.lastRunAt && !state.lastForwardAt)) {
    return enabled
      ? prefix + " — nothing forwarded yet."
      : prefix + ". Enable to send eligible phone/TV watches to the /queue Inbox automatically.";
  }
  const fmt = (iso) => (typeof formatWhen === "function" ? formatWhen(iso) : String(iso));
  const parts = [prefix];
  if (state.lastForwardAt) parts.push("last forward " + fmt(state.lastForwardAt));
  if (state.lastRunAt) {
    parts.push(
      "last run " + fmt(state.lastRunAt) + " (" + (Number(state.lastRunForwarded) || 0) + " sent)"
    );
  }
  parts.push((Number(state.forwardedCount) || 0) + " forwarded total");
  let text = parts.join(" · ");
  if (state.lastError) text += " — last error: " + String(state.lastError);
  return text;
}

function makeCheckRow(id, labelText) {
  const label = document.createElement("label");
  label.className = "row-check";
  const input = document.createElement("input");
  input.type = "checkbox";
  input.id = id;
  label.appendChild(input);
  label.appendChild(document.createTextNode(" " + labelText));
  return { label, input };
}

async function refreshAutoForwardMeta() {
  const meta = document.getElementById("historyAutoForwardMeta");
  if (!meta) return;
  try {
    const st = await storageGet({
      historyAutoForwardEnabled: false,
      ytHistoryAutoForwardState: null,
    });
    meta.textContent = formatAutoForwardMeta(
      st.ytHistoryAutoForwardState,
      st.historyAutoForwardEnabled === true
    );
  } catch (_) {}
}

function renderAutoScanSection() {
  if (document.getElementById("secHistoryAutoScan")) return;
  const anchor = document.getElementById("secConnection");
  const container = (anchor && anchor.parentElement) || document.querySelector("main.page");
  if (!container) return;

  const details = document.createElement("details");
  details.className = "settings-block";
  details.id = "secHistoryAutoScan";
  details.open = true;

  const summary = document.createElement("summary");
  const sumLeft = document.createElement("span");
  sumLeft.className = "sum-left";
  sumLeft.appendChild(document.createTextNode("Mobile / TV history catch-up "));
  const sumHint = document.createElement("span");
  sumHint.className = "sum-hint";
  sumHint.textContent = "scheduled scan, badge & /queue auto-forward";
  sumLeft.appendChild(sumHint);
  summary.appendChild(sumLeft);
  details.appendChild(summary);

  const body = document.createElement("div");
  body.className = "panel-b";

  const toggleLabel = document.createElement("label");
  toggleLabel.className = "row-check";
  const toggleInput = document.createElement("input");
  toggleInput.type = "checkbox";
  toggleInput.id = "historyAutoScanEnabled";
  toggleLabel.appendChild(toggleInput);
  toggleLabel.appendChild(
    document.createTextNode(" Periodic watch history catch-up scan (shows badge count)")
  );
  body.appendChild(toggleLabel);

  const hint1 = document.createElement("p");
  hint1.className = "hint";
  hint1.textContent =
    "Uses browser alarms to periodically scan YouTube watch history in the background, excludes already-logged videos via the server, and displays the count of new ready videos on the extension icon for 1-click approval in Activity → From history.";
  body.appendChild(hint1);

  const hoursLabel = document.createElement("label");
  hoursLabel.className = "field";
  hoursLabel.setAttribute("for", "historyAutoScanHours");
  hoursLabel.appendChild(document.createTextNode("Scan interval (hours)"));
  const hoursInput = document.createElement("input");
  hoursInput.id = "historyAutoScanHours";
  hoursInput.type = "number";
  hoursInput.min = "1";
  hoursInput.max = "72";
  hoursInput.step = "1";
  hoursInput.value = "6";
  hoursLabel.appendChild(hoursInput);
  body.appendChild(hoursLabel);

  const meta = document.createElement("p");
  meta.className = "hint";
  meta.id = "historyAutoScanMeta";
  meta.textContent = "Disabled.";
  body.appendChild(meta);

  // --- Auto-forward to /queue Inbox ---
  const fwdHeading = document.createElement("p");
  fwdHeading.className = "hint";
  const fwdStrong = document.createElement("strong");
  fwdStrong.textContent = "Auto-forward to /queue Inbox";
  fwdHeading.appendChild(fwdStrong);
  body.appendChild(fwdHeading);

  const fwdToggle = makeCheckRow(
    "historyAutoForwardEnabled",
    "Automatically send eligible Japanese history watches to the /queue Inbox"
  );
  body.appendChild(fwdToggle.label);
  const fwdUnknown = makeCheckRow(
    "historyAutoForwardUnknownProgress",
    "Include mobile/TV watches with unknown progress (trusted/learned channels or high-confidence Japanese; marked Unfinished for review)"
  );
  body.appendChild(fwdUnknown.label);
  const fwdTrusted = makeCheckRow(
    "historyAutoForwardTrustedAuto",
    "Finished watches from server-trusted channels skip review (Tadoku auto)"
  );
  body.appendChild(fwdTrusted.label);

  const fwdHint = document.createElement("p");
  fwdHint.className = "hint";
  fwdHint.textContent =
    "Runs on the scan interval above (and once at browser start if a scan was missed). Never forwards Shorts, live streams, blocked channels, non-Japanese or too-short videos. If the tracker server is unreachable, nothing is sent.";
  body.appendChild(fwdHint);

  const fwdMeta = document.createElement("p");
  fwdMeta.className = "hint";
  fwdMeta.id = "historyAutoForwardMeta";
  fwdMeta.textContent = formatAutoForwardMeta(null, false);
  body.appendChild(fwdMeta);

  const buttons = document.createElement("div");
  buttons.className = "buttons tight";
  const runBtn = document.createElement("button");
  runBtn.type = "button";
  runBtn.id = "runHistoryAutoScanNow";
  runBtn.className = "secondary mini";
  runBtn.textContent = "Scan history now";
  buttons.appendChild(runBtn);
  body.appendChild(buttons);

  details.appendChild(body);
  if (anchor) container.insertBefore(details, anchor);
  else container.appendChild(details);

  const saveAutoScan = async () => {
    const enabled = !!toggleInput.checked;
    const rawHours = parseInt(hoursInput.value, 10);
    const hours = Number.isFinite(rawHours) ? Math.max(1, Math.min(72, rawHours)) : 6;
    hoursInput.value = String(hours);
    try {
      await storageSet({
        historyAutoScanEnabled: enabled,
        historyAutoScanHours: hours,
      });
      await runtimeSend({
        type: "HISTORY_AUTOSCAN_SYNC",
        cfg: { historyAutoScanEnabled: enabled, historyAutoScanHours: hours },
      });
      const st = await storageGet({ ytHistoryAutoScanState: null });
      meta.textContent = formatAutoScanMeta(st.ytHistoryAutoScanState, enabled, hours);
      setStatus(
        enabled
          ? "Watch history catch-up scan scheduled every " + hours + "h."
          : "Periodic watch history catch-up scan disabled.",
        "ok"
      );
    } catch (e) {
      setStatus("Could not update catch-up scan settings: " + e, "err");
    }
  };

  toggleInput.addEventListener("change", saveAutoScan);
  hoursInput.addEventListener("change", saveAutoScan);

  const saveAutoForward = async () => {
    const enabled = !!fwdToggle.input.checked;
    try {
      await storageSet({
        historyAutoForwardEnabled: enabled,
        historyAutoForwardUnknownProgress: !!fwdUnknown.input.checked,
        historyAutoForwardTrustedAuto: !!fwdTrusted.input.checked,
      });
      const rawHours = parseInt(hoursInput.value, 10);
      const hours = Number.isFinite(rawHours) ? Math.max(1, Math.min(72, rawHours)) : 6;
      await runtimeSend({
        type: "HISTORY_AUTOSCAN_SYNC",
        cfg: {
          historyAutoScanEnabled: !!toggleInput.checked,
          historyAutoScanHours: hours,
          historyAutoForwardEnabled: enabled,
        },
      });
      await refreshAutoForwardMeta();
      setStatus(
        enabled
          ? "Auto-forward to /queue enabled (every " + hours + "h)."
          : "Auto-forward to /queue disabled.",
        "ok"
      );
    } catch (e) {
      setStatus("Could not update auto-forward settings: " + e, "err");
    }
  };
  fwdToggle.input.addEventListener("change", saveAutoForward);
  fwdUnknown.input.addEventListener("change", saveAutoForward);
  fwdTrusted.input.addEventListener("change", saveAutoForward);

  runBtn.addEventListener("click", async () => {
    runBtn.disabled = true;
    setStatus("Running background watch history catch-up scan…");
    try {
      const res = await runtimeSend({ type: "HISTORY_AUTOSCAN_RUN" });
      await refreshAutoForwardMeta();
      const st = await storageGet({
        historyAutoScanEnabled: false,
        historyAutoScanHours: 6,
        ytHistoryAutoScanState: null,
      });
      const hours = Math.max(1, Math.min(72, Number(st.historyAutoScanHours) || 6));
      meta.textContent = formatAutoScanMeta(
        st.ytHistoryAutoScanState,
        st.historyAutoScanEnabled === true,
        hours
      );
      if (res && res.ok) {
        const fwd = res.forward;
        setStatus(
          "Catch-up scan complete: " +
            (res.readyCount || 0) +
            " ready · " +
            (res.unfinishedCount || 0) +
            " unfinished." +
            (fwd
              ? fwd.aborted
                ? " Auto-forward skipped: " + (fwd.error || "server unreachable")
                : " Forwarded " + (fwd.forwarded || 0) + " to /queue."
              : ""),
          fwd && fwd.aborted ? "err" : "ok"
        );
      } else {
        setStatus(
          "Catch-up scan failed: " + ((res && (res.error || res.skipped)) || "unknown"),
          "err"
        );
      }
    } catch (e) {
      setStatus("Catch-up scan error: " + e, "err");
    } finally {
      runBtn.disabled = false;
    }
  });
}

async function loadAutoScanSettings() {
  renderAutoScanSection();
  const toggleInput = document.getElementById("historyAutoScanEnabled");
  const hoursInput = document.getElementById("historyAutoScanHours");
  const meta = document.getElementById("historyAutoScanMeta");
  if (!toggleInput || !hoursInput) return;
  try {
    const stored = await storageGet({
      historyAutoScanEnabled: false,
      historyAutoScanHours: 6,
      ytHistoryAutoScanState: null,
      historyAutoForwardEnabled: false,
      historyAutoForwardUnknownProgress: true,
      historyAutoForwardTrustedAuto: false,
      ytHistoryAutoForwardState: null,
    });
    const enabled = stored.historyAutoScanEnabled === true;
    const hours = Math.max(1, Math.min(72, Number(stored.historyAutoScanHours) || 6));
    toggleInput.checked = enabled;
    hoursInput.value = String(hours);
    if (meta) {
      meta.textContent = formatAutoScanMeta(stored.ytHistoryAutoScanState, enabled, hours);
    }
    const fwdEnabled = document.getElementById("historyAutoForwardEnabled");
    const fwdUnknown = document.getElementById("historyAutoForwardUnknownProgress");
    const fwdTrusted = document.getElementById("historyAutoForwardTrustedAuto");
    if (fwdEnabled) fwdEnabled.checked = stored.historyAutoForwardEnabled === true;
    if (fwdUnknown) fwdUnknown.checked = stored.historyAutoForwardUnknownProgress !== false;
    if (fwdTrusted) fwdTrusted.checked = stored.historyAutoForwardTrustedAuto === true;
    const fwdMeta = document.getElementById("historyAutoForwardMeta");
    if (fwdMeta) {
      fwdMeta.textContent = formatAutoForwardMeta(
        stored.ytHistoryAutoForwardState,
        stored.historyAutoForwardEnabled === true
      );
    }
  } catch (_) {}
}

let toastToggleWired = false;

async function loadToastSetting() {
  const input = document.getElementById("showStatusToast");
  if (!input) return;
  try {
    const stored = await storageGet({ showStatusToast: true });
    input.checked = !stored || stored.showStatusToast !== false;
  } catch (_) {
    input.checked = true;
  }
  if (!toastToggleWired) {
    toastToggleWired = true;
    input.addEventListener("change", async () => {
      const enabled = !!input.checked;
      try {
        await storageSet({ showStatusToast: enabled });
        setStatus(
          enabled
            ? "On-page YouTube status toast enabled (auto-fades after 4s)."
            : "On-page YouTube status toast hidden.",
          "ok"
        );
      } catch (e) {
        setStatus("Could not save toast setting: " + e, "err");
      }
    });
  }
}

async function load() {
  const merged = await loadSettingsIntoCache();
  applyConfigToForm(merged);
  await loadAutoScanSettings();
  await loadToastSetting();
  updateDashboardLinks();
  const base = baseUrlFromForm();
  const health =
    typeof checkServerHealth === "function"
      ? await checkServerHealth(base, { force: true })
      : await (async () => {
          setServerChip("warn", "…");
          try {
            const r = await trackerFetch(base + "/api/health", { method: "GET" });
            if (r.ok) {
              setServerChip("ok", "Online");
              return { ok: true, status: r.status };
            }
            setServerChip("err", "HTTP " + r.status);
            return { ok: false, status: r.status };
          } catch (_) {
            setServerChip("err", "Offline");
            return { ok: false, status: 0 };
          }
        })();
  if (health && health.ok) {
    // Auto-fill empty viewer/channel allowlists from server
    const pull = await runtimeSend({
      type: "PULL_SERVER_YOUTUBE_CONFIG",
      opts: { force: false },
    });
    if (pull && pull.ok && pull.applied && pull.applied.length) {
      const again = await loadSettingsIntoCache();
      applyConfigToForm(again);
      setStatus("Auto-filled from server: " + pull.applied.join(", "), "ok");
    }
  }
}

let permissionPromptInFlight = false;
let savingInFlight = false;

function flushSettingsOnHide() {
  if (permissionPromptInFlight || savingInFlight) return;
  if (settingsSaveTimer) {
    clearTimeout(settingsSaveTimer);
    settingsSaveTimer = null;
  }
  persistSettings().catch((e) =>
    console.warn("[immersion-tracker] flush settings failed", e)
  );
}
window.addEventListener("pagehide", flushSettingsOnHide);
window.addEventListener("blur", flushSettingsOnHide);

document.getElementById("thresholdRange").addEventListener("input", (e) => {
  syncThresholdUi(e.target.value);
  schedulePersistSettings();
});
document.getElementById("thresholdPct").addEventListener("input", (e) => {
  syncThresholdUi(e.target.value);
  schedulePersistSettings();
});
document.getElementById("serverUrl").addEventListener("change", () => {
  updateDashboardLinks();
  schedulePersistSettings();
});
document.getElementById("serverUrl").addEventListener("input", schedulePersistSettings);

const secretInput = document.getElementById("webhookSecret");
if (secretInput) {
  secretInput.addEventListener("input", () => {
    secretDirty = !!secretInput.value;
    schedulePersistSettings();
  });
  secretInput.addEventListener("change", () => {
    secretDirty = !!secretInput.value;
    schedulePersistSettings();
  });
}
const clearSecretBtn = document.getElementById("clearSecret");
if (clearSecretBtn) {
  clearSecretBtn.addEventListener("click", async () => {
    secretDirty = false;
    document.getElementById("webhookSecret").value = "";
    try {
      await persistSettings({ clearSecret: true });
      setStatus("Webhook secret cleared from this browser.", "ok");
    } catch (e) {
      setStatus("Could not clear secret: " + e, "err");
    }
  });
}

const AUTO_SAVE_IDS = [
  "enabled",
  "allowedViewers",
  "historyAuthUser",
  "channelAllowlist",
  "channelBlocklist",
  "videoBlocklist",
  "preferJapanese",
  "languageUnknownPolicy",
  "skipMusic",
  "blockShorts",
  "blockLive",
  "minDurationSeconds",
  "minWatchedSeconds",
  "channelModeAll",
  "channelModeAllowlist",
];
for (const id of AUTO_SAVE_IDS) {
  const el = document.getElementById(id);
  if (!el) continue;
  el.addEventListener("change", schedulePersistSettings);
  if (el.tagName === "TEXTAREA" || el.type === "text" || el.type === "number") {
    el.addEventListener("input", schedulePersistSettings);
  }
}

document.getElementById("save").addEventListener("click", async () => {
  savingInFlight = true;
  permissionPromptInFlight = true;
  try {
    // Request permission before any await so Firefox retains the click gesture.
    const granted = await requestHostIfNeeded(validatedServerUrl(readFormConfig().serverUrl));
    permissionPromptInFlight = false;
    const data = await persistSettings();
    if (!granted) {
      setStatus(
        "Saved locally, but host permission denied. Allow the prompt for LAN servers.",
        "err"
      );
    } else {
      setStatus(
        data.webhookSecret
          ? "Saved locally (secret kept). Reload-safe."
          : "Saved locally. Set webhook secret to match .env.",
        "ok"
      );
    }
    const secEl = document.getElementById("webhookSecret");
    if (secEl && data.webhookSecret) {
      secEl.value = "";
      secretDirty = false;
    }
    updateSecretUi();
  } catch (e) {
    setStatus("Save failed: " + e, "err");
  } finally {
    permissionPromptInFlight = false;
    savingInFlight = false;
  }
});

document.getElementById("test").addEventListener("click", async () => {
  // Request host permission synchronously before any await so Firefox retains the click gesture.
  permissionPromptInFlight = true;
  let permissionPromise;
  try {
    permissionPromise = grantConfiguredServer();
  } catch (e) {
    permissionPromptInFlight = false;
    setServerChip("err", "invalid");
    setStatus("Invalid server URL: " + (e && e.message ? e.message : e), "err");
    return;
  }
  setStatus("Testing…");
  const base = baseUrlFromForm();
  setServerChip("warn", "…");
  try {
    const granted = await permissionPromise;
    permissionPromptInFlight = false;
    if (!granted) {
      setServerChip("err", "denied");
      setStatus(
        "Host permission denied. Allow the prompt to reach this tracker server.",
        "err"
      );
      return;
    }
    const health = await trackerFetch(base + "/api/health", { method: "GET" });
    if (health.ok) {
      setServerChip("ok", "Online");
      await pullServerAllowlists({ force: false });
      setStatus("Server OK. Allowlists synced if empty.", "ok");
    } else {
      setServerChip("err", "HTTP " + health.status);
      setStatus("Cannot reach server.", "err");
    }
  } catch (_) {
    setServerChip("err", "Offline");
    setStatus("Cannot reach server.", "err");
  } finally {
    permissionPromptInFlight = false;
  }
});

document.getElementById("detect").addEventListener("click", () => detectViewer());
document.getElementById("useDetected").addEventListener("click", () => useDetectedInAllowlist());
const pullServerBtn = document.getElementById("pullServerConfig");
if (pullServerBtn) {
  pullServerBtn.addEventListener("click", () => pullServerAllowlists({ force: true }));
}

wireNavButtons();
load();
