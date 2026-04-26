(() => {
  const CONFIG = {
    sessionId: "__SESSION_ID__",
    nodeUrl: "__NODE_URL__",
    studentName: "__STUDENT_NAME__",
    subject: "__SUBJECT__",
    parentEmail: "__PARENT_EMAIL__",
    idleThresholdMs: 30000,
    heartbeatMs: 2000,
    tickMs: 1000,
    focusPollMs: 1000,
  };

  const state = {
    activeTime: 0,
    totalTime: 0,
    violations: 0,
    isIdle: false,
    isVisible: !document.hidden,
    lastActivityAt: Date.now(),
    lastTickAt: Date.now(),
    running: true,
    lastPopupAt: 0,
    lastVisibilityKey: "visible",
    lastViolationAt: 0,
  };

  const rootWindow = (() => {
    try {
      if (window.parent && window.parent !== window) return window.parent;
    } catch (_error) {}
    return window;
  })();

  const rootDocument = (() => {
    try {
      if (rootWindow.document) return rootWindow.document;
    } catch (_error) {}
    return document;
  })();

  const api = (path, payload = null, method = payload ? "POST" : "GET") => {
    const options = {
      method,
      headers: payload ? { "Content-Type": "application/json" } : {},
      mode: "cors",
    };
    if (payload) options.body = JSON.stringify(payload);
    const url = `${CONFIG.nodeUrl}${path}`;
    return fetch(url, options).then((response) => response.json());
  };

  const isPageHidden = () => {
    try {
      return Boolean(document.hidden || rootDocument.hidden);
    } catch (_error) {
      return Boolean(document.hidden);
    }
  };

  const syncFromServer = async () => {
    try {
      const data = await api(`/monitor-state?session_id=${encodeURIComponent(CONFIG.sessionId)}`);
      if (data && data.success && data.state) {
        state.activeTime = Number(data.state.active_time || 0);
        state.totalTime = Number(data.state.total_time || 0);
        state.violations = Number(data.state.violations || 0);
        state.isIdle = Boolean(data.state.is_idle || false);
        if (data.state.last_activity_at) {
          state.lastActivityAt = new Date(data.state.last_activity_at).getTime() || Date.now();
        }
      }
    } catch (error) {
      console.warn("MentorixAI monitor sync failed", error);
    }
  };

  const pushState = async (eventType = "heartbeat") => {
    if (!CONFIG.sessionId) return;
    try {
      await api("/monitor-event", {
        session_id: CONFIG.sessionId,
        event_type: eventType,
        active_time: Math.round(state.activeTime),
        total_time: Math.round(state.totalTime),
        violations: state.violations,
        is_idle: state.isIdle,
        last_activity_at: new Date(state.lastActivityAt).toISOString(),
        visibility_state: isPageHidden() ? "hidden" : "visible",
        student_name: CONFIG.studentName,
        subject: CONFIG.subject,
        parent_email: CONFIG.parentEmail,
      });
    } catch (error) {
      console.warn("MentorixAI monitor push failed", error);
    }
  };

  const registerActivity = () => {
    state.lastActivityAt = Date.now();
    if (state.isIdle) {
      state.isIdle = false;
      console.log("MentorixAI tracker: activity resumed");
    }
  };

  const markViolation = (reason) => {
    const now = Date.now();
    if (now - state.lastViolationAt < 1200) return;
    state.lastViolationAt = now;
    state.violations += 1;
    console.warn(`Do not switch tabs (${reason})`);
    console.log("Tab switched detected");

    api("/tab-switch", {
      session_id: CONFIG.sessionId,
      reason,
      student_name: CONFIG.studentName,
      subject: CONFIG.subject,
      parent_email: CONFIG.parentEmail,
    }, "POST").catch(() => {});

    if (now - state.lastPopupAt > 3000) {
      state.lastPopupAt = now;
      window.alert("⚠️ Do not switch tabs during study session");
    }
    pushState(reason);
  };

  const markVisibilityHidden = (reason = "tab_switch_visibility") => {
    state.isVisible = false;
    markViolation(reason);
  };

  const markVisibilityVisible = () => {
    state.isVisible = true;
    registerActivity();
    pushState("visibility_visible");
  };

  const activityEvents = ["mousemove", "mousedown", "click", "scroll", "keydown", "touchstart"];
  const attachActivity = (target, sourceLabel) => {
    if (!target || !target.addEventListener) return;
    activityEvents.forEach((eventName) => {
      try {
        target.addEventListener(
          eventName,
          () => {
            registerActivity();
            pushState(`${sourceLabel}_${eventName}`);
          },
          { passive: true }
        );
      } catch (_error) {
        // Ignore listener attachment failures for cross-origin/sandboxed contexts.
      }
    });
  };

  attachActivity(window, "iframe");
  attachActivity(document, "iframe_doc");
  try {
    attachActivity(rootWindow, "parent");
    attachActivity(rootDocument, "parent_doc");
  } catch (_error) {}

  const handleVisibility = (source) => {
    const hidden = isPageHidden();
    if (hidden) {
      markVisibilityHidden(`tab_switch_${source}`);
    } else {
      markVisibilityVisible();
    }
    state.lastVisibilityKey = hidden ? `hidden:${source}` : `visible:${source}`;
  };

  document.addEventListener("visibilitychange", () => handleVisibility("iframe_doc"));
  try {
    rootDocument.addEventListener("visibilitychange", () => handleVisibility("parent_doc"));
  } catch (_error) {}

  window.addEventListener("focus", () => markVisibilityVisible());
  try {
    rootWindow.addEventListener("focus", () => markVisibilityVisible());
  } catch (_error) {}
  window.addEventListener("beforeunload", () => {
    state.running = false;
    pushState("beforeunload");
  });

  const pollFocusAndVisibility = () => {
    if (!state.running) return;
    const hidden = isPageHidden();

    if (hidden) {
      const key = "hidden_poll";
      if (state.lastVisibilityKey !== key) {
        state.lastVisibilityKey = key;
        markVisibilityHidden("tab_switch_poll");
      }
      state.isVisible = false;
    } else {
      if (state.lastVisibilityKey !== "visible_poll") {
        state.lastVisibilityKey = "visible_poll";
        markVisibilityVisible();
      }
      state.isVisible = true;
    }
  };

  const tick = async () => {
    if (!state.running) return;

    const now = Date.now();
    const delta = now - state.lastTickAt;
    state.lastTickAt = now;
    state.totalTime += delta / 1000;

    const idleFor = now - state.lastActivityAt;
    if (idleFor >= CONFIG.idleThresholdMs) {
      if (!state.isIdle) {
        state.isIdle = true;
        console.log("MentorixAI tracker: user is idle");
        pushState("idle_start");
      }
    }

    if (state.isVisible && !state.isIdle && !isPageHidden()) {
      state.activeTime += delta / 1000;
    }

    await pushState("heartbeat");
  };

  const renderStatus = () => {
    let badge = document.getElementById("mentorix-monitor-badge");
    if (!badge) {
      badge = document.createElement("div");
      badge.id = "mentorix-monitor-badge";
      badge.style.cssText = "display:none;";
      document.body.appendChild(badge);
    }
    badge.dataset.activeTime = Math.round(state.activeTime).toString();
    badge.dataset.totalTime = Math.round(state.totalTime).toString();
    badge.dataset.violations = state.violations.toString();
    badge.dataset.idle = state.isIdle ? "1" : "0";
  };

  const start = async () => {
    await syncFromServer();
    setInterval(tick, CONFIG.tickMs);
    setInterval(pollFocusAndVisibility, CONFIG.focusPollMs);
    setInterval(renderStatus, 500);
    pushState("start");
  };

  start();
})();
