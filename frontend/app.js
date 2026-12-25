(() => {
  "use strict";

  const $ = (id) => document.getElementById(id);
  const state = {
    cases: [], selected: null, mode: "fixture", ttsModel: "flash", liveAvailable: false, proAvailable: false,
    loading: true, busy: false, casesError: "", runError: "", runs: new Map(),
  };
  const isPreview = window.__SVARATRACE_PREVIEW__ === true;
  const session = { required: null, authenticated: false, checking: null, signing: false };
  let routeVersion = 0;
  let workspaceVersion = 0;
  let workspaceLoaded = false;
  let workspaceLoading = null;
  const product = {
    landing: $("landing"), signin: $("signin"), workspace: $("workbench"),
    navHome: $("nav-home"), navWorkspace: $("nav-workspace"), signout: $("signout-button"),
    notice: $("global-notice"), previewNotice: $("preview-notice"), heroOpen: $("hero-open"),
    signinTitle: $("signin-title"), signinStatus: $("signin-status"), signinForm: $("signin-form"),
    signinError: $("signin-error"), password: $("workspace-password"), signinSubmit: $("signin-submit"),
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
    resultMode: $("result-mode"), resultModel: $("result-model"), resultTime: $("result-time"),
    wer: $("metric-wer"), entities: $("metric-entities"), latency: $("metric-latency"),
    audio: $("audio-player"), audioStatus: $("audio-status"), audioEmpty: $("audio-empty"),
    resultReference: $("result-reference"), resultTranscript: $("result-transcript"),
    entitySummary: $("entity-summary"), entityChecks: $("entity-checks"),
    notesSection: $("run-notes-section"), notes: $("run-notes"),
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

  function currentCase() { return state.cases.find((item) => item.id === state.selected) ?? null; }
  function synchronizeModel() {
    if (currentCase()?.pro_only === true) state.ttsModel = "pro";
    else if (!state.proAvailable) state.ttsModel = "flash";
  }
  function runKey(caseId, mode, model = state.ttsModel) { return JSON.stringify([caseId, mode, mode === "live" ? model : null]); }
  function currentRun() { return state.selected ? state.runs.get(runKey(state.selected, state.mode)) : undefined; }
  function liveModelAvailable() {
    return state.liveAvailable && (state.ttsModel !== "pro" || state.proAvailable)
      && (currentCase()?.pro_only !== true || state.ttsModel === "pro");
  }
  function filterCases() {
    const language = refs.filter.value;
    const search = refs.search.value.trim().toLocaleLowerCase();
    return state.cases.filter((item) => (!language || item.language === language) &&
      (!search || [item.id, item.language, item.text, ...item.entities].some(
        (value) => value.toLocaleLowerCase().includes(search))));
  }

  function renderQueue() {
    const visible = filterCases();
    const previousSelection = state.selected;
    if (!visible.some((item) => item.id === state.selected)) state.selected = visible[0]?.id ?? null;
    synchronizeModel();
    const focusedCase = document.activeElement?.dataset?.caseId;
    refs.count.textContent = state.loading ? "—" : String(state.cases.length);
    refs.queueStatus.textContent = state.loading ? "Loading test cases…" :
      state.casesError || (visible.length ? `${visible.length} of ${state.cases.length} cases` : "No matching cases");
    refs.retry.hidden = !state.casesError;
    const fragment = document.createDocumentFragment();
    for (const item of visible) {
      const li = element("li");
      const button = element("button", "case-button");
      button.type = "button";
      button.dataset.caseId = item.id;
      button.setAttribute("aria-current", item.id === state.selected ? "true" : "false");
      button.disabled = state.busy;
      button.append(
        element("span", "case-label", item.language), element("span", "case-key", item.id),
        element("span", "case-preview", item.text)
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
        state.runError = "";
        renderQueue(); renderCase(); renderResult(); renderControls();
      });
      li.append(button); fragment.append(li);
    }
    refs.caseList.replaceChildren(fragment);
    if (focusedCase && !state.busy) {
      Array.from(refs.caseList.querySelectorAll("button")).find((button) => button.dataset.caseId === focusedCase)?.focus();
    }
    if (previousSelection !== state.selected) state.runError = "";
  }

  function renderCase() {
    const item = currentCase();
    refs.heading.textContent = state.loading ? "Loading test suite…" : item ? "Evaluate speech" : "No case selected";
    refs.language.textContent = item ? item.language : "";
    refs.caseId.hidden = !item;
    refs.caseId.textContent = item?.id ?? "";
    refs.text.textContent = item?.text ?? "Select a test case from the queue to begin.";
    refs.text.dir = "auto";
    refs.caseModelNote.hidden = item?.pro_only !== true;
    refs.caseModelNote.textContent = item?.pro_only === true ? "Pro-only prompt. Expressive instructions are sent to synthesis, not included in the spoken reference." : "";
    const spoken = typeof item?.reference === "string" && item.reference !== item.text ? item.reference : "";
    refs.caseReferencePanel.hidden = !spoken;
    refs.caseSpokenReference.textContent = spoken;
    const affect = typeof item?.expected_affect === "string" ? item.expected_affect.trim() : "";
    refs.caseAffect.hidden = !affect;
    refs.caseAffect.textContent = affect ? "Expected affect (human review): " + affect : "";
    refs.targets.hidden = !item?.entities.length;
    refs.targetList.replaceChildren(...(item?.entities ?? []).map((entity) => element("li", "", entity)));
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
      : state.ttsModel === "pro" ? "Pro beta enabled in this workspace."
      : "Flash is the baseline model.";
    refs.run.disabled = state.loading || state.busy || !currentCase() || (state.mode === "live" && !liveModelAvailable());
    refs.runLabel.textContent = state.busy ? "Evaluating…" : "Run evaluation";
    refs.runIcon.textContent = state.busy ? "…" : "▶";
    refs.modeNote.textContent = state.mode === "live" ? (liveModelAvailable() ? "Uses configured Sarvam API credits" : "Selected model is unavailable; use a fixture or another case.") : "Synthetic fixture · no API credits used";
    refs.runError.hidden = !state.runError;
    refs.runError.textContent = state.runError;
    refs.export.disabled = state.busy || !currentRun();
  }

  function renderConnection(status, content) {
    refs.connection.dataset.state = isPreview ? "fixture" : status;
    refs.connectionText.textContent = isPreview ? "Offline fixture preview" : content;
  }

  function showState(title, copy) {
    refs.result.hidden = true;
    refs.resultState.hidden = false;
    refs.resultStateTitle.textContent = title;
    refs.resultStateCopy.textContent = copy;
    clearAudio();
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
    const stored = currentRun();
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
    refs.resultTime.textContent = "· " + new Date(stored.timestamp).toLocaleTimeString([], {hour: "2-digit", minute: "2-digit"});
    refs.wer.textContent = data.wer != null ? `${(data.wer * 100).toFixed(1)}%` : "—";
    const matched = data.entity_checks.filter((item) => item.matched).length;
    refs.entities.textContent = data.entity_checks.length ? `${matched}/${data.entity_checks.length}` : "—";
    refs.latency.textContent = data.latency_ms != null ? (data.latency_ms < 1000
      ? `${Math.round(data.latency_ms)} ms` : `${(data.latency_ms / 1000).toFixed(2)} s`) : "—";
    renderAudio(data.audio_url, data.mode);
    renderDiff(data.reference, data.transcript);
    refs.entitySummary.textContent = data.entity_checks.length
      ? `${matched} matched · ${data.entity_checks.length - matched} missing` : "Not evaluated";
    refs.entityChecks.replaceChildren(...(data.entity_checks.length
      ? data.entity_checks.map((check) => {
          const li = element("li");
          li.append(element("span", "", check.entity), element("span", check.matched ? "entity-pass" : "entity-fail", check.matched ? "✓ Matched" : "× Missing"));
          return li;
        })
      : [element("li", "", "This case has no critical entities.")]));
    const notes = Array.isArray(data.notes) ? data.notes.filter((note) => typeof note === "string")
      : typeof data.notes === "string" ? [data.notes] : [];
    if (Array.isArray(data.warnings)) notes.push(...data.warnings.filter((value) => typeof value === "string").map((value) => "Warning: " + value));
    refs.notesSection.hidden = !notes.length;
    refs.notes.replaceChildren(...notes.map((note) => element("li", "", note)));
  }

  function renderAudio(audioUrl, mode) {
    clearAudio();
    refs.audioStatus.textContent = mode === "fixture" ? "Fixture evidence" : "Live artifact";
    refs.audioEmpty.hidden = false;
    refs.audioEmpty.textContent = mode === "fixture"
      ? "This fixture has no generated audio. No synthesis call was made."
      : "No audio artifact returned.";
    if (typeof audioUrl !== "string" || !audioUrl.trim()) return;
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

  async function refresh() {
    const version = workspaceVersion;
    state.loading = true;
    state.casesError = "";
    renderQueue(); renderCase(); renderControls();
    const [caseResponse, healthResponse] = await Promise.allSettled([
      api("/api/cases").then(normalizeCases), api("/api/health"),
    ]);
    if (version !== workspaceVersion) return;
    state.liveAvailable = !isPreview && healthResponse.status === "fulfilled" && healthResponse.value?.live_available === true;
    state.proAvailable = state.liveAvailable && healthResponse.value?.pro_available === true;
    renderConnection(state.liveAvailable ? "live" : healthResponse.status === "fulfilled" ? "fixture" : "offline",
      state.liveAvailable ? "Live API configured" : healthResponse.status === "fulfilled"
        ? "Fixture mode available" : "Server health unavailable");
    if (caseResponse.status === "fulfilled") {
      state.cases = caseResponse.value;
      const oldLanguage = refs.filter.value;
      const languages = [...new Set(state.cases.map((item) => item.language))].sort((a, b) => a.localeCompare(b));
      const all = element("option", "", "All languages");
      all.value = "";
      const options = languages.map((language) => {const option = element("option", "", language); option.value = language; return option;});
      refs.filter.replaceChildren(all, ...options);
      refs.filter.value = languages.includes(oldLanguage) ? oldLanguage : "";
    } else {
      state.cases = [];
      state.casesError = caseResponse.reason.message || "Could not load cases.";
    }
    state.loading = false;
    renderQueue(); renderCase(); renderResult(); renderControls();
  }

  async function runEvaluation() {
    const item = currentCase();
    synchronizeModel();
    if (!item || state.busy || state.loading || (state.mode === "live" && !liveModelAvailable())) return;
    const mode = state.mode;
    const model = state.ttsModel;
    const version = workspaceVersion;
    state.busy = true;
    state.runError = "";
    renderQueue(); renderControls(); renderResult();
    try {
      const data = await api("/api/runs", {
        method: "POST", headers: {"Content-Type": "application/json"},
        body: JSON.stringify({case_id: item.id, mode, ...(mode === "live" ? {tts_model: model} : {})}),
      }, mode === "live" ? 240000 : 15000);
      if (version !== workspaceVersion) return;
      const validated = validateRun(data, item.id, mode, model);
      state.runs.set(runKey(item.id, mode, model), {data: validated, timestamp: new Date().toISOString()});
    } catch (err) {
      if (version !== workspaceVersion) return;
      if (session.required && err.status === 401) { expireSession(); return; }
      state.runError = mode === "live" && err.timedOut
        ? "The live run timed out in this workbench. The provider may still complete the request and consume credits; check the server before retrying."
        : err.message || "Evaluation failed. No new result was recorded.";
    } finally {
      if (version === workspaceVersion) {
        state.busy = false;
        renderQueue(); renderControls(); renderResult();
      }
    }
  }

  function exportReport() {
    const run = currentRun();
    if (!run || state.busy) return;
    const blob = new Blob([JSON.stringify({
      ...run.data, recorded_at: run.timestamp,
      evidence_type: run.data.mode === "fixture" ? "synthetic fixture; not an actual model result" : "live API response",
      note: "Audio URL refers to a server artifact; availability depends on the originating workbench.",
    }, null, 2)], {type: "application/json"});
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = `svaratrace-${String(run.data.case_id).replace(/[^a-zA-Z0-9_-]/g, "_")}-${run.data.mode}${run.data.mode === "live" ? "-" + run.data.tts_model : ""}.json`;
    document.body.append(link);
    link.click(); link.remove();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  }

  refs.filter.addEventListener("change", () => { renderQueue(); renderCase(); renderResult(); renderControls(); });
  refs.search.addEventListener("input", () => { renderQueue(); renderCase(); renderResult(); renderControls(); });
  refs.retry.addEventListener("click", refresh);
  refs.modeSwitch.addEventListener("change", (evt) => {
    if (evt.target.name !== "mode" || state.busy) return;
    state.mode = evt.target.value;
    synchronizeModel();
    state.runError = "";
    renderResult(); renderControls();
  });
  refs.modelSelect.addEventListener("change", (evt) => {
    if (state.busy || state.mode !== "live" || currentCase()?.pro_only === true) return;
    const model = evt.target.value;
    if (model !== "flash" && (model !== "pro" || !state.proAvailable)) return;
    state.ttsModel = model;
    state.runError = "";
    renderResult(); renderControls();
  });
  refs.run.addEventListener("click", runEvaluation);
  refs.export.addEventListener("click", exportReport);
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
    state.mode = "fixture";
    state.ttsModel = "flash";
    state.liveAvailable = false;
    state.proAvailable = false;
    state.loading = true;
    state.busy = false;
    state.casesError = "";
    state.runError = "";
    state.runs.clear();
    refs.search.value = "";
    const all = element("option", "", "All languages");
    all.value = "";
    refs.filter.replaceChildren(all);
    refs.modeSwitch.querySelector('input[value="fixture"]').checked = true;
    clearAudio();
    renderQueue(); renderCase(); renderResult(); renderControls();
  }

  function setNotice(message) {
    product.notice.textContent = message;
    product.notice.hidden = !message;
  }

  function showView(view) {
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
  }

  function signinMessage(text = "") {
    product.signinError.textContent = text;
    product.signinError.hidden = !text;
  }

  function renderSignin({ checking = false, unavailable = false, preview = false } = {}) {
    product.previewContinue.hidden = !preview;
    if (preview) {
      product.signinTitle.textContent = "Sign in to the workbench";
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
      product.signinTitle.textContent = "Sign in to the workbench";
      product.signinStatus.textContent = "This workspace is protected by an operator-configured password.";
      product.signinForm.hidden = false;
      product.retry.hidden = true;
    }
    product.signinSubmit.disabled = session.signing || preview;
    product.password.disabled = session.signing || preview;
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

  async function route() {
    const version = ++routeVersion;
    const hash = location.hash || "#home";
    if (!["#signin", "#workspace"].includes(hash)) {
      showView("home");
      if (hash === "#how-it-works") $("how-it-works").scrollIntoView({ block: "start" });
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
        : "Sign-in could not be verified. Check the server and retry.");
    } finally {
      session.signing = false;
      renderSignin();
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

  product.previewNotice.hidden = !isPreview;
  if (isPreview) product.heroOpen.firstChild.textContent = "Open fixture preview ";
  product.signinForm.addEventListener("submit", signIn);
  product.signout.addEventListener("click", signOut);
  product.retry.addEventListener("click", route);
  product.skip.addEventListener("click", (event) => {
    event.preventDefault();
    const visible = [product.landing, product.signin, product.workspace].find((main) => !main.hidden);
    if (visible) { visible.tabIndex = -1; visible.focus({ preventScroll: true }); visible.scrollIntoView({ block: "start" }); }
  });
  window.addEventListener("hashchange", route);
  route();
})();
