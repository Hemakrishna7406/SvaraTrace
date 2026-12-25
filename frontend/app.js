(() => {
  "use strict";

  const $ = (id) => document.getElementById(id);
  const state = {
    cases: [], selected: null, mode: "fixture", liveAvailable: false,
    loading: true, busy: false, casesError: "", runError: "", runs: new Map(),
  };
  const refs = {
    connection: $("connection"), connectionText: $("connection-text"), count: $("queue-count"),
    filter: $("language-filter"), search: $("case-search"), queueStatus: $("queue-status"),
    caseList: $("case-list"), retry: $("retry-cases"), heading: $("case-heading"),
    language: $("case-language"), caseId: $("case-id"), text: $("case-text"),
    targets: $("case-targets"), targetList: $("target-list"), modeSwitch: $("mode-switch"),
    live: $("live-mode"), modeNote: $("mode-note"), run: $("run-button"),
    runLabel: $("run-label"), runIcon: $("run-icon"), runError: $("run-error"),
    announcement: $("run-announcement"), resultState: $("result-state"), resultStateTitle: $("result-state-title"),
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
        ...options, signal: controller.signal,
        headers: { Accept: "application/json", ...options.headers },
      });
      let data;
      try { data = await response.json(); }
      catch {
        if (!response.ok) throw new Error(`Request failed (HTTP ${response.status}).`);
        throw new Error("The server returned an invalid JSON response.");
      }
      if (!response.ok) throw new Error(messageFor(data, response.status));
      return data;
    } catch (err) {
      if (controller.signal.aborted) {
        throw new Error("The server did not respond in time. Check its status before retrying.");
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

  function validateRun(data, caseId, mode) {
    if (!data || data.case_id !== caseId || data.mode !== mode ||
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
  function languageTag(language) { return ({Tamil:"ta", Hindi:"hi", English:"en"})[language] ?? ""; }
  function runKey(caseId, mode) { return JSON.stringify([caseId, mode]); }
  function currentRun() { return state.selected ? state.runs.get(runKey(state.selected, state.mode)) : undefined; }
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
      button.lastElementChild.lang = languageTag(item.language);
      const hasFixture = state.runs.has(runKey(item.id, "fixture"));
      const hasLive = state.runs.has(runKey(item.id, "live"));
      if (hasFixture || hasLive) {
        button.append(element("span", "case-complete", hasFixture && hasLive
          ? "Fixture and live evaluated" : hasLive ? "Live evaluated" : "Fixture evaluated"));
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
    refs.heading.textContent = state.loading ? "Loading test suite…" : item ? `${item.language} case` : "No case selected";
    refs.language.textContent = item ? (item.entities.length ? `${item.entities.length} critical ${item.entities.length === 1 ? "entity" : "entities"} defined` : "No critical entities defined") : "";
    refs.caseId.hidden = !item;
    refs.caseId.textContent = item?.id ?? "";
    refs.text.textContent = item?.text ?? "Select a test case from the queue to begin.";
    refs.text.dir = "auto";
    refs.text.lang = languageTag(item?.language);
    refs.targets.hidden = !item?.entities.length;
    refs.targetList.replaceChildren(...(item?.entities ?? []).map((entity) => element("li", "", entity)));
  }

  function renderControls() {
    refs.filter.disabled = state.loading || state.busy || !state.cases.length;
    refs.search.disabled = refs.filter.disabled;
    refs.modeSwitch.disabled = state.busy;
    refs.live.disabled = !state.liveAvailable;
    refs.live.title = state.liveAvailable ? "" : "Live API is not configured on this server.";
    refs.run.disabled = state.loading || state.busy || !currentCase() || (state.mode === "live" && !state.liveAvailable);
    refs.runLabel.textContent = state.busy ? "Evaluating…" : "Run evaluation";
    refs.runIcon.textContent = state.busy ? "…" : "→";
    refs.modeNote.textContent = state.mode === "live" ? "Uses configured Sarvam API credits" : "Synthetic fixture · no API credits used";
    refs.runError.hidden = !state.runError;
    refs.runError.textContent = state.runError;
    refs.export.disabled = state.busy || !currentRun();
  }

  function renderConnection(status, content) {
    refs.connection.dataset.state = status;
    refs.connectionText.textContent = content;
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
      showState("No run yet", "Run a selected case to inspect transcript and entity accuracy.");
      return;
    }
    const data = stored.data;
    refs.result.hidden = false;
    refs.resultState.hidden = true;
    refs.resultMode.dataset.mode = data.mode;
    refs.resultMode.textContent = data.mode === "fixture" ? "Synthetic fixture" : "Live API";
    refs.resultModel.textContent = data.model;
    refs.resultTime.textContent = "· " + new Date(stored.timestamp).toLocaleTimeString([], {hour: "2-digit", minute: "2-digit"});
    refs.wer.textContent = data.wer != null ? `${(data.wer * 100).toFixed(1)}%` : "—";
    const matched = data.entity_checks.filter((item) => item.matched).length;
    refs.entities.textContent = data.entity_checks.length ? `${matched}/${data.entity_checks.length}` : "—";
    refs.latency.textContent = data.latency_ms != null ? (data.latency_ms < 1000
      ? `${Math.round(data.latency_ms)} ms` : `${(data.latency_ms / 1000).toFixed(2)} s`) : "—";
    renderAudio(data.audio_url, data.mode);
    refs.resultReference.lang = languageTag(currentCase()?.language);
    refs.resultTranscript.lang = languageTag(currentCase()?.language);
    renderDiff(data.reference, data.transcript);
    refs.entitySummary.textContent = data.entity_checks.length
      ? `${matched} passed · ${data.entity_checks.length - matched} failed` : "Not evaluated";
    refs.entityChecks.replaceChildren(...(data.entity_checks.length
      ? data.entity_checks.map((check) => {
          const li = element("li");
          li.append(element("span", "", check.entity), element("span", check.matched ? "entity-pass" : "entity-fail", check.matched ? "✓ Pass: matched" : "× Fail: missing"));
          return li;
        })
      : [element("li", "", "This case has no critical entities.")]));
    const notes = Array.isArray(data.notes) ? data.notes.filter((note) => typeof note === "string")
      : typeof data.notes === "string" ? [data.notes] : [];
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
    state.loading = true;
    state.casesError = "";
    renderQueue(); renderCase(); renderControls();
    const [caseResponse, healthResponse] = await Promise.allSettled([
      api("/api/cases").then(normalizeCases), api("/api/health"),
    ]);
    state.liveAvailable = healthResponse.status === "fulfilled" && healthResponse.value?.live_available === true;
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
    if (!item || state.busy || state.loading || (state.mode === "live" && !state.liveAvailable)) return;
    const mode = state.mode;
    state.busy = true;
    state.runError = "";
    refs.announcement.textContent = `Running ${mode} evaluation for ${item.id}.`;
    renderQueue(); renderControls(); renderResult();
    try {
      const data = await api("/api/runs", {
        method: "POST", headers: {"Content-Type": "application/json"},
        body: JSON.stringify({case_id: item.id, mode}),
      }, 120000);
      const validated = validateRun(data, item.id, mode);
      state.runs.set(runKey(item.id, mode), {data: validated, timestamp: new Date().toISOString()});
      refs.announcement.textContent = `${mode === "fixture" ? "Fixture" : "Live"} evaluation completed for ${item.id}. Run evidence is available.`;
    } catch (err) {
      state.runError = err.message || "Evaluation failed. No new result was recorded.";
      refs.announcement.textContent = `Evaluation failed for ${item.id}.`;
    } finally {
      state.busy = false;
      renderQueue(); renderControls(); renderResult();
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
    link.download = `svaratrace-${String(run.data.case_id).replace(/[^a-zA-Z0-9_-]/g, "_")}-${run.data.mode}.json`;
    document.body.append(link);
    link.click(); link.remove();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  }

  refs.filter.addEventListener("change", () => { renderQueue(); renderCase(); renderResult(); renderControls(); });
  refs.search.addEventListener("input", () => { renderQueue(); renderCase(); renderResult(); renderControls(); });
  refs.caseList.addEventListener("keydown", (event) => {
    if (state.busy || !["ArrowUp", "ArrowDown", "Home", "End"].includes(event.key)) return;
    const buttons = [...refs.caseList.querySelectorAll("button")];
    const index = buttons.indexOf(document.activeElement);
    if (index < 0 || !buttons.length) return;
    const next = event.key === "Home" ? 0 : event.key === "End" ? buttons.length - 1
      : Math.max(0, Math.min(buttons.length - 1, index + (event.key === "ArrowUp" ? -1 : 1)));
    event.preventDefault();
    buttons[next].focus();
  });
  refs.retry.addEventListener("click", refresh);
  refs.modeSwitch.addEventListener("change", (evt) => {
    if (evt.target.name !== "mode" || state.busy) return;
    state.mode = evt.target.value;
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
  refresh();
})();
