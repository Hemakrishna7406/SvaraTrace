(() => {
  "use strict";

  const $ = (id) => document.getElementById(id);
  const state = {
    cases: [], selected: null, queueFocus: null, mode: "fixture", ttsModel: "flash", liveAvailable: false, proAvailable: false,
    loading: true, busy: false, casesError: "", runError: "", runs: new Map(),
    sessionRuns: new Map(), savedRuns: [], historyLoading: false, historyError: "", historyReady: false,
    advisoryAvailable: {}, advisoryRecords: new Map(), advisorySelected: new Map(), advisoryBusy: null,
    suites: null, suiteBusy: {document:null, voice:null}, suiteCatalogLoading: false, documentUncertain: false, documentJob: null, voiceResult: null, suiteErrors: {},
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
    suiteRefresh: $("suite-refresh"), suiteCatalogStatus: $("suite-catalog-status"), documentExpected: $("document-expected"), documentCost: $("document-cost"), documentStepSubmit: $("document-step-submit"), documentStepStatus: $("document-step-status"), documentStepResults: $("document-step-results"), voiceStepImport: $("voice-step-import"), voiceStepResults: $("voice-step-results"),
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
    showWorkspacePanel("evidence");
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
    // React BoardUI dashboard uses the same real, de-duplicated evidence records.
    // Keep native DOM fallback and allow old JS/CSS/browser clients to work.
    if (window.SvaraTraceDashboard) {
      const info = record => ({key:record.key,caseId:record.data.case_id,mode:record.data.mode,
        model:record.data.model,time:formatTime(record.timestamp),wer:metricWer(record.data),
        entities:metricEntities(record.data),source:sourceLabel(record)});
      const loaded = !state.loading && !state.casesError;
      window.SvaraTraceDashboard.summary({cases:loaded?String(state.cases.length):"—",
        categories:loaded?String(new Set(state.cases.map(item=>item.language)).size):"—",
        fixture:String(records.filter(record=>record.data.mode==="fixture").length),
        live:String(records.filter(record=>record.data.mode==="live").length),
        historyPartial:!state.historyReady||state.historyLoading});
      window.SvaraTraceDashboard.history(shown.map(info),records.slice(0,5).map(info),state.busy,
        refs.historyScope.value,key=>{refs.historyScope.value=key;renderHistory();},
        key=>{const record=allRecords().find(item=>item.key===key);if(record)inspectRecord(record);});
    }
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
    syncWorkspaceContext();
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
    refs.runIcon.textContent = state.busy ? "…" : "▶︎";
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
    const panel = product.workspace.dataset.workspaceView || "case";
    const enhanced = product.workspace.dataset.workspaceEnhanced === "true";
    const visible = !enhanced ? !refs.observationDetail.hidden || !refs.comparisonDetail.hidden
      : panel === "evidence" ? !refs.observationDetail.hidden
      : panel === "compare" ? !refs.comparisonDetail.hidden : false;
    refs.detailPanel.hidden = !visible;
    refs.workspaceGrid.dataset.details = visible ? "true" : "false";
  }

  function showState(title, copy) {
    window.SvaraTraceDashboard?.evidence(null);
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
    syncWorkspaceContext();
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
    window.SvaraTraceDashboard?.evidence({wer:refs.wer.textContent,entities:refs.entities.textContent,latency:refs.latency.textContent,fixture:data.mode==="fixture"});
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

  function advisoryViewState(action, record, eligible) {
    const key = record.key + ":" + action;
    const stored = state.advisoryRecords.get(key);
    const busy = state.advisoryBusy === key;
    const needsCurrentAudio = action === "dictate" && (record.source !== "session" || !record.data.audio_url);
    const reason = !eligible ? "Requires a saved live run and authenticated workspace."
      : !state.advisoryAvailable[action] ? "Provider is not enabled on this server."
      : needsCurrentAudio ? "Current-run audio required; saved history does not retain audio."
      : state.advisoryBusy !== null && !busy ? "Another advisory is running; wait to avoid concurrent requests." : "";
    let phase = busy ? "running" : stored?.error ? "error"
      : ["not_needed", "unsupported"].includes(stored?.result?.status) ? "skipped"
      : stored?.result?.status === "degraded" ? "degraded"
      : stored?.result ? "success" : reason ? "unavailable" : "ready";
    return {phase, reason, stored, busy};
  }

  function renderAdvisory() {
    const record = viewedRun();
    refs.advisorySection.hidden = isPreview || !record || record.data.mode !== "live";
    if (refs.advisorySection.hidden) return;
    const eligible = record.data.history_saved === true && typeof record.data.run_id === "string"
      && /^[0-9a-f]{32}$/.test(record.data.run_id) && session.required && session.authenticated;
    const selected = state.advisorySelected.get(record.key);
    const phases = {ready: "Ready", running: "Running…", success: "Completed", skipped: "Skipped · no API call", degraded: "Degraded · raw fallback", error: "Failed", unavailable: "Unavailable"};
    refs.advisoryResult.replaceChildren();
    refs.advisoryResult.hidden = true;
    for (const [action, button] of Object.entries(refs.advisoryButtons)) {
      const view = advisoryViewState(action, record, eligible);
      const card = button.closest(".advisory-action");
      card.dataset.phase = view.phase;
      card.dataset.selected = String(selected === action);
      const badge = card.querySelector(".advisory-state");
      badge.textContent = phases[view.phase] + (selected === action ? " · Last selected" : "");
      if (view.busy && typeof document !== "undefined") {
        const spinner = document.getElementById("advisory-spinner-template");
        if (spinner?.content) badge.prepend(spinner.content.cloneNode(true));
      }
      const hint = card.querySelector(".advisory-hint");
      hint.textContent = view.reason || (view.phase === "running" ? "Waiting for the provider response. Credits may be consumed."
        : view.stored?.error || (view.phase === "skipped" ? view.stored.result.notes || "No provider request was needed."
        : view.phase === "success" || view.phase === "degraded" ? "Result below. Running again may use more credits."
        : action === "translation" ? "Native and code-mixed cases use their supported translation routes. English evidence needs no translation." : ""));
      button.disabled = view.busy || Boolean(view.reason);
      button.setAttribute("aria-busy", String(view.busy));
      button.setAttribute("aria-pressed", String(selected === action));
      if (view.phase === "running" || view.stored) {
        refs.advisoryResult.hidden = false;
        const panel = element("article", "advisory-result-panel");
        panel.dataset.phase = view.phase;
        panel.append(element("h4", "", advisoryLabels[action] + " · " + phases[view.phase]));
        refs.advisoryResult.append(panel);
        if (view.busy) panel.append(element("p", "fine-print", "Request in progress. Waiting for a real provider response; no percentage estimate available."));
        else if (view.stored.error) panel.append(element("p", "", view.stored.error));
        else renderAdvisoryOutput(panel, action, view.stored.result);
      }
    }
    refs.advisoryStatus.textContent = !eligible ? "Advisory actions require a saved live run and authenticated workspace."
      : state.advisoryBusy ? "An advisory request is in progress. Wait before starting another."
      : selected ? advisoryLabels[selected] + " · " + phases[advisoryViewState(selected, record, eligible).phase] + ". Results remain below for this run."
      : "Choose an enabled action. No provider request is automatic.";
  }

  function renderAdvisoryOutput(block, selected, output) {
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
      if (output.model) block.append(element("p", "fine-print", "Provider model: " + output.model));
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
      if (output.usage && typeof output.usage === "object") {
        const usage = element("div", "advisory-difference");
        usage.append(element("h5", "", "Provider usage"));
        for (const [label, field] of [["Audio duration (s)", "audio_duration_s"], ["Words", "words"], ["Input tokens", "llm_input_tokens"], ["Output tokens", "llm_output_tokens"]]) {
          usage.append(element("p", "fine-print", label + ": " + (output.usage[field] ?? "Unavailable")));
        }
        if (output.missing_usage_fields?.length || Object.values(output.usage).some(value => value == null) || !["audio_duration_s", "words", "llm_input_tokens", "llm_output_tokens"].every(field => field in output.usage)) {
          usage.append(element("p", "fine-print", "Provider usage metadata is incomplete; unavailable counts are not zero."));
        }
        block.append(usage);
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


  const DOC_STATES = ["pending", "running", "completed", "partially_completed", "failed", "rejected"];
  const VOICE_STATES = ["created", "running", "completed", "failed"];
  const FIELD_LABELS = {invoice_number: "Invoice number", invoice_date: "Invoice date", buyer: "Buyer", total_inr: "Total (INR)"};
  let displayedDocument = null, displayedVoice = null, displayedExpected = null;

  function documentResolved(job) {
    return !!job && (["failed", "rejected"].includes(job.status) ||
      (["completed", "partially_completed"].includes(job.status) && Array.isArray(job.fields)));
  }

  function validCatalog(data) {
    if (!data || !["document", "voice_agents"].every(key =>
      typeof data[key]?.available === "boolean" && typeof data[key]?.case?.title === "string"))
      throw new Error("The server returned an invalid suite catalog.");
    return data;
  }

  function suiteReadiness(suite) {
    if (isPreview) return ["Preview only", "setup", "This preview cannot run provider product tests."];
    if (state.suiteCatalogLoading) return ["Checking", "idle", "Checking server configuration…"];
    if (state.suiteErrors.catalog) return ["Unavailable", "error", "Refresh configuration to retry the catalog request."];
    if (!session.required || !session.authenticated) return ["Authentication required", "setup", "Configure workspace authentication and sign in to use provider product tests."];
    if (!suite) return ["Checking", "idle", "Waiting for the product suite catalog."];
    if (suite.available !== true) return ["Not enabled", "setup", "Enable this optional suite in the server configuration. No provider request was made."];
    return ["Configured", "ready", "Server configuration is enabled. Provider access is checked only when you run the action."];
  }

  function setSuiteBadge(node, info) {
    node.textContent = info[0];
    node.dataset.state = info[1];
  }

  function setSuiteMessage(node, text, error = false) {
    node.textContent = text;
    node.dataset.state = error ? "error" : "idle";
  }

  function setSuiteStep(node, status) {
    node.dataset.step = status;
    if (status === "current") node.setAttribute("aria-current", "step");
    else node.removeAttribute("aria-current");
  }

  function suiteStatusLabel(status) {
    return ({pending:"Pending", running:"Running", completed:"Completed", partially_completed:"Partially completed",
      failed:"Failed", rejected:"Rejected", created:"Created"})[status] || "Unknown";
  }

  function suiteStatStrip(values) {
    const strip = element("dl", "suite-stat-strip");
    for (const [label, value] of values) {
      const cell = element("div");
      cell.append(element("dt", "", label), element("dd", "", String(value)));
      strip.append(cell);
    }
    return strip;
  }

  function renderDocumentResult(job) {
    if (displayedDocument === job) return;
    displayedDocument = job;
    refs.documentResult.replaceChildren();
    refs.documentResult.hidden = !job;
    if (!job) return;
    refs.documentResult.append(element("h4", "", "Document job evidence"),
      element("p", "suite-result-meta", (job.model || "Sarvam Vision") + " · " + suiteStatusLabel(job.status)));
    if (Array.isArray(job.fields)) {
      refs.documentResult.append(suiteStatStrip([["Exact field matches", job.matched + " / " + job.total],
        ["Pages processed", job.usage?.pages_processed ?? "Unavailable"], ["Job status", suiteStatusLabel(job.status)]]));
      const wrap = element("div", "suite-field-table-wrap");
      const table = element("table", "suite-field-table");
      const thead = element("thead"), headings = element("tr"), tbody = element("tbody");
      for (const label of ["Field", "Expected", "Observed", "Exact check", "Provider confidence"]) {
        const th = element("th", "", label); th.setAttribute("scope", "col"); headings.append(th);
      }
      thead.append(headings);
      for (const field of job.fields) {
        const row = element("tr"), name = element("th", "", FIELD_LABELS[field.field] || field.field);
        name.setAttribute("scope", "row");
        row.append(name, element("td", "", String(field.expected)),
          element("td", "", field.observed == null ? "Not found" : String(field.observed)),
          element("td", field.matched ? "suite-match" : "suite-mismatch", field.matched ? "Match" : "Mismatch"),
          element("td", "", Number.isFinite(field.confidence) ? (field.confidence * 100).toFixed(1) + "%" : "Unavailable"));
        tbody.append(row);
      }
      table.append(thead, tbody); wrap.append(table); refs.documentResult.append(wrap);
    } else refs.documentResult.append(element("p", "fine-print", documentResolved(job)
      ? "The provider did not complete the extraction; no score is available."
      : "No field comparison returned yet. Check this existing job."));
    if (typeof job.note === "string") refs.documentResult.append(element("p", "fine-print", job.note));
  }

  function renderVoiceResult(voice) {
    if (displayedVoice === voice) return;
    displayedVoice = voice;
    refs.voiceResult.replaceChildren();
    refs.voiceResult.hidden = !voice;
    if (!voice) return;
    refs.voiceResult.append(element("h4", "", "Imported synthetic test evidence"),
      element("p", "suite-result-meta", (voice.model || "Sarvam Voice Agents") + " · App version " + voice.app_version + " · " + suiteStatusLabel(voice.status)),
      suiteStatStrip([["Completed executions", voice.completed_executions + " / " + voice.total_executions],
        ["Provider pass count", voice.total_pass], ["Run status", suiteStatusLabel(voice.status)]]),
      element("p", "fine-print", "Provider-reported simulated tests only. Judge verdicts are not an independent SvaraTrace score."));
    if (!Array.isArray(voice.executions) || !voice.executions.length) {
      refs.voiceResult.append(element("p", "fine-print", "No completed transcript or judge verdicts imported. Check the existing run later."));
    } else {
      for (const execution of voice.executions) {
        const item = element("details", "suite-execution");
        const verdicts = execution.verdicts;
        const passed = verdicts.filter(v => v.verdict === "Pass").length;
        const summary = element("summary", "", "Execution " + (execution.index + 1) + " · " + passed + " / " + verdicts.length + " provider verdicts passed");
        item.open = execution.index === 0;
        const content = element("div", "suite-execution-body");
        const transcript = element("div"), grades = element("div");
        transcript.append(element("h5", "", "Simulated conversation"));
        grades.append(element("h5", "", "Provider judge verdicts"));
        for (const turn of execution.turns) {
          const row = element("div", "suite-turn"), copy = element("p", "", turn.content);
          copy.dir = "auto";
          row.append(element("strong", "", turn.role === "user" ? "Test user" : "Agent"), copy);
          transcript.append(row);
        }
        for (const verdict of verdicts) {
          const row = element("div", "suite-verdict"), head = element("div", "suite-verdict-heading");
          head.append(element("strong", "", verdict.name),
            element("span", verdict.verdict === "Pass" ? "suite-match" : "suite-mismatch", verdict.verdict));
          row.append(head);
          if (verdict.reasoning) { const reasoning = element("p", "", verdict.reasoning); reasoning.dir = "auto"; row.append(reasoning); }
          grades.append(row);
        }
        content.append(transcript, grades); item.append(summary, content); refs.voiceResult.append(item);
      }
    }
    if (typeof voice.note === "string") refs.voiceResult.append(element("p", "fine-print", voice.note));
  }

  function renderSuites() {
    const docSuite = state.suites?.document, voiceSuite = state.suites?.voice_agents;
    const doc = suiteReadiness(docSuite), voice = suiteReadiness(voiceSuite);
    const docEnabled = doc[1] === "ready", voiceEnabled = voice[1] === "ready";
    setSuiteBadge(refs.documentConfig, doc); setSuiteBadge(refs.voiceConfig, voice);
    refs.suiteRefresh.disabled = isPreview || state.suiteCatalogLoading || !!state.suiteBusy.document || !!state.suiteBusy.voice;
    setSuiteMessage(refs.suiteCatalogStatus, state.suiteErrors.catalog
      ? "Configuration could not be loaded. " + state.suiteErrors.catalog
      : state.suiteCatalogLoading ? "Checking server configuration…" : isPreview ? "Provider actions are unavailable in the offline preview."
      : "These suites are separate from speech benchmarks. Configuration does not confirm provider entitlement.", !!state.suiteErrors.catalog);
    const docCase = docSuite?.case, voiceCase = voiceSuite?.case;
    refs.documentCase.textContent = docCase?.input || "A single fictional invoice; no personal files or upload.";
    refs.voiceCase.textContent = voiceCase?.input || "Read one existing, operator-approved synthetic test at its committed app version.";
    const expected = docCase?.expected || null;
    if (displayedExpected !== expected) {
      displayedExpected = expected;
      refs.documentExpected.replaceChildren();
      refs.documentExpected.hidden = !expected;
      if (expected) for (const [field, value] of Object.entries(expected)) {
        const cell = element("div"); cell.append(element("dt", "", FIELD_LABELS[field] || field), element("dd", "", String(value)));
        refs.documentExpected.append(cell);
      }
    }
    refs.documentCost.textContent = Number.isFinite(docCase?.estimated_cost_inr)
      ? "Estimated submission cost ₹" + docCase.estimated_cost_inr.toFixed(2) + " (not a billing quote). Status checks do not create a new job."
      : "Submitting the invoice may spend credits. Status checks do not create a new job.";

    const job = state.documentJob, pending = !!job && !documentResolved(job);
    const busyDoc = state.suiteBusy.document, busyVoice = state.suiteBusy.voice;
    refs.documentSubmit.hidden = pending;
    refs.documentSubmit.disabled = !docEnabled || !!busyDoc || pending || state.documentUncertain;
    refs.documentSubmit.textContent = busyDoc === "document-submit" ? "Submitting invoice…" : job ? "Submit another invoice" : "Submit synthetic invoice";
    refs.documentStatus.hidden = !pending;
    refs.documentStatus.disabled = !docEnabled || !!busyDoc || !pending;
    refs.documentStatus.textContent = busyDoc === "document-status" ? "Checking job…" : "Check existing job";
    refs.voiceImport.disabled = !voiceEnabled || !!busyVoice;
    refs.voiceImport.textContent = busyVoice ? "Importing evidence…" : state.voiceResult ? "Refresh imported evidence" : "Import test evidence";

    setSuiteStep(refs.documentStepSubmit, job ? "done" : "current");
    setSuiteStep(refs.documentStepStatus, job ? documentResolved(job) ? "done" : "current" : "idle");
    setSuiteStep(refs.documentStepResults, job && Array.isArray(job.fields) ? "done" : "idle");
    setSuiteStep(refs.voiceStepImport, state.voiceResult ? "done" : "current");
    setSuiteStep(refs.voiceStepResults, state.voiceResult?.status === "completed" ? "done" : state.voiceResult ? "current" : "idle");
    const docError = state.suiteErrors.document;
    const voiceError = state.suiteErrors.voice;
    setSuiteMessage(refs.documentMessage, busyDoc === "document-submit" ? "Submitting one synthetic extraction job…"
      : busyDoc === "document-status" ? "Checking this existing job (no new submission)…"
      : docError || (job ? documentResolved(job) ? "Job " + suiteStatusLabel(job.status).toLowerCase() + "."
        : suiteStatusLabel(job.status) + ". Check this existing job; do not submit a duplicate."
        : docEnabled ? "Submit once, then check the existing job for its results." : doc[2]), !!docError);
    setSuiteMessage(refs.voiceMessage, busyVoice ? "Reading the configured synthetic test run…"
      : voiceError || (state.voiceResult ? "Imported run " + suiteStatusLabel(state.voiceResult.status).toLowerCase() + "."
        : voiceEnabled ? "Ready to read the configured run. This will not start a test." : voice[2]), !!voiceError);
    renderDocumentResult(job); renderVoiceResult(state.voiceResult);
  }

  function validDocumentEvidence(data, previous, action) {
    if (!data || !DOC_STATES.includes(data.status) || !/^[0-9a-f]{32}$/.test(data.job_handle || "") ||
        typeof data.model !== "string" || (action === "document-status" && data.job_handle !== previous?.job_handle))
      throw new Error("Document suite returned invalid or mismatched job evidence.");
    if (action === "document-status" && ["completed", "partially_completed"].includes(data.status) && !Array.isArray(data.fields))
      throw new Error("Document job completed without field evidence. Check the existing job again.");
    if (data.fields !== undefined) {
      if (!["completed", "partially_completed"].includes(data.status) || !Array.isArray(data.fields) || !data.fields.length
          || !Number.isInteger(data.total) || data.total !== data.fields.length || !Number.isInteger(data.matched)
          || data.matched !== data.fields.filter(field => field?.matched === true).length
          || data.fields.some(field => !field || typeof field.field !== "string" || typeof field.matched !== "boolean"
            || !Number.isFinite(field.confidence) || field.confidence < 0 || field.confidence > 1))
        throw new Error("Document suite returned invalid field evidence.");
    }
    return data;
  }

  function validVoiceEvidence(data) {
    if (!data || !VOICE_STATES.includes(data.status) || typeof data.model !== "string"
        || !Number.isInteger(data.app_version) || data.app_version < 1
        || ![data.total_executions, data.completed_executions, data.total_pass].every(n => Number.isInteger(n) && n >= 0 && n <= 20)
        || data.total_executions < 1 || data.total_pass > data.completed_executions || data.completed_executions > data.total_executions)
      throw new Error("Voice Agents returned invalid execution evidence.");
    if (data.status === "completed" && (!Array.isArray(data.executions) || data.executions.length !== data.total_executions
        || data.completed_executions !== data.total_executions
        || data.executions.some(execution => !Number.isInteger(execution?.index) || !Array.isArray(execution.turns)
          || !execution.turns.length || !Array.isArray(execution.verdicts) || !execution.verdicts.length
          || execution.turns.some(turn => !["user", "assistant"].includes(turn?.role) || typeof turn.content !== "string")
          || execution.verdicts.some(v => typeof v?.name !== "string" || !["Pass", "Fail"].includes(v.verdict) || typeof v.reasoning !== "string"))))
      throw new Error("Voice Agents returned incomplete transcript or judge evidence.");
    if (data.status !== "completed") return {...data, executions: []};
    return data;
  }

  function acceptSuiteCatalog(result) {
    state.suiteCatalogLoading = false;
    if (isPreview) { state.suites = null; state.suiteErrors.catalog = ""; return; }
    try {
      if (result.status !== "fulfilled") throw result.reason;
      state.suites = validCatalog(result.value);
      state.suiteErrors.catalog = "";
    } catch (err) {
      state.suites = null;
      state.suiteErrors.catalog = err?.message || "Could not load product suites.";
    }
  }

  async function refreshSuiteCatalog() {
    if (isPreview || state.suiteCatalogLoading || state.suiteBusy.document || state.suiteBusy.voice) return;
    const version = workspaceVersion;
    state.suiteCatalogLoading = true; state.suiteErrors.catalog = ""; renderSuites();
    const [result] = await Promise.allSettled([api("/api/suites")]);
    if (version !== workspaceVersion) return;
    if (result.status === "rejected" && session.required && result.reason?.status === 401) { expireSession(); return; }
    acceptSuiteCatalog(result); renderSuites();
  }

  async function runSuite(action) {
    if (isPreview || !session.required || !session.authenticated || state.suiteCatalogLoading) return;
    const isDocument = action.startsWith("document"), type = isDocument ? "document" : "voice";
    if (state.suiteBusy[type] || (isDocument ? state.suites?.document?.available !== true : state.suites?.voice_agents?.available !== true)) return;
    let path = "/api/suites/voice-agents/import";
    if (action === "document-submit") {
      if (state.documentUncertain || (state.documentJob && !documentResolved(state.documentJob))) return;
      path = "/api/suites/document/submit";
    }
    if (action === "document-status") {
      if (!state.documentJob?.job_handle || documentResolved(state.documentJob)) return;
      path = "/api/suites/document/" + encodeURIComponent(state.documentJob.job_handle) + "/status";
    }
    const version = workspaceVersion;
    const focusSubmit = action === "document-submit" && document.activeElement === refs.documentSubmit;
    state.suiteBusy[type] = action; state.suiteErrors[type] = ""; renderSuites();
    try {
      const data = await api(path, {method: "POST"}, 180000);
      if (version !== workspaceVersion) return;
      if (isDocument) {
        state.documentJob = validDocumentEvidence(data, state.documentJob, action);
        state.documentUncertain = false;
      } else state.voiceResult = validVoiceEvidence(data);
    } catch (err) {
      if (version !== workspaceVersion) return;
      if (session.required && err.status === 401) { expireSession(); return; }
      if (action === "document-status" && err.status === 404) {
        state.documentJob = null;
        state.suiteErrors.document = "This job handle is no longer available on the server. Check the provider before starting a new extraction.";
      } else if (action === "document-submit" && (err.timedOut || !err.status || err.status === 502 || err.status >= 500 && err.status !== 503)) {
        state.documentUncertain = true;
        state.suiteErrors.document = "Submission outcome is uncertain. A provider job may already exist; check the provider before retrying. This session will not submit a duplicate.";
      } else {
        state.suiteErrors[type] = err.timedOut
          ? "Request timed out. Check this existing provider job or run again later." : err.message || "Suite request failed.";
      }
    } finally {
      if (version === workspaceVersion) {
        state.suiteBusy[type] = null;
        renderSuites();
        if (focusSubmit && state.documentJob && !documentResolved(state.documentJob) &&
            (document.activeElement === refs.documentSubmit || document.activeElement === document.body)) refs.documentStatus.focus({preventScroll:true});
      }
    }
  }

  async function refresh() {
    const version = workspaceVersion;
    state.loading = true;
    state.casesError = "";
    state.suiteCatalogLoading = !isPreview; renderSuites();
    renderQueue(); renderCase(); renderControls(); renderAuxiliary();
    const [caseResponse, healthResponse, suiteResponse] = await Promise.allSettled([
      api("/api/cases").then(normalizeCases), api("/api/health"), isPreview ? Promise.resolve(null) : api("/api/suites"),
    ]);
    if (version !== workspaceVersion) return;
    if (suiteResponse.status === "rejected" && session.required && suiteResponse.reason?.status === 401) { expireSession(); return; }
    acceptSuiteCatalog(suiteResponse);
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
      if (!product.workspace.hidden && product.workspace.dataset.workspaceView === "case") {
        showWorkspacePanel("evidence");
        window.scrollTo({top:0,behavior:"auto"});
      }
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
        if (product.workspace.dataset.workspaceView === "evidence") refs.evidenceHeading.focus({preventScroll:true});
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
  refs.suiteRefresh.addEventListener("click", refreshSuiteCatalog);
  refs.documentSubmit.addEventListener("click", () => runSuite("document-submit"));
  refs.documentStatus.addEventListener("click", () => runSuite("document-status"));
  refs.voiceImport.addEventListener("click", () => runSuite("voice-import"));
  refs.audio.addEventListener("error", () => {
    if (!refs.audio.hasAttribute("src")) return;
    refs.audioEmpty.textContent = "The audio artifact could not be played. The transcript evidence is still available.";
    refs.audioEmpty.hidden = false;
  });
  function clearWorkspace() {
    showWorkspacePanel("case");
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
    state.suiteBusy = {document:null, voice:null};
    state.suiteCatalogLoading = false;
    state.documentUncertain = false;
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

  const workspaceViews = {
    case: ["jump-case", "Benchmark runner", "Select a curated case, choose a run mode, and evaluate the transcript."],
    evidence: ["jump-evidence", "Run evidence", "Inspect measured lexical results, critical entities and available audio."],
    compare: ["jump-compare", "Model comparison", "Compare completed Flash and Pro runs for the selected case."],
    history: ["jump-history", "Run history", "Inspect saved transcript evidence and current-session evaluations."],
    suites: ["jump-suites", "Product suites", "Inspect Document AI and Voice Agents in their independent workflows."]
  };
  function syncWorkspaceContext() {
    const panel = product.workspace.dataset.workspaceView || "case";
    const context = $("workspace-case-context");
    if (!context) return; // Older cached HTML: preserve its scroll navigation.
    const run = panel === "evidence" ? viewedRun() : null;
    const id = run?.data.case_id || currentCase()?.id;
    const item = state.cases.find(candidate => candidate.id === id);
    context.hidden = !id || panel === "history" || panel === "suites";
    context.textContent = id ? [item?.language || run?.data.language, id].filter(Boolean).join(" · ") : "";
  }
  function showWorkspacePanel(panel) {
    if (!workspaceViews[panel]) return false;
    const titleNode = $("workspace-title");
    const descriptionNode = $("workspace-description");
    const crumbNode = $("workspace-breadcrumb-label");
    const panels = {
      case: [refs.workspaceGrid.querySelector(".queue-slot"), $("selected-case-panel")],
      evidence: [$("run-evidence-panel")], compare: [$("compare-panel")],
      history: [$("run-history")], suites: [$("product-suites")]
    };
    if (!titleNode || !descriptionNode || !crumbNode ||
        Object.values(panels).some(nodes => nodes.some(node => !node))) return false;
    // Native hidden state ensures the selected content opens even when CSS was
    // cached from an older release. Old JS cannot set this enhancement marker,
    // so the stylesheet deliberately leaves all panels reachable in that case.
    product.workspace.dataset.workspaceEnhanced = "true";
    product.workspace.dataset.workspaceView = panel;
    for (const [key, nodes] of Object.entries(panels)) {
      for (const node of nodes) node.hidden = key !== panel;
    }
    const [, title, description] = workspaceViews[panel];
    titleNode.textContent = title;
    descriptionNode.textContent = description;
    crumbNode.textContent = title;
    for (const [key, [id]] of Object.entries(workspaceViews)) {
      const button = $(id);
      if (key === panel) button.setAttribute("aria-current", "page");
      else button.removeAttribute("aria-current");
    }
    syncWorkspaceContext();
    syncDetailVisibility();
    return true;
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
    const authButtonLabel = product.signinSubmit.querySelector(".boardui-label") || product.signinSubmit;
    authButtonLabel.firstChild.textContent = session.signing ? "Signing in… " : "Sign in ";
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
      root.classList.toggle("dark", theme === "dark");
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
  for (const [panel, heading] of [["case", $("case-heading")], ["evidence", $("result-heading")], ["compare", $("compare-heading")], ["history", $("history-heading")], ["suites", $("suites-heading")]]) {
    $(workspaceViews[panel][0]).addEventListener("click", () => {
      if (product.workspace.hidden) return;
      const switched = showWorkspacePanel(panel);
      heading.focus({preventScroll:true});
      if (switched) {
        window.scrollTo({top:0,behavior:"auto"});
        const bounds = heading.getBoundingClientRect();
        if (bounds.top > window.innerHeight - 80 || bounds.bottom < 0)
          heading.scrollIntoView({block:"start",behavior:"auto"});
      } else heading.scrollIntoView({block:"start",behavior:"auto"});
    });
  }
  product.skip.addEventListener("click", (event) => {
    event.preventDefault();
    const visible = [product.landing, product.signin, product.workspace].find((main) => !main.hidden);
    if (visible) { visible.tabIndex = -1; visible.focus({ preventScroll: true }); visible.scrollIntoView({ block: "start" }); }
  });
  $("recent-history-open")?.addEventListener("click", () => $("jump-history").click());
  showWorkspacePanel("case");
  window.addEventListener("hashchange", route);
  route();
})();
