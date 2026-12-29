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

function formatPullError(err) {
  const code = String(err || "unknown").trim();
  if (code === "http_401" || code === "http_403") {
    return "HTTP " + code.slice(5) + " — check WEBHOOK_SECRET";
  }
  if (/^http_\d+$/.test(code)) {
    return "HTTP " + code.slice(5) + " — server rejected config pull";
  }
  return "Pull failed: " + code;
}

/**
 * Fill empty viewer / channel lists from tracker server config.
 * force=true overwrites local lists with server values.
 */
async function pullServerAllowlists(opts) {
  const force = !!(opts && opts.force);
  const quiet = !!(opts && opts.quiet);
  if (!quiet) {
    setStatus(force ? "Pulling server lists (overwrite)…" : "Pulling server lists…");
  }
  const res = await runtimeSend({
    type: "PULL_SERVER_YOUTUBE_CONFIG",
    opts: { force },
  });
  if (!res || !res.ok) {
    const errCode = (res && res.error) || "unknown";
    const message = formatPullError(errCode);
    if (!quiet) setStatus(message, "err");
    return { ok: false, error: errCode, message };
  }
  const merged = await loadSettingsIntoCache();
  applyConfigToForm(merged);
  const applied = Array.isArray(res.applied) ? res.applied : [];
  if (!quiet) {
    if (!applied.length) {
      setStatus("Server config loaded; local lists already set.", "ok");
    } else {
      setStatus("Updated from server: " + applied.join(", "), "ok");
    }
  }
  return { ok: true, applied };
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

function formatAutoScanMeta(state, enabled, hours, autoForwardEnabled) {
  const scanOn = !!enabled;
  const fwdOn = !!autoForwardEnabled;
  const scheduleActive = scanOn || fwdOn;
  const modeLabel =
    scanOn && fwdOn
      ? "catch-up scan + /queue auto-forward"
      : fwdOn
        ? "/queue auto-forward"
        : "catch-up scan";

  if (!state || typeof state !== "object" || !state.lastScanAt) {
    return scheduleActive
      ? "Scheduled every " + hours + "h (" + modeLabel + ") — no background scan yet."
      : "Disabled. Enable catch-up scan or /queue auto-forward to check YouTube watch history automatically for phone/TV watches.";
  }
  const when = typeof formatWhen === "function" ? formatWhen(state.lastScanAt) : state.lastScanAt;
  if (!state.ok) {
    return (
      "Last scan " +
      when +
      " — error: " +
      (state.error || "scan_failed") +
      (scheduleActive ? " · scheduled every " + hours + "h (" + modeLabel + ")" : " · schedule off")
    );
  }
  const ready = Number(state.readyCount) || 0;
  const unf = Number(state.unfinishedCount) || 0;
  return (
    "Last scan " +
    when +
    " · " +
    ready +
    " ready" +
    (unf ? " · " + unf + " unfinished" : "") +
    (scheduleActive ? " · every " + hours + "h (" + modeLabel + ")" : " · schedule off")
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

function syncAutoForwardChildToggles() {
  const parent = document.getElementById("historyAutoForwardEnabled");
  const enabled = !!(parent && parent.checked);
  for (const id of ["historyAutoForwardUnknownProgress", "historyAutoForwardTrustedAuto"]) {
    const child = document.getElementById(id);
    if (!child) continue;
    child.disabled = !enabled;
    const row = child.parentElement;
    if (row && row.style) {
      row.style.marginLeft = "1.35rem";
      row.style.opacity = enabled ? "1" : "0.55";
    }
  }
}

async function refreshAutoForwardMeta() {
  const meta = document.getElementById("historyAutoForwardMeta");
  const scanMeta = document.getElementById("historyAutoScanMeta");
  try {
    const st = await storageGet({
      historyAutoScanEnabled: false,
      historyAutoScanHours: 6,
      ytHistoryAutoScanState: null,
      historyAutoForwardEnabled: false,
      ytHistoryAutoForwardState: null,
    });
    const hours = Math.max(1, Math.min(72, Number(st.historyAutoScanHours) || 6));
    if (meta) {
      meta.textContent = formatAutoForwardMeta(
        st.ytHistoryAutoForwardState,
        st.historyAutoForwardEnabled === true
      );
    }
    if (scanMeta) {
      scanMeta.textContent = formatAutoScanMeta(
        st.ytHistoryAutoScanState,
        st.historyAutoScanEnabled === true,
        hours,
        st.historyAutoForwardEnabled === true
      );
    }
  } catch (_) {}
}

let autoScanWired = false;

function wireAutoScanSection() {
  if (autoScanWired) return;
  const toggleInput = document.getElementById("historyAutoScanEnabled");
  const hoursInput = document.getElementById("historyAutoScanHours");
  const meta = document.getElementById("historyAutoScanMeta");
  const fwdToggleInput = document.getElementById("historyAutoForwardEnabled");
  const fwdUnknownInput = document.getElementById("historyAutoForwardUnknownProgress");
  const fwdTrustedInput = document.getElementById("historyAutoForwardTrustedAuto");
  const fwdMeta = document.getElementById("historyAutoForwardMeta");
  const runBtn = document.getElementById("runHistoryAutoScanNow");
  if (!toggleInput || !hoursInput || !fwdToggleInput || !fwdUnknownInput || !fwdTrustedInput) {
    return;
  }
  autoScanWired = true;

  const saveAutoScan = async () => {
    const enabled = !!toggleInput.checked;
    const fwdEnabled = !!fwdToggleInput.checked;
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
        cfg: {
          historyAutoScanEnabled: enabled,
          historyAutoScanHours: hours,
          historyAutoForwardEnabled: fwdEnabled,
        },
      });
      const st = await storageGet({ ytHistoryAutoScanState: null });
      if (meta) {
        meta.textContent = formatAutoScanMeta(
          st.ytHistoryAutoScanState,
          enabled,
          hours,
          fwdEnabled
        );
      }
      if (typeof setSettingsSaveState === "function") setSettingsSaveState("ok", "Saved");
      setStatus(
        enabled
          ? "Watch history catch-up scan scheduled every " + hours + "h."
          : fwdEnabled
            ? "Catch-up badge scan off; /queue auto-forward remains scheduled every " + hours + "h."
            : "Periodic watch history catch-up scan disabled.",
        "ok"
      );
    } catch (e) {
      if (typeof setSettingsSaveState === "function") setSettingsSaveState("err", "Save failed");
      setStatus("Could not update catch-up scan settings: " + e, "err");
    }
  };

  toggleInput.addEventListener("change", saveAutoScan);
  hoursInput.addEventListener("change", saveAutoScan);

  const saveAutoForward = async () => {
    syncAutoForwardChildToggles();
    const enabled = !!fwdToggleInput.checked;
    try {
      await storageSet({
        historyAutoForwardEnabled: enabled,
        historyAutoForwardUnknownProgress: !!fwdUnknownInput.checked,
        historyAutoForwardTrustedAuto: !!fwdTrustedInput.checked,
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
      if (typeof setSettingsSaveState === "function") setSettingsSaveState("ok", "Saved");
      setStatus(
        enabled
          ? "Auto-forward to /queue enabled (every " + hours + "h)."
          : "Auto-forward to /queue disabled.",
        "ok"
      );
    } catch (e) {
      if (typeof setSettingsSaveState === "function") setSettingsSaveState("err", "Save failed");
      setStatus("Could not update auto-forward settings: " + e, "err");
    }
  };
  fwdToggleInput.addEventListener("change", saveAutoForward);
  fwdUnknownInput.addEventListener("change", saveAutoForward);
  fwdTrustedInput.addEventListener("change", saveAutoForward);

  if (runBtn) {
    runBtn.addEventListener("click", () => {
      // Request host permission synchronously on the click gesture BEFORE any await (Firefox).
      permissionPromptInFlight = true;
      let permPromise = Promise.resolve(true);
      if (typeof grantConfiguredServer === "function") {
        try {
          permPromise = grantConfiguredServer();
        } catch (e) {
          permissionPromptInFlight = false;
          setStatus("Invalid server URL: " + (e && e.message ? e.message : e), "err");
          return;
        }
      }

      (async () => {
        runBtn.disabled = true;
        setStatus("Running background watch history catch-up scan…");
        try {
          const granted = !!(await permPromise);
          permissionPromptInFlight = false;
          if (!granted) {
            setStatus(
              "Host permission denied. Allow access to reach this tracker server.",
              "err"
            );
            return;
          }
          if (typeof refreshHostPermissionBanner === "function") {
            refreshHostPermissionBanner().catch(() => {});
          }
          const res = await runtimeSend({ type: "HISTORY_AUTOSCAN_RUN" });
          await refreshAutoForwardMeta();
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
          permissionPromptInFlight = false;
          runBtn.disabled = false;
        }
      })();
    });
  }
  if (fwdMeta && !fwdMeta.textContent) {
    fwdMeta.textContent = formatAutoForwardMeta(null, false);
  }
}

async function loadAutoScanSettings() {
  wireAutoScanSection();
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
    const fwdActive = stored.historyAutoForwardEnabled === true;
    const hours = Math.max(1, Math.min(72, Number(stored.historyAutoScanHours) || 6));
    toggleInput.checked = enabled;
    hoursInput.value = String(hours);
    if (meta) {
      meta.textContent = formatAutoScanMeta(
        stored.ytHistoryAutoScanState,
        enabled,
        hours,
        fwdActive
      );
    }
    const fwdEnabled = document.getElementById("historyAutoForwardEnabled");
    const fwdUnknown = document.getElementById("historyAutoForwardUnknownProgress");
    const fwdTrusted = document.getElementById("historyAutoForwardTrustedAuto");
    if (fwdEnabled) fwdEnabled.checked = fwdActive;
    if (fwdUnknown) fwdUnknown.checked = stored.historyAutoForwardUnknownProgress !== false;
    if (fwdTrusted) fwdTrusted.checked = stored.historyAutoForwardTrustedAuto === true;
    syncAutoForwardChildToggles();
    const fwdMeta = document.getElementById("historyAutoForwardMeta");
    if (fwdMeta) {
      fwdMeta.textContent = formatAutoForwardMeta(
        stored.ytHistoryAutoForwardState,
        fwdActive
      );
    }
  } catch (_) {}
}

let _permProbeSeq = 0;

async function refreshHostPermissionBanner(urlOverride) {
  const seq = ++_permProbeSeq;
  const banner = document.getElementById("hostPermissionBanner");
  const textEl = document.getElementById("hostPermissionText");
  if (!banner || !textEl) return false;
  const raw = urlOverride != null ? String(urlOverride) : baseUrlFromForm();
  let validUrl = "";
  try {
    if (!String(raw || "").trim()) throw new Error("empty");
    validUrl = validatedServerUrl(raw);
  } catch (_) {
    banner.hidden = true;
    if (banner.classList) banner.classList.remove("show");
    return false;
  }
  if (typeof isLoopbackServer === "function" && isLoopbackServer(validUrl)) {
    banner.hidden = true;
    if (banner.classList) banner.classList.remove("show");
    return false;
  }
  if (typeof hasHostPermissionForOrigin !== "function") {
    banner.hidden = true;
    if (banner.classList) banner.classList.remove("show");
    return false;
  }
  const hasPerm = await hasHostPermissionForOrigin(validUrl);
  if (seq !== _permProbeSeq) return false;
  if (hasPerm) {
    banner.hidden = true;
    if (banner.classList) banner.classList.remove("show");
    return false;
  }
  const origin = new URL(validUrl).origin;
  textEl.textContent = "Host permission required for " + origin;
  if (banner.dataset) banner.dataset.origin = origin;
  banner.hidden = false;
  if (banner.classList) banner.classList.add("show");
  return true;
}

/**
 * 2-step inline arming controller for destructive buttons (4s auto-reset).
 * Invokes onConfirm synchronously inside the confirming click handler so
 * Firefox preserves the click gesture for optional host permissions.
 */
function wireArmedButton(btn, opts) {
  if (!btn || !opts || typeof opts.onConfirm !== "function") return;
  const defaultLabel = opts.defaultLabel || btn.textContent || "";
  const armedLabel = opts.armedLabel || "Click again to confirm";
  const timeoutMs = Number(opts.timeoutMs) > 0 ? Number(opts.timeoutMs) : 4000;
  let armed = false;
  let armTimer = null;

  const disarm = () => {
    armed = false;
    if (armTimer != null) {
      try {
        clearTimeout(armTimer);
      } catch (_) {}
      armTimer = null;
    }
    btn.textContent = defaultLabel;
    if (btn.classList) btn.classList.remove("danger");
    if (typeof btn.setAttribute === "function") btn.setAttribute("aria-pressed", "false");
    if (btn.dataset) delete btn.dataset.armed;
  };

  btn.addEventListener("click", (ev) => {
    if (!armed) {
      armed = true;
      btn.textContent = armedLabel;
      if (btn.classList) btn.classList.add("danger");
      if (typeof btn.setAttribute === "function") btn.setAttribute("aria-pressed", "true");
      if (btn.dataset) btn.dataset.armed = "1";
      if (typeof setTimeout === "function") {
        armTimer = setTimeout(disarm, timeoutMs);
        if (armTimer && typeof armTimer.unref === "function") armTimer.unref();
      }
      return;
    }
    disarm();
    // Run synchronously on the confirming click gesture before any await.
    opts.onConfirm(ev);
  });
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
        if (typeof setSettingsSaveState === "function") setSettingsSaveState("ok", "Saved");
        setStatus(
          enabled
            ? "On-page YouTube status toast enabled (auto-fades after 4s)."
            : "On-page YouTube status toast hidden.",
          "ok"
        );
      } catch (e) {
        if (typeof setSettingsSaveState === "function") setSettingsSaveState("err", "Save failed");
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
  await refreshHostPermissionBanner();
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
    // Auto-fill empty viewer/channel allowlists from server & refresh serverYoutubeRules summary
    const pull = await runtimeSend({
      type: "PULL_SERVER_YOUTUBE_CONFIG",
      opts: { force: false },
    });
    if (pull && pull.ok) {
      const again = await loadSettingsIntoCache();
      applyConfigToForm(again);
      if (pull.applied && pull.applied.length) {
        setStatus("Auto-filled from server: " + pull.applied.join(", "), "ok");
      }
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
  if (typeof validateServerUrlField === "function") validateServerUrlField();
  updateDashboardLinks();
  refreshHostPermissionBanner();
  schedulePersistSettings();
});
document.getElementById("serverUrl").addEventListener("input", () => {
  if (typeof validateServerUrlField === "function") validateServerUrlField();
  refreshHostPermissionBanner();
  schedulePersistSettings();
});

const grantHostPermBtn = document.getElementById("grantHostPermission");
if (grantHostPermBtn) {
  grantHostPermBtn.addEventListener("click", () => {
    permissionPromptInFlight = true;
    let url = "";
    try {
      url = validatedServerUrl(baseUrlFromForm());
    } catch (e) {
      permissionPromptInFlight = false;
      if (typeof validateServerUrlField === "function") validateServerUrlField();
      setStatus("Invalid server URL: " + (e && e.message ? e.message : e), "err");
      return;
    }
    // Call requestHostPermissionForOrigin synchronously in click handler BEFORE any await (Firefox).
    const permPromise = requestHostPermissionForOrigin(url);
    Promise.resolve(permPromise)
      .then(async (granted) => {
        permissionPromptInFlight = false;
        if (granted) {
          await refreshHostPermissionBanner(url);
          setStatus("Host permission granted for " + new URL(url).origin + ".", "ok");
          if (typeof checkServerHealth === "function") {
            await checkServerHealth(url, { force: true });
          }
        } else {
          setStatus("Host permission denied. Allow access to reach this tracker server.", "err");
        }
      })
      .catch((e) => {
        permissionPromptInFlight = false;
        setStatus("Permission request error: " + e, "err");
      });
  });
}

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
  wireArmedButton(clearSecretBtn, {
    defaultLabel: "Clear saved secret",
    armedLabel: "Click again to clear secret",
    timeoutMs: 4000,
    onConfirm: async () => {
      secretDirty = false;
      const secEl = document.getElementById("webhookSecret");
      if (secEl) secEl.value = "";
      try {
        await persistSettings({ clearSecret: true });
        setStatus("Webhook secret cleared from this browser.", "ok");
      } catch (e) {
        setStatus("Could not clear secret: " + e, "err");
      }
    },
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
    const data = await persistSettings({ strictServerUrl: true });
    if (typeof refreshHostPermissionBanner === "function") {
      refreshHostPermissionBanner().catch(() => {});
    }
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
    if (typeof validateServerUrlField === "function") validateServerUrlField();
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
    if (typeof validateServerUrlField === "function") validateServerUrlField();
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
    if (typeof refreshHostPermissionBanner === "function") {
      refreshHostPermissionBanner(base).catch(() => {});
    }
    const health = await trackerFetch(base + "/api/health", { method: "GET" });
    if (health.ok) {
      const pullRes = await pullServerAllowlists({ force: false, quiet: true });
      const pullOk = pullRes === true || !!(pullRes && pullRes.ok);
      if (pullOk) {
        setServerChip("ok", "Online");
        const applied = pullRes && Array.isArray(pullRes.applied) ? pullRes.applied : [];
        setStatus(
          applied.length
            ? "Server OK & authenticated. Synced: " + applied.join(", ") + "."
            : "Server OK & authenticated. Allowlists synced if empty.",
          "ok"
        );
      } else {
        const errCode = (pullRes && pullRes.error) || "";
        if (errCode === "http_401" || errCode === "http_403") {
          const code = errCode.slice(5);
          setServerChip("err", "HTTP " + code);
          setStatus("HTTP " + code + " — check WEBHOOK_SECRET", "err");
        } else {
          setServerChip("err", errCode && /^http_\d+$/.test(errCode) ? "HTTP " + errCode.slice(5) : "Auth err");
          setStatus(
            (pullRes && pullRes.message) ||
              ("Server reachable, but config pull failed" + (errCode ? ": " + errCode : " — check WEBHOOK_SECRET")),
            "err"
          );
        }
      }
    } else {
      setServerChip("err", "HTTP " + health.status);
      setStatus(
        health.status === 401 || health.status === 403
          ? "HTTP " + health.status + " — check WEBHOOK_SECRET"
          : "HTTP " + health.status + " — check server URL / HTTPS / Tailscale",
        "err"
      );
    }
  } catch (_) {
    setServerChip("err", "Offline");
    setStatus("Offline — check server URL / HTTPS / Tailscale", "err");
  } finally {
    permissionPromptInFlight = false;
  }
});

