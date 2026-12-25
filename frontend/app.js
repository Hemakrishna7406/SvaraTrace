(() => {
  "use strict";

  const $ = (id) => document.getElementById(id);
  const state = {
    cases: [], selected: null, queueFocus: null, mode: "fixture", ttsModel: "flash", liveAvailable: false, proAvailable: false,
    loading: true, busy: false, casesError: "", runError: "", runs: new Map(),
    sessionRuns: new Map(), savedRuns: [], historyLoading: false, historyError: "", historyReady: false,
    advisoryAvailable: {}, advisoryRecords: new Map(), advisorySelected: new Map(), advisoryBusy: null,
    suites: null, suiteBusy: null, documentJob: null, voiceResult: null, suiteErrors: {},
    inspected: null, compareCase: null, compareFlash: "", comparePro: "", compareTouched: false,
  };
  const isPreview = window.__SVARATRACE_PREVIEW__ === true;
  const session = { required: null, authenticated: false, checking: null, signing: false };
  let routeVersion = 0;
  let activeView = null;
  let workspaceVersion = 0;
  let workspaceLoaded = false;
  let workspaceLoading = null;
  let localRunSequence = 0;
  const product = {
    landing: $("landing"), signin: $("signin"), workspace: $("workbench"),
    navHome: $("nav-home"), navWorkspace: $("nav-workspace"), signout: $("signout-button"),
    notice: $("global-notice"), previewNotice: $("preview-notice"), heroOpen: $("hero-open"),
    signinTitle: $("signin-title"), signinStatus: $("signin-status"), signinForm: $("signin-form"),
    signinError: $("signin-error"), password: $("workspace-password"), passwordToggle: $("password-toggle"), signinSubmit: $("signin-submit"),
    retry: $("signin-retry"), previewContinue: $("signin-preview-continue"), skip: $("skip-link"),
  };
  const refs = {
    connection: $("connection"), connectionText: $("connection-text"), count: $("queue-count"),
    filter: $("language-filter"), search: $("case-search"), queueStatus: $("queue-status"),
    caseList: $("case-list"), retry: $("retry-cases"), heading: $("case-heading"),
    language: $("case-language"), caseId: $("case-id"), text: $("case-text"),
    targets: $("case-targets"), targetList: $("target-list"), modeSwitch: $("mode-switch"),
    modelNote: $("model-note"), modelSelect: $("tts-model"), modelFlash: $("model-flash"), modelPro: $("model-pro"),
    caseModelNote: $("case-model-note"), caseReferencePanel: $("case-reference-panel"), caseSpokenReference: $("case-spoken-reference"), caseAffect: $("case-affect"),
    provenance: $("run-provenance"), runDetails: $("run-details"),
    live: $("live-mode"), modeNote: $("mode-note"), run: $("run-button"),
    runLabel: $("run-label"), runIcon: $("run-icon"), runError: $("run-error"),
    resultState: $("result-state"), resultStateTitle: $("result-state-title"),
    resultStateCopy: $("result-state-copy"), result: $("result"), export: $("export-button"),
    resultHeading: $("result-heading"), evidenceHeading: $("evidence-heading"), inspectedNote: $("inspected-run-note"), returnCurrent: $("return-current"),
    workspaceGrid: $("workspace-grid"), detailPanel: $("evidence-details"), observationDetail: $("observation-detail"), observationDetailHeading: $("observation-detail-heading"), observationDetailSubtitle: $("observation-detail-subtitle"), observationDetailJump: $("jump-observation-detail"), comparisonDetail: $("comparison-detail"), comparisonDetailHeading: $("comparison-detail-heading"), comparisonDetailJump: $("jump-comparison-detail"), compareSelectors: $("compare-selectors"),
    compareState: $("compare-state"), compareFlash: $("compare-flash"), comparePro: $("compare-pro"), compareResult: $("compare-result"), compareRef: $("compare-reference-text"), compareSpeaker: $("compare-speaker"), compareGrid: $("compare-grid"), compareDifference: $("compare-difference"),
    historyScope: $("history-scope"), historyRefresh: $("history-refresh"), historyStatus: $("history-status"), historyScroll: $("history-scroll"), historyRows: $("history-rows"),
    resultMode: $("result-mode"), resultModel: $("result-model"), resultTime: $("result-time"),
    wer: $("metric-wer"), entities: $("metric-entities"), latency: $("metric-latency"),
    audio: $("audio-player"), audioStatus: $("audio-status"), audioEmpty: $("audio-empty"),
    resultReference: $("result-reference"), resultTranscript: $("result-transcript"),
    entitySummary: $("entity-summary"), entityChecks: $("entity-checks"),
    notesSection: $("run-notes-section"), notes: $("run-notes"),
    advisorySection: $("advisory-section"), advisoryStatus: $("advisory-status"), advisoryResult: $("advisory-result"),
    advisoryButtons: { analysis: $("advisory-analysis"), translation: $("advisory-translation"), prism: $("advisory-prism"), dictate: $("advisory-dictate") },
    documentConfig: $("document-config"), documentCase: $("document-case"), documentSubmit: $("document-submit"), documentStatus: $("document-status"), documentMessage: $("document-message"), documentResult: $("document-result"),
    voiceConfig: $("voice-config"), voiceCase: $("voice-case"), voiceImport: $("voice-import"), voiceMessage: $("voice-message"), voiceResult: $("voice-result"),
  };

  function element(tag, className, content) {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (content !== undefined) node.textContent = content;
    return node;
  }

  function messageFor(data, status) {
    const detail = data?.detail ?? data?.error ?? data?.message;
    if (typeof detail === "string" && detail.trim()) return detail;
    if (detail && typeof detail.message === "string") return detail.message;
    if (Array.isArray(detail)) {
      const parts = detail.map((item) => item?.msg).filter(Boolean);
      if (parts.length) return parts.join("; ");
    }
    return `Request failed (HTTP ${status}).`;
  }

  async function api(path, options = {}, timeoutMs = 15000) {
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), timeoutMs);
    try {
      const response = await fetch(path, {
        ...options, credentials: "same-origin", cache: "no-store", signal: controller.signal,
        headers: { Accept: "application/json", ...options.headers },
      });
      let data;
      try { data = await response.json(); }
      catch {
        if (!response.ok) throw new Error(`Request failed (HTTP ${response.status}).`);
        throw new Error("The server returned an invalid JSON response.");
      }
      if (!response.ok) {
        const failure = new Error(messageFor(data, response.status));
        failure.status = response.status;
        throw failure;
      }
      return data;
    } catch (err) {
      if (controller.signal.aborted) {
        const timeout = new Error("The server did not respond in time. Check its status before retrying.");
        timeout.timedOut = true;
        throw timeout;
      }
      if (err instanceof TypeError) throw new Error("Could not reach the workbench. Check that the server is running.");
      throw err;
    } finally { clearTimeout(timer); }
  }

  function normalizeCases(data) {
    if (!Array.isArray(data?.cases)) throw new Error("The server did not return a valid case list.");
    const seen = new Set();
    return data.cases.map((item) => {
      if (!item || typeof item.id !== "string" || !item.id || typeof item.language !== "string" ||
          typeof item.text !== "string" || !Array.isArray(item.entities) ||
          item.entities.some((entity) => typeof entity !== "string") || seen.has(item.id)) {
        throw new Error("The case list includes an invalid or duplicate test case.");
      }
      seen.add(item.id);
      return item;
    });
  }

  function validateRun(data, caseId, mode, model) {
    if (!data || data.case_id !== caseId || data.mode !== mode ||
        (mode === "live" && data.tts_model !== model) ||
        typeof data.model !== "string" || typeof data.reference !== "string" ||
        typeof data.transcript !== "string" || !Array.isArray(data.entity_checks) ||
        data.entity_checks.some((check) => typeof check?.entity !== "string" || typeof check.matched !== "boolean") ||
        (data.wer != null && (!Number.isFinite(data.wer) || data.wer < 0)) ||
        (data.latency_ms != null && (!Number.isFinite(data.latency_ms) || data.latency_ms < 0))) {
      throw new Error("The evaluation response did not match the selected case or returned invalid evidence.");
    }
    return data;
  }

  function providerLanguage(item) {
    const code = typeof item?.language_code === "string" ? item.language_code.trim() : "";
    return /^[a-z]{2,3}(?:-[a-z0-9]{2,8})*$/i.test(code) ? code : "";
  }
  function htmlLanguage(item) {
    const code = providerLanguage(item);
    // Sarvam's Odia provider code is od-IN; HTML uses the ISO 639-1 tag or-IN.
    // This mapping is presentation-only. The provider model request is unchanged.
    return code.toLowerCase() === "od-in" ? "or-IN" : code;
  }
  function setSpeechLanguage(node, item) {
    const lang = htmlLanguage(item);
    if (lang) node.setAttribute("lang", lang);
    else node.removeAttribute("lang");
    node.dir = "auto";
    return node;
  }
  function runLanguage(data) {
    return providerLanguage(data) ? data : state.cases.find((item) => item.id === data.case_id);
  }

  function currentCase() { return state.cases.find((item) => item.id === state.selected) ?? null; }
  function synchronizeModel() {
    if (currentCase()?.pro_only === true) state.ttsModel = "pro";
    else if (!state.proAvailable) state.ttsModel = "flash";
  }
  function runKey(caseId, mode, model = state.ttsModel) { return JSON.stringify([caseId, mode, mode === "live" ? model : null]); }
  function currentRun() { return state.selected ? state.runs.get(runKey(state.selected, state.mode)) : undefined; }
  function viewedRun() { return state.inspected || currentRun(); }
  function liveModelAvailable() {
    return state.liveAvailable && (state.ttsModel !== "pro" || state.proAvailable)
      && (currentCase()?.pro_only !== true || state.ttsModel === "pro");
  }

  function formatTime(value) {
    const date = new Date(value);
    return Number.isNaN(date.getTime()) ? "Unknown time" : date.toLocaleString([], {
      year: "numeric", month: "short", day: "numeric", hour: "2-digit", minute: "2-digit",
    });
  }
  function recordKey(data) {
    return typeof data.run_id === "string" && data.run_id ? "run:" + data.run_id : null;
  }
  function sessionRecord(data) {
    const providedTime = typeof data.created_at === "string" && Number.isFinite(Date.parse(data.created_at)) ? data.created_at : null;
    return { key: recordKey(data) ?? "local:" + (++localRunSequence), data, source: "session",
      timestamp: providedTime ?? new Date().toISOString() };
  }
  function sourceLabel(record) {
    if (record.source === "history") return "Saved history · transcript-only";
    if (record.data.history_saved === true) return "Current session · saved";
    if (record.data.history_saved === false) return "Current session · not saved";
    return "Current session";
  }
  function allRecords() {
    const merged = new Map(state.savedRuns.map((record) => [record.key, record]));
    for (const record of state.sessionRuns.values()) merged.set(record.key, record);
    return [...merged.values()].sort((left, right) => {
      return Date.parse(right.timestamp) - Date.parse(left.timestamp);
    });
  }
  function normalizeHistory(data) {
    if (!Array.isArray(data?.runs)) throw new Error("The server did not return run history.");
    const records = [];
    const seen = new Set();
    for (const item of data.runs) {
      if (!item || (item.mode !== "fixture" && item.mode !== "live")) continue;
      // Defense in depth: when operator access is not configured, no saved live evidence is exposed.
      if (item.mode === "live" && (!session.required || !session.authenticated)) continue;
      const key = recordKey(item);
      if (!key || seen.has(key) || typeof item.created_at !== "string" || !Number.isFinite(Date.parse(item.created_at))) continue;
      if (item.mode === "live" && !["flash", "pro"].includes(item.tts_model)) continue;
      // An historical record can never supply a playable audio URL or private provider request IDs.
      const clean = { ...item, audio_url: null, request_ids: {} };
      try { validateRun(clean, clean.case_id, clean.mode, clean.tts_model); } catch { continue; }
      if (typeof clean.case_id !== "string" || !clean.case_id) continue;
      seen.add(key);
      records.push({ key, data: clean, source: "history", timestamp: clean.created_at });
    }
    return records;
  }
  async function loadHistory() {
    if (isPreview) {
      state.historyReady = true;
      state.historyLoading = false;
      renderAuxiliary();
      return;
    }
    if (state.historyLoading) return;
    const version = workspaceVersion;
    state.historyLoading = true;
    state.historyError = "";
    renderAuxiliary();
    try {
      const response = await api("/api/history");
      if (version !== workspaceVersion) return;
      state.savedRuns = normalizeHistory(response);
      state.historyReady = true;
    } catch (err) {
      if (version !== workspaceVersion) return;
      if (session.required && err.status === 401) { expireSession(); return; }
      state.historyError = "Saved history could not be loaded. Current-session evidence is still available.";
    } finally {
      if (version === workspaceVersion) {
        state.historyLoading = false;
        renderAuxiliary();
      }
    }
  }
  function metricWer(data) { return Number.isFinite(data.wer) ? (data.wer * 100).toFixed(1) + "%" : "—"; }
  function metricEntities(data) {
    return data.entity_checks.length ? data.entity_checks.filter((check) => check.matched).length + "/" + data.entity_checks.length : "—";
  }
  function metricLatency(data) {
    return Number.isFinite(data.latency_ms) ? (data.latency_ms < 1000 ? Math.round(data.latency_ms) + " ms" : (data.latency_ms / 1000).toFixed(2) + " s") : "—";
  }
  function inspectRecord(record) {
    if (state.busy) return;
    state.inspected = record;
    renderResult();
    renderControls();
    refs.evidenceHeading.focus({ preventScroll: true });
    refs.evidenceHeading.scrollIntoView({ block: "start" });
  }
  function renderHistory() {
    const records = allRecords();
    const visible = refs.historyScope.value === "selected"
      ? records.filter((record) => record.data.case_id === state.selected) : records;
    const shown = visible.slice(0, 100);
    refs.historyRefresh.disabled = isPreview || state.historyLoading;
    const base = isPreview ? "Offline preview: current-session fixture evidence only."
      : state.historyLoading ? "Loading saved run history…"
      : state.historyError || (state.historyReady ? "History includes saved transcript-only evidence." : "History has not been loaded.");
    const count = shown.length ? " Showing " + shown.length + (shown.length !== visible.length ? " of " + visible.length : "") + " completed runs."
      : " No completed runs in this view.";
    refs.historyStatus.textContent = base + count;
    refs.historyScroll.hidden = !shown.length;
    refs.historyRows.replaceChildren(...shown.map((record) => {
      const data = record.data;
      const row = element("tr");
      const type = data.mode === "fixture" ? "Fixture" : "Live · " + (data.tts_model === "pro" ? "Pro" : "Flash");
      row.append(element("td", "", formatTime(record.timestamp)), element("td", "", data.case_id),
        element("td", "", type + " · " + data.model), element("td", "", metricWer(data)), element("td", "", metricEntities(data)),
        element("td", "history-source", sourceLabel(record)));
      const actionCell = element("td");
      const inspect = element("button", "history-inspect", "Inspect");
      inspect.type = "button";
      inspect.disabled = state.busy;
      inspect.setAttribute("aria-label", "Inspect " + data.case_id + " " + type + " run completed " + formatTime(record.timestamp));
      inspect.addEventListener("click", () => inspectRecord(record));
      actionCell.append(inspect); row.append(actionCell);
      return row;
    }));
  }
  function comparable(flash, pro) {
    return Boolean(flash && pro && flash.data.case_id === pro.data.case_id
      && flash.data.mode === "live" && pro.data.mode === "live"
      && flash.data.tts_model === "flash" && pro.data.tts_model === "pro"
      && flash.data.reference === pro.data.reference
      && typeof flash.data.speaker === "string" && flash.data.speaker.trim()
      && flash.data.speaker === pro.data.speaker);
  }
  function writeCompareOptions(select, records, selected, label) {
    const empty = element("option", "", "No completed live " + label + " run");
    empty.value = "";
    const options = records.map((record) => {
      const option = element("option", "", formatTime(record.timestamp) + " · " + (record.source === "history" ? "Saved history" : "Current session"));
      option.value = record.key;
      return option;
    });
    select.replaceChildren(...(options.length ? options : [empty]));
    select.value = selected;
    select.disabled = !options.length;
  }
  function safeAudioUrl(value) {
    if (typeof value !== "string" || !value.trim()) return null;
    try {
      const parsed = new URL(value, window.location.origin);
      return parsed.origin === window.location.origin && ["http:", "https:"].includes(parsed.protocol) ? parsed.href : null;
    } catch { return null; }
  }
  function compareColumn(record, label) {
    const data = record.data;
    const column = element("div", "compare-column");
    column.append(element("h3", "", label), element("p", "compare-model", data.model),
      element("p", "compare-source", formatTime(record.timestamp) + " · " + sourceLabel(record)));
    const metrics = element("dl", "compare-metrics");
    for (const [name, value] of [["Word error rate", metricWer(data)], ["Critical entities", metricEntities(data)], ["Measured latency", metricLatency(data)]]) {
      metrics.append(element("dt", "", name), element("dd", "", value));
    }
    const transcript = setSpeechLanguage(element("p", "compare-transcript", data.transcript || "No transcript returned."), runLanguage(data));
    transcript.dir = "auto";
    column.append(metrics, element("h4", "", "Observed transcript"), transcript, element("h4", "", "Audio evidence"));
    // Persisted records are always transcript-only, even if a server unexpectedly includes a URL.
    const audioUrl = record.source === "session" ? safeAudioUrl(data.audio_url) : null;
    const note = element("p", "compare-audio-note");
    if (audioUrl) {
      const audio = element("audio");
      audio.controls = true;
      audio.preload = "none";
      audio.src = audioUrl;
      audio.setAttribute("aria-label", label + " current-session audio playback");
      audio.addEventListener("error", () => { note.textContent = "Audio could not be played. Transcript evidence remains available."; });
      note.textContent = "Current-session audio only.";
      column.append(audio, note);
    } else {
      note.textContent = record.source === "history" ? "Saved transcript-only evidence; no audio retained." : "No playable audio artifact returned.";
      column.append(note);
    }
    return column;
  }
  function stopComparisonAudio() {
    for (const audio of refs.compareGrid.querySelectorAll("audio")) {
      audio.pause(); audio.removeAttribute("src"); audio.load();
    }
  }
  function renderComparison() {
    const selected = currentCase();
    if (state.compareCase !== state.selected) {
      state.compareCase = state.selected; state.compareFlash = ""; state.comparePro = ""; state.compareTouched = false;
    }
    const completed = allRecords().filter((record) => record.data.mode === "live" && record.data.case_id === state.selected);
    const flash = completed.filter((record) => record.data.tts_model === "flash");
    const pro = completed.filter((record) => record.data.tts_model === "pro");
    if (!state.compareTouched && flash.length && pro.length) {
      const matchingFlash = flash.find((left) => pro.some((right) => comparable(left, right)));
      if (matchingFlash) {
        state.compareFlash = matchingFlash.key;
        state.comparePro = pro.find((right) => comparable(matchingFlash, right)).key;
      }
    }
    if (!flash.some((record) => record.key === state.compareFlash)) state.compareFlash = flash[0]?.key ?? "";
    if (!pro.some((record) => record.key === state.comparePro)) state.comparePro = pro[0]?.key ?? "";
    writeCompareOptions(refs.compareFlash, flash, state.compareFlash, "Flash");
    writeCompareOptions(refs.comparePro, pro, state.comparePro, "Pro");
    const left = flash.find((record) => record.key === state.compareFlash);
    const right = pro.find((record) => record.key === state.comparePro);
    stopComparisonAudio();
    refs.compareGrid.replaceChildren();
    refs.compareResult.hidden = true;
    refs.comparisonDetail.hidden = true;
    refs.compareSelectors.hidden = !selected || selected.pro_only === true || (!flash.length && !pro.length);
    if (!selected) {
      refs.compareState.textContent = "Select a test case to compare completed evidence.";
    } else if (selected.pro_only === true) {
      refs.compareFlash.disabled = true;
      refs.comparePro.disabled = true;
      refs.compareState.textContent = "This expressive case requires Pro and cannot use Flash. Select a shared case to compare both models.";
    } else if (!left || !right) {
      refs.compareState.textContent = isPreview ? "Fixture demonstrations are not model benchmarks. A comparison requires completed live Flash and Pro runs."
        : "No matching pair of completed live runs yet. To compare, run each model separately on this case with the same voice and reference.";
    } else if (!comparable(left, right)) {
      refs.compareState.textContent = "These runs use different references or voices, or lack voice evidence. Select a matching pair; no comparison is shown.";
    } else {
      refs.compareState.textContent = "Matched pair: same test case, identical spoken reference and identical voice. No new API calls.";
      refs.compareRef.textContent = left.data.reference;
      setSpeechLanguage(refs.compareRef, runLanguage(left.data));
      refs.compareSpeaker.textContent = "Shared speaker: " + left.data.speaker;
      refs.compareGrid.replaceChildren(compareColumn(left, "Flash baseline"), compareColumn(right, "Pro beta"));
      const delta = Number.isFinite(left.data.wer) && Number.isFinite(right.data.wer) ? (right.data.wer - left.data.wer) * 100 : null;
      const entityComparable = JSON.stringify(left.data.entity_checks.map((check) => check.entity).sort()) === JSON.stringify(right.data.entity_checks.map((check) => check.entity).sort());
      refs.compareDifference.textContent = (delta == null ? "Word error rate change unavailable." : "WER change (Pro − Flash): " + (delta > 0 ? "+" : "") + delta.toFixed(1) + " percentage points.") + (entityComparable ? "" : " Entity sets differ; the entity counts are not directly comparable.");
      refs.compareResult.hidden = false;
      refs.comparisonDetail.hidden = false;
    }
    syncDetailVisibility();
  }
  function renderAuxiliary() { renderHistory(); renderComparison(); }

  function filterCases() {
    const language = refs.filter.value;
    const search = refs.search.value.trim().toLocaleLowerCase();
    return state.cases.filter((item) => (!language || item.language === language) &&
      (!search || [item.id, item.language, item.base_language, item.language_code, item.text, item.reference, ...(item.code_mixed === true ? ["code mixed code-mixed English"] : []), ...item.entities].some(
        (value) => typeof value === "string" && value.toLocaleLowerCase().includes(search))));
  }

  function renderQueue() {
    const visible = filterCases();
    const previousSelection = state.selected;
    if (!visible.some((item) => item.id === state.selected)) state.selected = visible[0]?.id ?? null;
    if (!visible.some((item) => item.id === state.queueFocus)) state.queueFocus = state.selected;
    synchronizeModel();
    const focusedCase = document.activeElement?.dataset?.caseId;
    refs.count.textContent = state.loading ? "—" : String(state.cases.length);
    refs.queueStatus.textContent = state.loading ? "Loading test cases…" :
      state.casesError || (visible.length ? `${visible.length} of ${state.cases.length} cases · ${new Set(state.cases.map((item) => item.language)).size} categories` : "No matching cases");
    refs.retry.hidden = !state.casesError;
    const fragment = document.createDocumentFragment();
    for (const item of visible) {
      const li = element("li");
      const button = element("button", "case-button");
      button.type = "button";
      button.dataset.caseId = item.id;
      button.setAttribute("aria-current", item.id === state.selected ? "true" : "false");
      button.disabled = state.busy || state.loading;
      button.tabIndex = !button.disabled && item.id === state.queueFocus ? 0 : -1;
      const preview = setSpeechLanguage(element("span", "case-preview", item.text), item);
      preview.dir = "auto";
      button.append(
        element("span", "case-label", item.language), element("span", "case-key", item.id), preview
      );
      if (item.pro_only === true) button.append(element("span", "case-pro-note", "Pro-only expressive case"));
      const available = [
        state.runs.has(runKey(item.id, "fixture")) && "Fixture",
        state.runs.has(runKey(item.id, "live", "flash")) && "Flash",
        state.runs.has(runKey(item.id, "live", "pro")) && "Pro",
      ].filter(Boolean);
      if (available.length) {
        button.append(element("span", "case-complete", "✓ " + available.join(" · ") + " evidence available"));
      }
      button.addEventListener("click", () => {
        state.selected = item.id;
        state.queueFocus = item.id;
        state.inspected = null;
        state.runError = "";
        renderQueue(); renderCase(); renderResult(); renderControls(); renderAuxiliary();
      });
      li.append(button); fragment.append(li);
    }
    refs.caseList.replaceChildren(fragment);
    if (focusedCase && !state.busy && !state.loading) {
      Array.from(refs.caseList.querySelectorAll("button")).find((button) => button.dataset.caseId === state.queueFocus)?.focus();
    }
    if (previousSelection !== state.selected) { state.runError = ""; state.inspected = null; }
  }

  function renderCase() {
    const item = currentCase();
    refs.heading.textContent = state.loading ? "Loading test suite…" : item ? "Evaluate speech" : "No case selected";
    refs.language.textContent = item ? [item.language, providerLanguage(item), item.code_mixed === true ? "English code-mixed" : ""].filter(Boolean).join(" · ") : "";
    refs.caseId.hidden = !item;
    refs.caseId.textContent = item?.id ?? "";
    refs.text.textContent = item?.text ?? "Select a test case from the queue to begin.";
    refs.text.dir = "auto";
    setSpeechLanguage(refs.text, item);
    refs.caseModelNote.hidden = item?.pro_only !== true;
    refs.caseModelNote.textContent = item?.pro_only === true ? "Pro-only prompt. Expressive instructions are sent to synthesis, not included in the spoken reference." : "";
    const spoken = typeof item?.reference === "string" && item.reference !== item.text ? item.reference : "";
    refs.caseReferencePanel.hidden = !spoken;
    refs.caseSpokenReference.textContent = spoken;
    setSpeechLanguage(refs.caseSpokenReference, item);
    const affect = typeof item?.expected_affect === "string" ? item.expected_affect.trim() : "";
    refs.caseAffect.hidden = !affect;
    refs.caseAffect.textContent = affect ? "Expected affect (human review): " + affect : "";
    refs.targets.hidden = !item?.entities.length;
    refs.targetList.replaceChildren(...(item?.entities ?? []).map((entity) => setSpeechLanguage(element("li", "", entity), item)));
  }

  function renderControls() {
    refs.filter.disabled = state.loading || state.busy || !state.cases.length;
    refs.search.disabled = refs.filter.disabled;
    refs.modeSwitch.disabled = state.busy;
    refs.live.disabled = !state.liveAvailable;
    refs.live.title = state.liveAvailable ? "" : "Live API is not configured on this server.";
    synchronizeModel();
    const proOnly = currentCase()?.pro_only === true;
    refs.modelFlash.disabled = proOnly;
    refs.modelPro.disabled = !state.proAvailable;
    refs.modelSelect.value = state.ttsModel;
    refs.modelSelect.disabled = state.busy || state.loading || state.mode !== "live" || !state.liveAvailable || proOnly;
    refs.modelNote.textContent = state.mode === "fixture" ? "Fixture runs make no model calls."
      : proOnly && !state.proAvailable ? "This case needs Pro beta; it is not enabled."
      : proOnly ? "This expressive case requires Pro."
      : !state.proAvailable ? "Pro beta is not enabled in this workspace."
       : state.ttsModel === "pro" ? (currentCase()?.pro_support_status === "candidate_unverified" ? "Pro is configured; this corpus candidate is not pre-verified." : "Pro beta enabled in this workspace.")
      : "Flash is the baseline model.";
    if (state.mode === "live" && proOnly && state.proAvailable && currentCase()?.pro_support_status === "candidate_unverified") {
      refs.modelNote.textContent = "Pro required; this corpus candidate is not pre-verified.";
    }
    refs.run.disabled = state.loading || state.busy || !currentCase() || (state.mode === "live" && !liveModelAvailable());
    refs.runLabel.textContent = state.busy ? "Evaluating…" : "Run evaluation";
    refs.runIcon.textContent = state.busy ? "…" : "▶";
    refs.modeNote.textContent = state.mode === "live" ? (liveModelAvailable() ? "Uses configured Sarvam API credits" : "Selected model is unavailable; use a fixture or another case.") : "Synthetic fixture · no API credits used";
    refs.runError.hidden = !state.runError;
    refs.runError.textContent = state.runError;
    refs.export.disabled = state.busy || !viewedRun();
  }

  function renderConnection(status, content) {
    refs.connection.dataset.state = isPreview ? "fixture" : status;
    refs.connectionText.textContent = isPreview ? "Offline fixture preview" : content;
  }

  function syncDetailVisibility() {
    const visible = !refs.observationDetail.hidden || !refs.comparisonDetail.hidden;
    refs.detailPanel.hidden = !visible;
    refs.workspaceGrid.dataset.details = visible ? "true" : "false";
  }

  function showState(title, copy) {
    refs.result.hidden = true;
    refs.observationDetail.hidden = true;
    refs.advisorySection.hidden = true;
    refs.resultState.hidden = false;
    refs.resultStateTitle.textContent = title;
    refs.resultStateCopy.textContent = copy;
    clearAudio();
    syncDetailVisibility();
  }

  function clearAudio() {
    if (refs.audio.hasAttribute("src")) {
      refs.audio.pause();
      refs.audio.removeAttribute("src");
      refs.audio.load();
    }
    refs.audio.hidden = true;
  }

  function renderResult() {
    const stored = viewedRun();
    refs.returnCurrent.hidden = !state.inspected;
    refs.resultHeading.textContent = state.inspected ? "Inspected run evidence" : "Run evidence";
    refs.inspectedNote.hidden = !state.inspected;
    refs.inspectedNote.textContent = state.inspected ? ("Inspecting " + state.inspected.data.case_id + " · " + sourceLabel(state.inspected) + ". No new model call was made.") : "";
    if (state.busy) {
      showState("Evaluation in progress", state.mode === "live"
        ? "Generating and transcribing audio. This can take a moment."
        : "Running the synthetic fixture.");
      return;
    }
    if (!stored) {
      showState("No run yet", state.mode === "live" && !liveModelAvailable()
        ? "The selected model is unavailable. Choose an enabled live model or run the synthetic fixture."
        : state.mode === "live" ? ("Run " + (state.ttsModel === "pro" ? "Bulbul v4 Pro" : "Bulbul v4 Flash") + " to inspect actual speech evidence.")
        : "Run a selected case to inspect transcript and entity accuracy.");
      return;
    }
    const data = stored.data;
    refs.result.hidden = false;
    refs.observationDetail.hidden = false;
    refs.observationDetailSubtitle.textContent = data.case_id + " · " + sourceLabel(stored);
    refs.resultState.hidden = true;
    refs.resultMode.dataset.mode = data.mode;
    refs.resultMode.textContent = data.mode === "fixture" ? "Synthetic fixture" : "Live API";
    refs.resultModel.textContent = data.model;
    const details = [];
    if (data.mode === "live" && typeof data.speaker === "string" && data.speaker) details.push(["Speaker", data.speaker]);
    if (data.mode === "live" && data.request_ids && typeof data.request_ids === "object" && !Array.isArray(data.request_ids)) {
      for (const [kind, id] of Object.entries(data.request_ids)) if (typeof id === "string" && id) details.push([kind + " request ID", id]);
    }
    refs.provenance.hidden = !details.length;
    refs.runDetails.replaceChildren(...details.flatMap(([key, value]) => [element("dt", "", key), element("dd", "", value)]));
    refs.resultTime.textContent = "· " + formatTime(stored.timestamp) + " · " + sourceLabel(stored);
    refs.wer.textContent = data.wer != null ? `${(data.wer * 100).toFixed(1)}%` : "—";
    const matched = data.entity_checks.filter((item) => item.matched).length;
    refs.entities.textContent = data.entity_checks.length ? `${matched}/${data.entity_checks.length}` : "—";
    refs.latency.textContent = data.latency_ms != null ? (data.latency_ms < 1000
      ? `${Math.round(data.latency_ms)} ms` : `${(data.latency_ms / 1000).toFixed(2)} s`) : "—";
    renderAudio(stored.source === "history" ? null : data.audio_url, data.mode, stored.source);
    const language = runLanguage(data);
    setSpeechLanguage(refs.resultReference, language);
    setSpeechLanguage(refs.resultTranscript, language);
    renderDiff(data.reference, data.transcript);
    refs.entitySummary.textContent = data.entity_checks.length
      ? `${matched} matched · ${data.entity_checks.length - matched} missing` : "Not evaluated";
    refs.entityChecks.replaceChildren(...(data.entity_checks.length
      ? data.entity_checks.map((check) => {
          const li = element("li");
          li.append(setSpeechLanguage(element("span", "", check.entity), language), element("span", check.matched ? "entity-pass" : "entity-fail", check.matched ? "✓ Matched" : "× Missing"));
          return li;
        })
      : [element("li", "", "This case has no critical entities.")]));
    const notes = Array.isArray(data.notes) ? data.notes.filter((note) => typeof note === "string")
      : typeof data.notes === "string" ? [data.notes] : [];
    if (Array.isArray(data.warnings)) notes.push(...data.warnings.filter((value) => typeof value === "string").map((value) => "Warning: " + value));
    if (stored.source === "session" && data.history_saved === false) notes.push("This evaluation completed, but was not saved to run history. Export the current report to retain its evidence.");
    refs.notesSection.hidden = !notes.length;
    refs.notes.replaceChildren(...notes.map((note) => element("li", "", note)));
    renderAdvisory();
    syncDetailVisibility();
  }


  const advisoryLabels = {analysis: "Sarvam 105B transcript triage", translation: "Sarvam Translate English review", prism: "Sarvam Prism semantic review", dictate: "Dictate same-audio recognition comparison"};

  function renderAdvisory() {
    const record = viewedRun();
    refs.advisorySection.hidden = isPreview || !record || record.data.mode !== "live";
    if (refs.advisorySection.hidden) return;
    const eligible = record.data.history_saved === true && typeof record.data.run_id === "string"
      && /^[0-9a-f]{32}$/.test(record.data.run_id) && session.required && session.authenticated;
    for (const [action, button] of Object.entries(refs.advisoryButtons)) {
      const needsCurrentAudio = action === "dictate" && (record.source !== "session" || !record.data.audio_url);
      button.disabled = !eligible || !state.advisoryAvailable[action] || state.advisoryBusy !== null || needsCurrentAudio;
      button.title = !state.advisoryAvailable[action] ? "Provider is not enabled on this server." : needsCurrentAudio ? "Dictate needs current-run audio; history stores transcripts only." : "";
    }
    const selected = state.advisorySelected.get(record.key);
    const resultKey = selected ? record.key + ":" + selected : null;
    const status = resultKey ? state.advisoryRecords.get(resultKey) : null;
    refs.advisoryResult.replaceChildren();
    refs.advisoryResult.hidden = true;
    if (resultKey && state.advisoryBusy === resultKey) {
      refs.advisoryStatus.textContent = "Request in progress. This may consume credits.";
      return;
    }
    refs.advisoryStatus.textContent = !eligible ? "This action requires a saved live run and authenticated workspace."
      : status?.error || (!Object.values(state.advisoryAvailable).some(Boolean)
        ? "No advisory provider is enabled on this server."
        : "Select an enabled action to analyze the saved transcript. No request is automatic.");
    if (!status?.result) return;
    const output = status.result;
    const block = refs.advisoryResult;
    block.hidden = false;
    block.append(element("h4", "", advisoryLabels[selected] || "Advisory"));
    block.append(element("p", "fine-print", "Model-generated advice only · Not an audio examination or measured score"));
    if (selected === "analysis") {
      block.append(element("p", "", output.summary));
      for (const diff of output.differences) {
        const item = element("div", "advisory-difference");
        item.append(element("p", "", "Reference: " + (diff.reference_excerpt || "(none)")),
          element("p", "", "Transcript: " + (diff.transcript_excerpt || "(none)")),
          element("p", "", diff.observation));
        block.append(item);
      }
      for (const [title, values] of [["Possible causes (hypotheses)", output.possible_causes], ["Manual verification", output.next_steps]]) {
        if (!values.length) continue;
        block.append(element("h5", "", title));
        const list = element("ul", "run-notes");
        list.append(...values.map(value => element("li", "", value)));
        block.append(list);
      }
    } else if (selected === "translation") {
      block.append(element("p", "", output.notes || ""));
      if (output.status === "completed" || output.status === "not_needed") {
        const pair = element("div", "advisory-difference");
        pair.append(element("h5", "", "Reference in English"), element("p", "", output.reference_translation || "(empty)"),
          element("h5", "", "Transcript in English"), element("p", "", output.transcript_translation || "(empty)"));
        block.append(pair);
      }
    } else if (selected === "prism") {
      block.append(element("p", "", output.notes || ""));
      for (const [title, decision] of [["Meaning agreement", output.meaning_agreement], ["Critical meaning", output.critical_meaning]]) {
        const detail = element("div", "advisory-difference");
        detail.append(element("h5", "", title), element("p", "", String(decision.choice) + " · Provider confidence " + (decision.confidence * 100).toFixed(0) + "%"));
        block.append(detail);
      }
    } else if (selected === "dictate") {
      block.append(element("p", "", output.notes || ""));
      const scoreLabel = (score) => {
        if (!score || !Number.isFinite(score.wer)) return "—";
        const checks = Array.isArray(score.entity_checks) ? score.entity_checks : [];
        return "Lexical WER " + (score.wer * 100).toFixed(1) + "% · Entities " + checks.filter(item => item.matched).length + "/" + checks.length;
      };
      for (const [label, value, score] of [["Raw recognition", output.transcript, output.raw_score],
        [output.status === "degraded" ? "Finished text (raw fallback)" : "Finished text", output.text, output.finished_score]]) {
        const detail = element("div", "advisory-difference");
        detail.append(element("h5", "", label), element("p", "", value || "(empty)"), element("p", "fine-print", scoreLabel(score)));
        block.append(detail);
      }
      block.append(element("p", "fine-print", "The raw and finished scores compare the same reference. A lower word-error rate alone is not proof of improved recognition or naturalness."));
    }
  }

  async function runAdvisory(action) {
    const record = viewedRun();
    if (!record || record.data.mode !== "live" || record.data.history_saved !== true
        || !/^[0-9a-f]{32}$/.test(record.data.run_id || "") || !state.advisoryAvailable[action]
        || !session.required || !session.authenticated || state.advisoryBusy
        || (action === "dictate" && (record.source !== "session" || !record.data.audio_url))) return;
    const version = workspaceVersion;
    const key = record.key + ":" + action;
    state.advisorySelected.set(record.key, action);
    state.advisoryBusy = key;
    state.advisoryRecords.delete(key);
    renderAdvisory();
    try {
      const data = await api("/api/runs/" + encodeURIComponent(record.data.run_id) + "/advisory/" + action,
        {method: "POST"}, 150000);
      if (version !== workspaceVersion) return;
      if (data?.run_id !== record.data.run_id || data?.action !== action || data?.advisory !== true || !data.result)
        throw new Error("The server did not return the requested advisory.");
      if (action === "analysis" && (typeof data.result.summary !== "string" || !Array.isArray(data.result.differences)
          || !Array.isArray(data.result.possible_causes) || !Array.isArray(data.result.next_steps)))
        throw new Error("The server did not return valid transcript triage.");
      if (action === "translation" && !["completed", "not_needed", "unsupported"].includes(data.result.status))
        throw new Error("The server did not return a valid translation status.");
      if (action === "prism" && ![data.result.meaning_agreement, data.result.critical_meaning].every(value => value && typeof value.choice === "string" && Number.isFinite(value.confidence)))
        throw new Error("The server did not return valid typed decisions.");
      if (action === "dictate" && (!["completed", "degraded"].includes(data.result.status) || typeof data.result.transcript !== "string" || typeof data.result.text !== "string"))
        throw new Error("The server did not return valid Dictate evidence.");
      state.advisoryRecords.set(key, {result: data.result});
    } catch (err) {
      if (version !== workspaceVersion) return;
      if (session.required && err.status === 401) { expireSession(); return; }
      state.advisoryRecords.set(key, {error: err.timedOut
        ? "The advisory request timed out. The provider may still consume credits; check before trying again."
        : err.message || "The advisory action failed."});
    } finally {
      if (version === workspaceVersion) {
        state.advisoryBusy = null;
        renderAdvisory();
      }
    }
  }

  function renderAudio(audioUrl, mode, source = "session") {
    clearAudio();
    refs.audioStatus.textContent = mode === "fixture" ? "Fixture evidence" : source === "history" ? "Saved transcript only" : "Live artifact";
    refs.audioEmpty.hidden = false;
    refs.audioEmpty.textContent = mode === "fixture"
      ? "This fixture has no generated audio. No synthesis call was made."
      : source === "history" ? "Audio is not retained in run history. Inspect the saved transcript and metrics." : "No audio artifact returned.";
    if (source === "history" || typeof audioUrl !== "string" || !audioUrl.trim()) return;
    try {
      const parsed = new URL(audioUrl, window.location.origin);
      if (parsed.origin !== window.location.origin || !["http:", "https:"].includes(parsed.protocol)) {
        refs.audioEmpty.textContent = "Audio artifact could not be loaded from this workbench.";
        return;
      }
      refs.audio.src = parsed.href;
      refs.audio.hidden = false;
      refs.audioEmpty.hidden = true;
    } catch {
      refs.audioEmpty.textContent = "Invalid audio artifact path.";
    }
  }

  // Find a longest common subsequence for visual, case-sensitive token highlights.
  // It is intentionally separate from the evaluator's normalization and metric.
  function differences(left, right) {
    const a = left.match(/\S+/gu) ?? [];
    const b = right.match(/\S+/gu) ?? [];
    if (a.length * b.length > 250000) return null; // Cap work on unexpected long responses.
    const dp = Array.from({length: a.length + 1}, () => new Uint32Array(b.length + 1));
    for (let i = a.length - 1; i >= 0; i--) {
      for (let j = b.length - 1; j >= 0; j--) {
        dp[i][j] = a[i] === b[j] ? dp[i + 1][j + 1] + 1 : Math.max(dp[i + 1][j], dp[i][j + 1]);
      }
    }
    const matchA = new Set(), matchB = new Set();
    let i = 0, j = 0;
    while (i < a.length && j < b.length) {
      if (a[i] === b[j]) { matchA.add(i++); matchB.add(j++); }
      else if (dp[i + 1][j] >= dp[i][j + 1]) i++;
      else j++;
    }
    return { matchA, matchB };
  }

  function renderTokens(target, content, matches, kind) {
    target.replaceChildren();
    if (!content) { target.textContent = "No text returned."; return; }
    if (!matches) { target.textContent = content; return; }
    let index = 0;
    for (const part of content.match(/\s+|\S+/gu) ?? []) {
      if (/^\s+$/u.test(part)) target.append(document.createTextNode(part));
      else {
        target.append(matches.has(index)
          ? document.createTextNode(part)
          : element("mark", kind, part));
        index++;
      }
    }
  }

  function renderDiff(reference, transcript) {
    const diff = differences(reference, transcript);
    renderTokens(refs.resultReference, reference, diff?.matchA, "missing");
    renderTokens(refs.resultTranscript, transcript, diff?.matchB, "added");
  }


  function documentTerminal(status) {
    return ["completed", "partially_completed", "failed", "rejected", "cancelled"].includes(String(status || "").toLowerCase());
  }

  function renderSuites() {
    const documentSuite = state.suites?.document;
    const voiceSuite = state.suites?.voice_agents;
    const docEnabled = !isPreview && session.required && session.authenticated && documentSuite?.available === true;
    const voiceEnabled = !isPreview && session.required && session.authenticated && voiceSuite?.available === true;
    refs.documentConfig.textContent = docEnabled ? "Configured" : "Not configured";
    refs.voiceConfig.textContent = voiceEnabled ? "Configured" : "Not configured";
    const docCase = documentSuite?.case;
    const voiceCase = voiceSuite?.case;
    refs.documentCase.textContent = docCase ? (docCase.title || "Synthetic invoice") + " · Curated fields only; submitting may spend credits."
      : "A curated synthetic document; no uploaded personal files.";
    refs.voiceCase.textContent = voiceCase ? (voiceCase.title || "Configured synthetic test") + " · Read-only existing evidence; no call is made."
      : "Import an existing configured synthetic test run only. No new agent or call is created.";
    const job = state.documentJob;
    const docPending = job?.job_handle && !documentTerminal(job.status);
    refs.documentSubmit.disabled = !docEnabled || !!state.suiteBusy || !!docPending;
    refs.documentStatus.disabled = !docEnabled || !!state.suiteBusy || !docPending;
    refs.voiceImport.disabled = !voiceEnabled || !!state.suiteBusy;
    refs.documentMessage.textContent = state.suiteBusy?.startsWith("document") ? "Request in progress…"
      : state.suiteErrors.document || (job ? "Job status: " + job.status : docEnabled ? "Submit once, then check status explicitly." : "Enable Document AI and workspace auth in the server environment.");
    refs.voiceMessage.textContent = state.suiteBusy === "voice-import" ? "Importing configured synthetic evidence…"
      : state.suiteErrors.voice || (state.voiceResult ? "Imported status: " + state.voiceResult.status : voiceEnabled ? "Import is read-only." : "Configure a synthetic Voice Agents test import on the server.");
    refs.documentResult.replaceChildren();
    refs.documentResult.hidden = !job;
    if (job) {
      refs.documentResult.append(element("h4", "", "Document evidence · " + (job.model || "Sarvam Vision")));
      if (Array.isArray(job.fields)) {
        refs.documentResult.append(element("p", "", String(job.matched) + "/" + String(job.total) + " expected fields matched"));
        for (const field of job.fields) {
          const row = element("div", "advisory-difference");
          row.append(element("h5", "", field.field), element("p", "", "Expected: " + String(field.expected ?? "—")),
            element("p", "", "Observed: " + String(field.observed ?? "—")),
            element("p", "fine-print", field.matched ? "Exact match" : "Mismatch"));
          refs.documentResult.append(row);
        }
      }
    }
    const voice = state.voiceResult;
    refs.voiceResult.replaceChildren();
    refs.voiceResult.hidden = !voice;
    if (voice) {
      refs.voiceResult.append(element("h4", "", "Imported synthetic agent test"),
        element("p", "fine-print", "Provider-reported simulation results, not real-world call evidence."));
      if (Number.isFinite(voice.total_executions)) refs.voiceResult.append(element("p", "", "Completed " + String(voice.completed_executions) + "/" + voice.total_executions + " · Passed " + String(voice.total_pass)));
      for (const execution of (Array.isArray(voice.executions) ? voice.executions : [])) {
        const detail = element("div", "advisory-difference");
        for (const turn of (Array.isArray(execution.turns) ? execution.turns : []))
          detail.append(element("p", "", String(turn.role) + ": " + String(turn.content)));
        for (const verdict of (Array.isArray(execution.verdicts) ? execution.verdicts : []))
          detail.append(element("p", "fine-print", String(verdict.name) + " · " + String(verdict.verdict) + " · " + String(verdict.reasoning || "")));
        refs.voiceResult.append(detail);
      }
    }
  }

  async function runSuite(action) {
    if (isPreview || state.suiteBusy || !session.required || !session.authenticated) return;
    const isDocument = action.startsWith("document");
    const type = isDocument ? "document" : "voice";
    if (isDocument ? state.suites?.document?.available !== true : state.suites?.voice_agents?.available !== true) return;
    let path = "/api/suites/voice-agents/import";
    if (action === "document-submit") path = "/api/suites/document/submit";
    if (action === "document-status") {
      if (!state.documentJob?.job_handle || documentTerminal(state.documentJob.status)) return;
      path = "/api/suites/document/" + encodeURIComponent(state.documentJob.job_handle) + "/status";
    }
    const version = workspaceVersion;
    state.suiteBusy = action;
    state.suiteErrors[type] = "";
    renderSuites();
    try {
      const data = await api(path, {method: "POST"}, 180000);
      if (version !== workspaceVersion) return;
      if (!data || typeof data.status !== "string") throw new Error("The suite did not return valid evidence.");
      if (isDocument) {
        if (!/^[0-9a-f]{32}$/.test(data.job_handle || "")) throw new Error("Document suite returned an invalid handle.");
        state.documentJob = data;
      } else state.voiceResult = data;
    } catch (err) {
      if (version !== workspaceVersion) return;
      if (session.required && err.status === 401) { expireSession(); return; }
      state.suiteErrors[type] = err.timedOut ? "Request timed out. Check provider state before retrying; an external job may exist." : err.message || "Suite request failed.";
    } finally {
      if (version === workspaceVersion) {
        state.suiteBusy = null;
        renderSuites();
      }
    }
  }

  async function refresh() {
    const version = workspaceVersion;
    state.loading = true;
    state.casesError = "";
    renderQueue(); renderCase(); renderControls(); renderAuxiliary();
    const [caseResponse, healthResponse, suiteResponse] = await Promise.allSettled([
      api("/api/cases").then(normalizeCases), api("/api/health"), isPreview ? Promise.resolve(null) : api("/api/suites"),
    ]);
    if (version !== workspaceVersion) return;
    state.suites = suiteResponse.status === "fulfilled" ? suiteResponse.value : null;
    renderSuites();
    state.liveAvailable = !isPreview && healthResponse.status === "fulfilled" && healthResponse.value?.live_available === true;
    state.proAvailable = state.liveAvailable && healthResponse.value?.pro_available === true;
    state.advisoryAvailable = Object.fromEntries(["analysis", "translation", "prism", "dictate"].map(action => [action,
      !isPreview && healthResponse.status === "fulfilled" && healthResponse.value?.[action + "_available"] === true]));
    renderConnection(state.liveAvailable ? "live" : healthResponse.status === "fulfilled" ? "fixture" : "offline",
      state.liveAvailable ? "Live API configured" : healthResponse.status === "fulfilled"
        ? "Fixture mode available" : "Server health unavailable");
    if (caseResponse.status === "fulfilled") {
      state.cases = caseResponse.value;
      const oldLanguage = refs.filter.value;
      const counts = new Map();
      for (const item of state.cases) counts.set(item.language, (counts.get(item.language) ?? 0) + 1);
      const languages = [...counts.keys()].sort((a, b) => a.localeCompare(b));
      const all = element("option", "", "All languages (" + state.cases.length + ")");
      all.value = "";
      const options = languages.map((language) => {const option = element("option", "", language + " (" + counts.get(language) + ")"); option.value = language; return option;});
      refs.filter.replaceChildren(all, ...options);
      refs.filter.value = languages.includes(oldLanguage) ? oldLanguage : "";
    } else {
      state.cases = [];
      state.casesError = caseResponse.reason.message || "Could not load cases.";
    }
    state.loading = false;
    renderQueue(); renderCase(); renderResult(); renderControls(); renderAuxiliary();
    await loadHistory();
  }

  async function runEvaluation() {
    const item = currentCase();
    synchronizeModel();
    if (!item || state.busy || state.loading || (state.mode === "live" && !liveModelAvailable())) return;
    const mode = state.mode;
    const model = state.ttsModel;
    const version = workspaceVersion;
    state.busy = true;
    state.inspected = null;
    state.runError = "";
    renderQueue(); renderControls(); renderResult(); renderAuxiliary();
    try {
      const data = await api("/api/runs", {
        method: "POST", headers: {"Content-Type": "application/json"},
        body: JSON.stringify({case_id: item.id, mode, ...(mode === "live" ? {tts_model: model} : {})}),
      }, mode === "live" ? 240000 : 15000);
      if (version !== workspaceVersion) return;
      const validated = validateRun(data, item.id, mode, model);
      const record = sessionRecord(validated);
      state.runs.set(runKey(item.id, mode, model), record);
      state.sessionRuns.set(record.key, record);
    } catch (err) {
      if (version !== workspaceVersion) return;
      if (session.required && err.status === 401) { expireSession(); return; }
      state.runError = mode === "live" && err.timedOut
        ? "The live run timed out in this workbench. The provider may still complete the request and consume credits; check the server before retrying."
        : err.message || "Evaluation failed. No new result was recorded.";
    } finally {
      if (version === workspaceVersion) {
        state.busy = false;
        renderQueue(); renderControls(); renderResult(); renderAuxiliary();
      }
    }
  }

  function exportReport() {
    const run = viewedRun();
    if (!run || state.busy) return;
    const blob = new Blob([JSON.stringify({
      ...run.data, recorded_at: run.timestamp, evidence_source: run.source === "history" ? "saved transcript-only history" : "current session",
      evidence_type: run.data.mode === "fixture" ? "synthetic fixture; not an actual model result" : "live API response",
      note: run.source === "history" ? "Audio and provider request IDs are not retained in saved history." : "Audio URL refers to a server artifact; availability depends on the originating workbench.",
    }, null, 2)], {type: "application/json"});
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = `svaratrace-${String(run.data.case_id).replace(/[^a-zA-Z0-9_-]/g, "_")}-${run.data.mode}${run.data.mode === "live" ? "-" + run.data.tts_model : ""}.json`;
    document.body.append(link);
    link.click(); link.remove();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  }

  refs.caseList.addEventListener("keydown", (event) => {
    if (state.busy || state.loading || event.altKey || event.ctrlKey || event.metaKey || event.shiftKey || !["ArrowUp", "ArrowDown", "Home", "End"].includes(event.key)) return;
    const buttons = [...refs.caseList.querySelectorAll("button")];
    const index = buttons.indexOf(document.activeElement);
    if (index < 0 || !buttons.length) return;
    const next = event.key === "Home" ? 0 : event.key === "End" ? buttons.length - 1
      : Math.max(0, Math.min(buttons.length - 1, index + (event.key === "ArrowUp" ? -1 : 1)));
    event.preventDefault();
    state.queueFocus = buttons[next].dataset.caseId;
    buttons.forEach((button, i) => { button.tabIndex = i === next ? 0 : -1; });
    buttons[next].focus();
  });
  refs.filter.addEventListener("change", () => { state.inspected = null; renderQueue(); renderCase(); renderResult(); renderControls(); renderAuxiliary(); });
  refs.search.addEventListener("input", () => { state.inspected = null; renderQueue(); renderCase(); renderResult(); renderControls(); renderAuxiliary(); });
  refs.retry.addEventListener("click", refresh);
  refs.modeSwitch.addEventListener("change", (evt) => {
    if (evt.target.name !== "mode" || state.busy) return;
    state.mode = evt.target.value;
    state.inspected = null;
    synchronizeModel();
    state.runError = "";
    renderResult(); renderControls();
  });
  refs.modelSelect.addEventListener("change", (evt) => {
    if (state.busy || state.mode !== "live" || currentCase()?.pro_only === true) return;
    const model = evt.target.value;
    if (model !== "flash" && (model !== "pro" || !state.proAvailable)) return;
    state.ttsModel = model;
    state.inspected = null;
    state.runError = "";
    renderResult(); renderControls();
  });
  refs.compareFlash.addEventListener("change", () => { state.compareFlash = refs.compareFlash.value; state.compareTouched = true; renderComparison(); });
  refs.comparePro.addEventListener("change", () => { state.comparePro = refs.comparePro.value; state.compareTouched = true; renderComparison(); });
  refs.historyRefresh.addEventListener("click", loadHistory);
  refs.historyScope.addEventListener("change", renderHistory);
  refs.returnCurrent.addEventListener("click", () => { state.inspected = null; renderResult(); renderControls(); refs.evidenceHeading.focus({preventScroll:true}); });
  for (const [button, section, heading] of [[refs.observationDetailJump, refs.observationDetail, refs.observationDetailHeading], [refs.comparisonDetailJump, refs.comparisonDetail, refs.comparisonDetailHeading]]) {
    button.addEventListener("click", () => {
      if (section.hidden || product.workspace.hidden) return;
      heading.focus({ preventScroll: true });
      heading.scrollIntoView({ block: "start", behavior: "auto" });
    });
  }
  refs.run.addEventListener("click", runEvaluation);
  refs.export.addEventListener("click", exportReport);
  for (const [action, button] of Object.entries(refs.advisoryButtons)) button.addEventListener("click", () => runAdvisory(action));
  refs.documentSubmit.addEventListener("click", () => runSuite("document-submit"));
  refs.documentStatus.addEventListener("click", () => runSuite("document-status"));
  refs.voiceImport.addEventListener("click", () => runSuite("voice-import"));
  refs.audio.addEventListener("error", () => {
    if (!refs.audio.hasAttribute("src")) return;
    refs.audioEmpty.textContent = "The audio artifact could not be played. The transcript evidence is still available.";
    refs.audioEmpty.hidden = false;
  });
  function clearWorkspace() {
    workspaceVersion++;
    workspaceLoaded = false;
    workspaceLoading = null;
    state.cases = [];
    state.selected = null;
    state.queueFocus = null;
    state.mode = "fixture";
    state.ttsModel = "flash";
    state.liveAvailable = false;
    state.proAvailable = false;
    state.advisoryAvailable = {};
    state.advisoryRecords.clear();
    state.advisorySelected.clear();
    state.advisoryBusy = null;
    state.suites = null;
    state.suiteBusy = null;
    state.documentJob = null;
    state.voiceResult = null;
    state.suiteErrors = {};
    renderSuites();
    state.loading = true;
    state.busy = false;
    state.casesError = "";
    state.runError = "";
    state.runs.clear();
    state.sessionRuns.clear();
    state.savedRuns = [];
    state.historyLoading = false;
    state.historyReady = false;
    state.historyError = "";
    state.inspected = null;
    state.compareCase = null;
    state.compareFlash = "";
    state.comparePro = "";
    state.compareTouched = false;
    refs.historyScope.value = "all";
    refs.search.value = "";
    const all = element("option", "", "All languages");
    all.value = "";
    refs.filter.replaceChildren(all);
    refs.modeSwitch.querySelector('input[value="fixture"]').checked = true;
    clearAudio();
    renderQueue(); renderCase(); renderResult(); renderControls(); renderAuxiliary();
  }

  function setNotice(message) {
    product.notice.textContent = message;
    product.notice.hidden = !message;
  }

  function showView(view) {
    const changed = activeView !== view;
    activeView = view;
    if (view !== "signin") { product.password.value = ""; setPasswordVisibility(false); }
    product.landing.hidden = view !== "home";
    product.signin.hidden = view !== "signin";
    product.workspace.hidden = view !== "workspace";
    refs.connection.hidden = view !== "workspace";
    for (const [link, active] of [[product.navHome, view === "home"], [product.navWorkspace, view !== "home"]]) {
      if (active) link.setAttribute("aria-current", "page");
      else link.removeAttribute("aria-current");
    }
    product.signout.hidden = isPreview || !session.required || !session.authenticated;
    product.signout.disabled = session.signing;
    document.title = view === "home" ? "SvaraTrace | Speech quality"
      : view === "signin" ? "Workspace access | SvaraTrace" : "SvaraTrace | Voice evaluation workbench";
    if (changed && typeof window.scrollTo === "function") window.scrollTo({ top: 0, behavior: "auto" });
  }

  function signinMessage(text = "", invalid = false) {
    product.signinError.textContent = text;
    product.signinError.hidden = !text;
    product.password.setAttribute("aria-invalid", invalid ? "true" : "false");
  }
  function setPasswordVisibility(visible) {
    product.password.type = visible ? "text" : "password";
    product.passwordToggle.textContent = visible ? "Hide" : "Show";
    product.passwordToggle.setAttribute("aria-label", visible ? "Hide password" : "Show password");
  }

  function renderSignin({ checking = false, unavailable = false, preview = false } = {}) {
    product.previewContinue.hidden = !preview;
    if (preview) {
      product.signinTitle.textContent = "Sign in to your workspace."
      product.signinStatus.textContent = "Sign-in design preview. Authentication is inactive in this offline file.";
      product.signinForm.hidden = false;
      product.retry.hidden = true;
    } else if (checking) {
      product.signinTitle.textContent = "Checking workspace access";
      product.signinStatus.textContent = "Verifying whether this workspace requires sign-in.";
      product.signinForm.hidden = true;
      product.retry.hidden = true;
    } else if (unavailable) {
      product.signinTitle.textContent = "Workspace connection unavailable";
      product.signinStatus.textContent = "Could not verify workspace access. Retry when the server is running.";
      product.signinForm.hidden = true;
      product.retry.hidden = false;
    } else {
      product.signinTitle.textContent = "Sign in to your workspace."
      product.signinStatus.textContent = "This workspace is protected by an operator-configured password.";
      product.signinForm.hidden = false;
      product.retry.hidden = true;
    }
    product.signinSubmit.disabled = session.signing || preview;
    product.password.disabled = session.signing || preview;
    product.passwordToggle.disabled = session.signing || preview;
    product.signinForm.setAttribute("aria-busy", session.signing ? "true" : "false");
    product.signinSubmit.firstChild.textContent = session.signing ? "Signing in… " : "Sign in ";
  }

  function validateSession(data) {
    if (!data || typeof data.required !== "boolean" || typeof data.authenticated !== "boolean") {
      throw new Error("The server did not return a valid authentication state.");
    }
    return { required: data.required, authenticated: data.authenticated };
  }

  async function readSession() {
    if (isPreview) {
      session.required = false;
      session.authenticated = false;
      return { required: false, authenticated: false };
    }
    if (session.checking) return session.checking;
    session.checking = api("/api/auth/session", {}, 10000).then(validateSession);
    try {
      const result = await session.checking;
      const lostAccess = session.required && session.authenticated && result.required && !result.authenticated;
      session.required = result.required;
      session.authenticated = result.authenticated;
      if (lostAccess) clearWorkspace();
      return result;
    } finally { session.checking = null; }
  }

  function replaceRoute(hash) {
    if (location.hash === hash) return;
    try { history.replaceState(null, "", hash); }
    catch { location.hash = hash; }
  }

  async function openWorkspace() {
    replaceRoute("#workspace");
    showView("workspace");
    if (!workspaceLoaded && !workspaceLoading) {
      const version = workspaceVersion;
      const loading = refresh().then(() => {
        if (version === workspaceVersion) workspaceLoaded = !state.casesError;
      });
      workspaceLoading = loading;
      try { await loading; }
      finally { if (workspaceLoading === loading) workspaceLoading = null; }
    }
  }

  function focusOverviewWorkflow() {
    const version = routeVersion;
    const section = $("how-it-works");
    const heading = $("process-title");
    const reveal = () => {
      if (version !== routeVersion || product.landing.hidden) return;
      heading.focus({ preventScroll: true });
      // Compute the offset after showing the landing view, including its actual
      // sticky header on mobile. No smooth-scroll race with the hash router.
      const header = typeof document.querySelector === "function" ? document.querySelector(".header") : null;
      if (header && typeof section.getBoundingClientRect === "function" &&
          typeof header.getBoundingClientRect === "function" && typeof window.scrollTo === "function" &&
          Number.isFinite(window.scrollY)) {
        const top = Math.max(0, window.scrollY + section.getBoundingClientRect().top - header.getBoundingClientRect().height - 16);
        window.scrollTo({ top, behavior: "auto" });
      } else section.scrollIntoView({ block: "start", behavior: "auto" });
    };
    if (typeof window.requestAnimationFrame === "function") window.requestAnimationFrame(reveal);
    else reveal();
  }

  async function route() {
    const version = ++routeVersion;
    const hash = location.hash || "#home";
    if (!["#signin", "#workspace"].includes(hash)) {
      showView("home");
      if (hash === "#how-it-works") focusOverviewWorkflow();
      return;
    }
    showView("signin");
    signinMessage("");
    if (isPreview && hash === "#signin") {
      renderSignin({ preview: true });
      return;
    }
    renderSignin({ checking: true });
    try {
      const data = await readSession();
      if (version !== routeVersion) return;
      if (data.required && !data.authenticated) {
        replaceRoute("#signin");
        renderSignin();
      } else {
        await openWorkspace();
      }
    } catch {
      if (version !== routeVersion) return;
      renderSignin({ unavailable: true });
    }
  }

  function expireSession() {
    session.authenticated = false;
    clearWorkspace();
    replaceRoute("#signin");
    showView("signin");
    signinMessage("Your workspace session expired. Sign in again to continue.");
    renderSignin();
  }

  async function signIn(event) {
    event.preventDefault();
    if (session.signing || isPreview || session.required !== true) return;
    const password = product.password.value;
    if (!password) return;
    const version = routeVersion;
    session.signing = true;
    setPasswordVisibility(false);
    signinMessage("");
    renderSignin();
    try {
      const result = validateSession(await api("/api/auth/login", {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({password}),
      }, 15000));
      session.required = result.required;
      session.authenticated = result.authenticated;
      if (session.required && !session.authenticated) throw new Error("The server did not establish a workspace session.");
      product.password.value = "";
      if (version === routeVersion) await openWorkspace();
      else showView(product.landing.hidden ? (product.workspace.hidden ? "signin" : "workspace") : "home");
    } catch (err) {
      product.password.value = "";
      signinMessage(err.status === 401 ? "Incorrect workspace password. Try again."
        : err.status === 429 ? "Too many attempts. Wait before trying again."
        : "Sign-in could not be verified. Check the server and retry.", err.status === 401);
    } finally {
      session.signing = false;
      renderSignin();
      if (!product.signin.hidden && product.password.getAttribute("aria-invalid") === "true") product.password.focus({ preventScroll: true });
      product.signout.disabled = false;
    }
  }

  async function signOut() {
    if (session.signing || !session.authenticated || !session.required) return;
    session.signing = true;
    product.signout.disabled = true;
    setNotice("");
    try {
      const result = validateSession(await api("/api/auth/logout", { method: "POST" }));
      if (result.required && result.authenticated) throw new Error("The server did not end the session.");
      session.authenticated = false;
      session.required = result.required;
      clearWorkspace();
      replaceRoute("#home");
      showView("home");
      setNotice("");
      product.navWorkspace.focus();
    } catch {
      setNotice("Sign-out could not be confirmed. Retry to end the workspace session.");
    } finally {
      session.signing = false;
      product.signout.disabled = false;
    }
  }

  function initThemePreference() {
    const root = document.documentElement;
    const toggle = $("theme-toggle");
    if (!root || !toggle) return;
    const key = "svaratrace-theme";
    let theme = root.dataset.theme === "dark" ? "dark" : "light";
    // The prepaint script normally applied this already. Read again as a safe
    // fallback if inline initialization was unavailable.
    try {
      const saved = window.localStorage.getItem(key);
      if (saved === "light" || saved === "dark") theme = saved;
    } catch (_) { /* Appearance is usable without storage. */ }
    function apply(next, persist = false) {
      theme = next === "dark" ? "dark" : "light";
      root.dataset.theme = theme;
      root.style.colorScheme = theme;
      const dark = theme === "dark";
      toggle.setAttribute("aria-pressed", dark ? "true" : "false");
      toggle.title = dark ? "Switch to light theme" : "Switch to dark theme";
      if (persist) {
        try { window.localStorage.setItem(key, theme); }
        catch (_) { /* Change remains visible for this page. */ }
      }
    }
    toggle.addEventListener("click", () => apply(theme === "dark" ? "light" : "dark", true));
    window.addEventListener("storage", (event) => {
      if (event.key === key) apply(event.newValue === "dark" ? "dark" : "light");
    });
    apply(theme);
  }

  // Progressive enhancement for the landing specimen. Without JavaScript the
  // three semantic stages and native fragment links remain readable in the
  // horizontally scrollable region. No API calls are attached to these controls.
  function initLandingSpecimen() {
    const specimen = $("landing-specimen");
    const viewport = $("specimen-viewport");
    const controls = $("specimen-controls");
    const previous = $("specimen-prev");
    const next = $("specimen-next");
    const position = $("specimen-position");
    const tabs = [$("specimen-tab-synthesize"), $("specimen-tab-recognize"), $("specimen-tab-evaluate")];
    let active = 0;
    function paint(index) {
      active = Math.max(0, Math.min(tabs.length - 1, index));
      specimen.dataset.stage = String(active);
      tabs.forEach((tab, i) => {
        if (i === active) tab.setAttribute("aria-current", "step");
        else tab.removeAttribute("aria-current");
      });
      previous.disabled = active === 0;
      next.disabled = active === tabs.length - 1;
      position.textContent = "Stage " + (active + 1) + " of " + tabs.length;
    }
    function go(index) {
      paint(index);
      const width = viewport.clientWidth;
      if (!(width > 0)) return;
      const reduced = typeof window.matchMedia === "function" && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
      if (typeof viewport.scrollTo === "function") viewport.scrollTo({left: active * width, behavior: reduced ? "auto" : "smooth"});
      else viewport.scrollLeft = active * width;
    }
    tabs.forEach((tab, index) => tab.addEventListener("click", (event) => {
      event.preventDefault();
      go(index);
    }));
    previous.addEventListener("click", () => go(active - 1));
    next.addEventListener("click", () => go(active + 1));
    viewport.addEventListener("scroll", () => {
      if (!(viewport.clientWidth > 0)) return;
      const nearest = Math.round(viewport.scrollLeft / viewport.clientWidth);
      if (nearest !== active) paint(nearest);
    }, { passive: true });
    viewport.addEventListener("keydown", (event) => {
      if (event.target !== viewport || event.altKey || event.ctrlKey || event.metaKey || event.shiftKey) return;
      let target = active;
      if (event.key === "ArrowRight") target++;
      else if (event.key === "ArrowLeft") target--;
      else if (event.key === "Home") target = 0;
      else if (event.key === "End") target = tabs.length - 1;
      else return;
      event.preventDefault();
      go(target);
    });
    controls.hidden = false;
    paint(0);
  }

  initThemePreference();
  initLandingSpecimen();
  for (const link of [$("hero-how-link"), $("footer-how-link")]) {
    link.addEventListener("click", (event) => {
      if ((event.button != null && event.button !== 0) || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
      event.preventDefault();
      // Handle same-hash clicks explicitly; a hashchange alone cannot do so.
      if (location.hash !== "#how-it-works") {
        try { history.pushState(null, "", "#how-it-works"); }
        catch { location.hash = "#how-it-works"; }
      }
      route();
    });
  }
  product.previewNotice.hidden = !isPreview;
  if (isPreview) product.heroOpen.firstChild.textContent = "Open fixture preview ";
  product.passwordToggle.addEventListener("click", () => {
    if (product.password.disabled || session.signing || isPreview) return;
    setPasswordVisibility(product.password.type !== "text");
    product.password.focus({ preventScroll:true });
  });
  product.password.addEventListener("input", () => signinMessage(""));
  product.signinForm.addEventListener("submit", signIn);
  product.signout.addEventListener("click", signOut);
  product.retry.addEventListener("click", route);
  for (const [button, heading] of [[$("jump-case"), $("case-heading")], [$("jump-evidence"), $("result-heading")], [$("jump-compare"), $("compare-heading")], [$("jump-history"), $("history-heading")], [$("jump-suites"), $("suites-heading")]]) {
    button.addEventListener("click", () => {
      if (product.workspace.hidden) return;
      heading.focus({ preventScroll: true });
      heading.scrollIntoView({ block: "start", behavior: "auto" });
    });
  }
  product.skip.addEventListener("click", (event) => {
    event.preventDefault();
    const visible = [product.landing, product.signin, product.workspace].find((main) => !main.hidden);
    if (visible) { visible.tabIndex = -1; visible.focus({ preventScroll: true }); visible.scrollIntoView({ block: "start" }); }
  });
  window.addEventListener("hashchange", route);
  route();
})();