document.getElementById("detect").addEventListener("click", () => detectViewer());
document.getElementById("useDetected").addEventListener("click", () => useDetectedInAllowlist());
const pullServerBtn = document.getElementById("pullServerConfig");
if (pullServerBtn) {
  wireArmedButton(pullServerBtn, {
    defaultLabel: "Pull from server",
    armedLabel: "Click again to overwrite local lists",
    timeoutMs: 4000,
    onConfirm: () => {
      // Request host permission synchronously on the confirming click stack BEFORE any await (Firefox).
      permissionPromptInFlight = true;
      let permPromise;
      try {
        permPromise = grantConfiguredServer();
      } catch (e) {
        permissionPromptInFlight = false;
        if (typeof validateServerUrlField === "function") validateServerUrlField();
        setStatus("Invalid server URL: " + (e && e.message ? e.message : e), "err");
        return;
      }
      Promise.resolve(permPromise)
        .then(async (granted) => {
          permissionPromptInFlight = false;
          if (!granted) {
            setStatus(
              "Host permission denied. Allow access to pull server config.",
              "err"
            );
            return;
          }
          if (typeof refreshHostPermissionBanner === "function") {
            refreshHostPermissionBanner().catch(() => {});
          }
          await pullServerAllowlists({ force: true });
        })
        .catch((e) => {
          permissionPromptInFlight = false;
          setStatus("Pull failed: " + e, "err");
        });
    },
  });
}

wireNavButtons();
load();
