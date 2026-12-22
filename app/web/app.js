(() => {
  "use strict";

  const PKT_JPEG = 0x03;

  const stage = document.getElementById("stage");
  const canvas = document.getElementById("screen");
  const ctx = canvas.getContext("2d", { alpha: false, desynchronized: true });

  const overlay = document.getElementById("overlay");
  const overlayTitle = document.getElementById("overlay-title");
  const overlaySubtitle = document.getElementById("overlay-subtitle");
  const btnRetry = document.getElementById("btn-retry");
  const spinner = document.getElementById("spinner");
  const pinForm = document.getElementById("pin-form");
  const pinInput = document.getElementById("pin-input");
  const pinSubmit = document.getElementById("pin-submit");
  const pinError = document.getElementById("pin-error");
  const btnPin = document.getElementById("btn-pin");

  const btnFullscreen = document.getElementById("btn-fullscreen");
  const btnZoomReset = document.getElementById("btn-zoom-reset");
  const btnTools = document.getElementById("btn-tools");
  const toolsMenu = document.getElementById("tools-menu");
  const inputHint = document.getElementById("input-hint");
  const displayHint = document.getElementById("display-hint");
  const displayModeGroup = document.getElementById("display-mode-group");
  const segInk = document.getElementById("seg-ink");
  const inkBar = document.getElementById("ink-bar");
  const inkPreview = document.getElementById("ink-preview");
  const inkCtx = inkPreview.getContext("2d");
  const pad = document.getElementById("pad");
  const padCanvas = document.getElementById("pad-canvas");
  const padCtx = padCanvas.getContext("2d");
  const padEraser = document.getElementById("pad-eraser");
  const padSend = document.getElementById("pad-send");
  const padSendLabel = document.getElementById("pad-send-label");
  const toast = document.getElementById("toast");
  const dock = document.getElementById("dock");
  const connStatus = document.getElementById("conn-status");
  const connLabel = document.getElementById("conn-label");
  const pinReveal = document.getElementById("pin-reveal");
  const fullscreenIcon = document.getElementById("fullscreen-icon");
  const wirelessPanel = document.getElementById("wireless-panel");
  const wirelessAddresses = document.getElementById("wireless-addresses");
  const wirelessPin = document.getElementById("wireless-pin");
  const btnGoWireless = document.getElementById("btn-go-wireless");

  let ws = null;
  let reconnectTimer = null;
  let reconnectAttempt = 0;
  let lastFrameAt = performance.now();
  let jpegDecoding = false;

  // Wi-Fi PIN doğrulama durumu
  const TOKEN_KEY = "ekranYansiticiToken";
  let streaming = false;      // init alındı, görüntü akıyor
  let tokenTried = false;     // bu bağlantıda kayıtlı jeton denendi mi
  let lockTimer = null;
  let wifiPin = null;         // yalnızca USB bağlantısında sunucu gönderir
  let connectionMode = null;  // "usb" | "wifi"
  // "Kablosuza geç" ile gelinirse PIN adres çubuğunun # kısmında taşınır (sunucuya gitmez)
  let pendingPin = null;
  {
    const m = location.hash.match(/(?:^#|&)pin=(\d+)/);
    if (m) {
      pendingPin = m[1];
      history.replaceState(null, "", location.pathname + location.search);
    }
  }
  let pinRevealTimer = null;

  // Araçlar: dokunma modu ("mouse" | "pen" | "ink") ve ekran modu ("extend" | "mirror")
  const INPUT_MODE_KEY = "ekranYansiticiInputMode";
  let inputMode = "mouse";
  let displayMode = "extend";
  let extendSupported = true;
  let inkSupported = true;
  let penSeen = false;        // kalem bir kez kullanıldıysa parmak çizmez (avuç içi koruması)

  let frameWidth = 1440;
  let frameHeight = 900;
  let baseCssW = 0;
  let baseCssH = 0;

  // İki parmak yakınlaştırma (pinch-to-zoom) ve kaydırma (pan) durumu
  let zoom = 1.0;
  let panX = 0;
  let panY = 0;
  const MIN_ZOOM = 1.0;
  const MAX_ZOOM = 4.0;

  async function requestWakeLock() {
    if ("wakeLock" in navigator) {
      try {
        await navigator.wakeLock.request("screen");
      } catch (_) {}
    }
  }
  document.addEventListener("visibilitychange", () => {
    if (document.visibilityState === "visible") requestWakeLock();
  });

  // ── Ekran Boyutlandırma & Yakınlaştırma ────────────────────────────────

  function clampPan() {
    if (zoom <= 1.001) {
      zoom = 1.0;
      panX = 0;
      panY = 0;
      return;
    }
    const vw = stage.clientWidth || window.innerWidth;
    const vh = stage.clientHeight || window.innerHeight;
    const scaledW = baseCssW * zoom;
    const scaledH = baseCssH * zoom;
    const maxPanX = Math.max(0, (scaledW - vw) / 2);
    const maxPanY = Math.max(0, (scaledH - vh) / 2);
    panX = Math.max(-maxPanX, Math.min(maxPanX, panX));
    panY = Math.max(-maxPanY, Math.min(maxPanY, panY));
  }

  function applyTransform() {
    clampPan();
    if (zoom <= 1.001) {
      canvas.style.transform = "";
      btnZoomReset.classList.add("hidden");
    } else {
      canvas.style.transform = `translate3d(${panX.toFixed(1)}px, ${panY.toFixed(1)}px, 0) scale(${zoom.toFixed(3)})`;
      btnZoomReset.textContent = `${Math.round(zoom * 100)}%`;
      btnZoomReset.classList.remove("hidden");
    }
  }

  function fitCanvasToViewport() {
    const vw = stage.clientWidth || window.innerWidth;
    const vh = stage.clientHeight || window.innerHeight;
    const aspect = frameWidth / frameHeight;
    const viewAspect = vw / vh;

    if (viewAspect > aspect) {
      baseCssH = vh;
      baseCssW = Math.round(vh * aspect);
    } else {
      baseCssW = vw;
      baseCssH = Math.round(vw / aspect);
    }
    canvas.style.width = `${baseCssW}px`;
    canvas.style.height = `${baseCssH}px`;
    applyTransform();
  }

  window.addEventListener("resize", fitCanvasToViewport);
  if (window.visualViewport) {
    window.visualViewport.addEventListener("resize", fitCanvasToViewport);
  }

  function ensureCanvasResolution(w, h) {
    if (w > 0 && h > 0 && (canvas.width !== w || canvas.height !== h)) {
      canvas.width = w;
      canvas.height = h;
      frameWidth = w;
      frameHeight = h;
      fitCanvasToViewport();
    }
  }

  // ── Görüntü Çözme ───────────────────────────────────────────────────────

  async function decodeJpegPacket(payload) {
    if (jpegDecoding) return;
    jpegDecoding = true;
    try {
      const blob = new Blob([payload], { type: "image/jpeg" });
      const bitmap = await createImageBitmap(blob);
      ensureCanvasResolution(bitmap.width, bitmap.height);
      ctx.drawImage(bitmap, 0, 0, canvas.width, canvas.height);
      bitmap.close();
      lastFrameAt = performance.now();
    } catch (_) {
    } finally {
      jpegDecoding = false;
    }
  }

  // ── WebSocket Bağlantısı ────────────────────────────────────────────────

  function sendJson(obj) {
    if (ws && ws.readyState === WebSocket.OPEN) {
      ws.send(JSON.stringify(obj));
    }
  }

  // localStorage gizli sekmede/kapalıyken hata fırlatabilir
  function getToken() {
    try { return localStorage.getItem(TOKEN_KEY); } catch (_) { return null; }
  }
  function setToken(t) {
    try { localStorage.setItem(TOKEN_KEY, t); } catch (_) {}
  }
  function removeToken() {
    try { localStorage.removeItem(TOKEN_KEY); } catch (_) {}
  }

  function hidePinForm() {
    clearInterval(lockTimer);
    pinForm.classList.add("hidden");
    spinner.classList.remove("hidden");
  }

  // PIN ekranını gösterir; lockedFor > 0 ise geri sayım boyunca girişi kilitler
  function showPinForm({ lockedFor = 0, attemptsLeft = null, wrong = false } = {}) {
    overlay.classList.remove("hidden");
    spinner.classList.add("hidden");
    btnRetry.classList.add("hidden");
    pinForm.classList.remove("hidden");
    overlayTitle.textContent = "PIN gerekli";
    overlaySubtitle.textContent =
      "Wi-Fi ile bağlanmak için bilgisayarın PIN'ini girin. PIN, USB ile bağlıyken kilit düğmesinde ya da sunucu logunda görünür.";

    clearInterval(lockTimer);
    if (lockedFor > 0) {
      let left = lockedFor;
      const tick = () => {
        if (left <= 0) {
          clearInterval(lockTimer);
          pinInput.disabled = false;
          pinSubmit.disabled = false;
          pinError.textContent = "";
          pinInput.focus();
          return;
        }
        pinError.textContent = `Çok fazla yanlış deneme. ${left} sn sonra tekrar deneyin.`;
        left--;
      };
      pinInput.disabled = true;
      pinSubmit.disabled = true;
      tick();
      lockTimer = setInterval(tick, 1000);
      return;
    }

    pinInput.disabled = false;
    pinSubmit.disabled = false;
    pinError.textContent = wrong
      ? `Yanlış PIN.${attemptsLeft != null ? ` Kalan deneme: ${attemptsLeft}` : ""}`
      : "";
    pinInput.focus();
  }

  function handleControlMessage(msg) {
    switch (msg.type) {
      case "auth_required": {
        const token = getToken();
        if (token && !tokenTried) {
          tokenTried = true;
          sendJson({ type: "auth", token });
        } else if (pendingPin) {
          sendJson({ type: "auth", pin: pendingPin });
          pendingPin = null;
        } else {
          showPinForm({ lockedFor: msg.locked_for || 0 });
        }
        break;
      }
      case "auth_failed":
        if (msg.via === "token") {
          removeToken();  // PIN değişmiş: eski jeton geçersiz
          showPinForm({ lockedFor: msg.locked_for || 0 });
        } else {
          showPinForm({ lockedFor: msg.locked_for || 0, attemptsLeft: msg.attempts_left, wrong: true });
        }
        break;
      case "auth_ok":
        setToken(msg.token);
        hidePinForm();
        overlayTitle.textContent = "Bilgisayara bağlanılıyor";
        overlaySubtitle.textContent = "Ekran akışı başlatılıyor";
        break;
      case "init":
        streaming = true;
        lastFrameAt = performance.now();
        hidePinForm();
        overlay.classList.add("hidden");
        requestWakeLock();
        sendJson({ type: "set_touch_enabled", enabled: true });
        wifiPin = msg.wifi_pin || null;
        btnPin.classList.toggle("hidden", !wifiPin);
        connectionMode = msg.connection_mode || null;
        setConnState("live");
        displayMode = msg.display_mode || "extend";
        extendSupported = msg.extend_supported !== false;
        inkSupported = msg.ink_supported !== false;
        if (!inkSupported && inputMode === "ink") setInputMode("mouse");
        updateToolsMenu();
        break;
      case "display_mode":
        displayMode = msg.mode;
        updateToolsMenu();
        break;
      case "wireless_info":
        renderWireless(msg);
        break;
      case "drawing_saved":
        padSend.disabled = false;
        padSendLabel.textContent = "Bilgisayara gönder";
        showToast(msg.ok
          ? (msg.clipboard ? "Gönderildi: panoya kopyalandı ve Resimler'e kaydedildi" : `Kaydedildi: ${msg.path}`)
          : `Gönderilemedi: ${msg.error || "bilinmeyen hata"}`);
        break;
    }
  }

  pinForm.addEventListener("submit", (e) => {
    e.preventDefault();
    const pin = pinInput.value.trim();
    if (!pin) return;
    pinInput.value = "";
    pinError.textContent = "";
    sendJson({ type: "auth", pin });
  });

  btnPin.addEventListener("click", () => {
    if (!wifiPin) return;
    clearTimeout(pinRevealTimer);
    pinReveal.textContent = `PIN ${wifiPin}`;
    pinReveal.classList.remove("hidden");
    btnPin.setAttribute("aria-pressed", "true");
    pinRevealTimer = setTimeout(() => {
      pinReveal.classList.add("hidden");
      btnPin.setAttribute("aria-pressed", "false");
    }, 10000);
  });

  // Dock'taki bağlantı noktası: canlı (yeşil), bağlanıyor (gri), kesildi (kırmızı)
  function setConnState(state) {
    connStatus.dataset.state = state;
    const via = connectionMode === "usb" ? "USB" : connectionMode === "wifi" ? "Wi-Fi" : "";
    connLabel.textContent = state === "down" ? "Kesildi" : via || "—";
    connStatus.title = state === "live" ? `${via} ile bağlı` : state === "down" ? "Bağlantı kesildi" : "Bağlanılıyor";
  }

  function connect() {
    clearTimeout(reconnectTimer);
    if (ws) {
      try { ws.close(); } catch (_) {}
      ws = null;
    }

    const proto = location.protocol === "https:" ? "wss:" : "ws:";
    const wsUrl = `${proto}//${location.host}/ws`;

    overlayTitle.textContent = reconnectAttempt > 0
      ? `Yeniden bağlanılıyor · ${reconnectAttempt}. deneme`
      : "Bilgisayara bağlanılıyor";
    setConnState("connecting");
    overlaySubtitle.textContent = "Ekran akışı başlatılıyor";
    overlay.classList.remove("hidden");
    btnRetry.classList.add("hidden");

    ws = new WebSocket(wsUrl);
    ws.binaryType = "arraybuffer";

    ws.onopen = () => {
      reconnectAttempt = 0;
      lastFrameAt = performance.now();
      // Katman, sunucu "init" (veya PIN isteği) gönderene kadar açık kalır
      // Ekran boyutu (CSS piksel): genişlet modunda sanal ek ekran bu çözünürlükte açılır
      sendJson({
        type: "hello", protocol: 2, codec: "jpeg",
        screen_w: Math.round(screen.width), screen_h: Math.round(screen.height),
      });
    };

    ws.onmessage = (ev) => {
      if (typeof ev.data === "string") {
        try { handleControlMessage(JSON.parse(ev.data)); } catch (_) {}
        return;
      }
      const buf = new Uint8Array(ev.data);
      if (buf.length < 2) return;
      if (buf[0] === PKT_JPEG) {
        decodeJpegPacket(buf.subarray(1));
      }
    };

    ws.onerror = () => {};
    ws.onclose = () => {
      streaming = false;
      tokenTried = false;
      hidePinForm();
      reconnectAttempt++;
      const delay = Math.min(5000, 1000 * Math.min(reconnectAttempt, 4));
      overlay.classList.remove("hidden");
      overlayTitle.textContent = "Bağlantı kesildi";
      overlaySubtitle.textContent = `${Math.round(delay / 1000)} sn sonra yeniden denenecek`;
      setConnState("down");
      btnRetry.classList.remove("hidden");
      clearTimeout(reconnectTimer);
      reconnectTimer = setTimeout(connect, delay);
    };
  }

  // Anti-donma bekçisi (yalnızca aktif sekmede)
  setInterval(() => {
    if (
      document.visibilityState === "visible" &&
      streaming &&
      ws &&
      ws.readyState === WebSocket.OPEN &&
      performance.now() - lastFrameAt > 6000
    ) {
      lastFrameAt = performance.now();
      try { ws.close(); } catch (_) {}
    }
  }, 2000);

  // ── Dokunmatik Kontrol + İki Parmak Yakınlaştırma / Uzaklaştırma ───────

  const pointers = new Map();
  let startPos = null;
  let isDragging = false;
  let isMouseDown = false;
  let longPressTimer = null;
  let lastTapTime = 0;

  // Pinch-zoom & pan state
  let isPinching = false;
  let pinchStartDist = 0;
  let pinchStartZoom = 1.0;
  let pinchStartMid = null;
  let pinchStartPanX = 0;
  let pinchStartPanY = 0;

  function toNormalized(clientX, clientY) {
    // getBoundingClientRect() aktif zoom/pan dönüşümünü otomatik içerir!
    const rect = canvas.getBoundingClientRect();
    if (rect.width <= 0 || rect.height <= 0) return null;
    const nx = (clientX - rect.left) / rect.width;
    const ny = (clientY - rect.top) / rect.height;
    if (nx < -0.02 || nx > 1.02 || ny < -0.02 || ny > 1.02) return null;
    return {
      x: Math.max(0, Math.min(1, nx)),
      y: Math.max(0, Math.min(1, ny)),
    };
  }

  function getTwoPointerMetrics() {
    const pts = Array.from(pointers.values());
    const dx = pts[1].x - pts[0].x;
    const dy = pts[1].y - pts[0].y;
    return {
      dist: Math.hypot(dx, dy),
      midX: (pts[0].x + pts[1].x) / 2,
      midY: (pts[0].y + pts[1].y) / 2,
    };
  }

  stage.addEventListener("pointerdown", (e) => {
    if (e.target.closest(".controls") || e.target.closest(".overlay")) return;
    closeToolsMenu();
    // Kalem / ekrana çizim: tek işaretçi çizer, diğerleri yok sayılır
    if (drawPointerId === null && pointers.size === 0 && isDrawPointer(e)) {
      stage.setPointerCapture(e.pointerId);
      startDraw(e);
      return;
    }
    if (drawPointerId !== null) return;
    // Çizim modlarında kalem kullanılıyorsa parmak yalnızca iki parmakla yakınlaştırır
    const navOnly = inputMode !== "mouse" && e.pointerType === "touch";
    stage.setPointerCapture(e.pointerId);
    pointers.set(e.pointerId, { x: e.clientX, y: e.clientY });

    // 2 parmak: Yakınlaştırma / uzaklaştırma (pinch-zoom) ve pan başlat
    if (pointers.size === 2) {
      clearTimeout(longPressTimer);
      longPressTimer = null;
      if (isMouseDown) {
        sendJson({ type: "mouse_up", button: "left" });
        isMouseDown = false;
      }
      isDragging = false;
      startPos = null;
      isPinching = true;

      const m = getTwoPointerMetrics();
      pinchStartDist = Math.max(10, m.dist);
      pinchStartZoom = zoom;
      pinchStartMid = { x: m.midX, y: m.midY };
      pinchStartPanX = panX;
      pinchStartPanY = panY;
      return;
    }

    if (pointers.size > 2 || navOnly) return;

    isPinching = false;
    startPos = { x: e.clientX, y: e.clientY };
    isDragging = false;
    isMouseDown = false;

    const norm = toNormalized(e.clientX, e.clientY);
    if (norm) {
      longPressTimer = setTimeout(() => {
        sendJson({ type: "click", button: "right", x: norm.x, y: norm.y });
        if (navigator.vibrate) navigator.vibrate(25);
        longPressTimer = null;
      }, 450);
    }
  });

  stage.addEventListener("pointermove", (e) => {
    if (e.pointerId === drawPointerId) {
      moveDraw(e);
      return;
    }
    if (e.pointerType === "pen" && drawPointerId === null && !pointers.has(e.pointerId)) {
      penHover(e);
      return;
    }
    if (!pointers.has(e.pointerId)) return;
    pointers.set(e.pointerId, { x: e.clientX, y: e.clientY });

    // İki parmakla yakınlaştırma / uzaklaştırma + kaydırma
    if (pointers.size >= 2 && isPinching && pinchStartMid) {
      const m = getTwoPointerMetrics();
      const ratio = m.dist / pinchStartDist;
      const newZoom = Math.max(MIN_ZOOM, Math.min(MAX_ZOOM, pinchStartZoom * ratio));

      // Parmağın orta noktasına göre doğal yakınlaştırma
      const vw = stage.clientWidth || window.innerWidth;
      const vh = stage.clientHeight || window.innerHeight;
      const cx = vw / 2;
      const cy = vh / 2;
      const scaleChange = newZoom / pinchStartZoom;

      zoom = newZoom;
      panX = (m.midX - cx) - ((pinchStartMid.x - cx - pinchStartPanX) * scaleChange);
      panY = (m.midY - cy) - ((pinchStartMid.y - cy - pinchStartPanY) * scaleChange);
      applyTransform();
      return;
    }

    if (isPinching || !startPos) return;

    // Tek parmak: bilgisayarda sürükle-bırak
    const totalMove = Math.hypot(e.clientX - startPos.x, e.clientY - startPos.y);
    if (totalMove > 7) {
      if (!isDragging) {
        clearTimeout(longPressTimer);
        longPressTimer = null;
        isDragging = true;
        const normStart = toNormalized(startPos.x, startPos.y);
        if (normStart) {
          sendJson({ type: "mouse_down", button: "left", x: normStart.x, y: normStart.y });
          isMouseDown = true;
        }
      }
      const norm = toNormalized(e.clientX, e.clientY);
      if (norm) sendJson({ type: "mouse_move", x: norm.x, y: norm.y });
    }
  });

  function handlePointerEnd(e) {
    if (e.pointerId === drawPointerId) {
      endDraw(e);
      return;
    }
    if (!pointers.has(e.pointerId)) return;
    pointers.delete(e.pointerId);

    if (isPinching) {
      if (pointers.size === 0) {
        isPinching = false;
        pinchStartMid = null;
      }
      return;
    }

    const hadLongPress = longPressTimer !== null;
    clearTimeout(longPressTimer);
    longPressTimer = null;

    if (isMouseDown) {
      const norm = toNormalized(e.clientX, e.clientY);
      if (norm) sendJson({ type: "mouse_up", button: "left", x: norm.x, y: norm.y });
      isMouseDown = false;
    } else if (hadLongPress && !isDragging && startPos) {
      const norm = toNormalized(startPos.x, startPos.y);
      if (norm) {
        const now = performance.now();
        const count = (now - lastTapTime < 300) ? 2 : 1;
        lastTapTime = now;
        sendJson({ type: "click", button: "left", x: norm.x, y: norm.y, count });
      }
    }

    isDragging = false;
    startPos = null;
  }

  stage.addEventListener("pointerup", handlePointerEnd);
  stage.addEventListener("pointercancel", handlePointerEnd);
  stage.addEventListener("pointerleave", (e) => {
    if (e.pointerType === "pen" && drawPointerId === null) penLeave();
  });

  // ── Kalem (çizim programları) & Ekrana Çizim ───────────────────────────

  const COLORS = ["#ff3b30", "#ffcc00", "#34c759", "#0a84ff", "#111111", "#ffffff"];
  const WIDTHS = [3, 6, 12];  // ekran noktası (ekrana çizim) / CSS piksel (çizim defteri)
  const ink = { color: COLORS[0], width: WIDTHS[1] };
  let drawPointerId = null;
  let penInProximity = false;
  let inkStroke = null;       // { id, last: {x, y} } — önizleme için istemci koordinatları
  let inkPreviewTimer = null;

  function isDrawPointer(e) {
    if (e.pointerType === "pen") return true;  // kalem her modda kalem olarak gider
    return inputMode !== "mouse" && !penSeen;
  }

  function penPayload(e, phase) {
    const n = toNormalized(e.clientX, e.clientY);
    if (!n) return null;
    const isPen = e.pointerType === "pen";
    return {
      type: "pen",
      phase,
      x: n.x,
      y: n.y,
      // Parmakta basınç yok: orta değer. Kalemde temas anında 0 gelebilir, çizgi kopmasın.
      pressure: isPen ? Math.max(0.01, e.pressure || 0) : 0.5,
      tiltX: isPen ? (e.tiltX || 0) / 90 : 0,
      tiltY: isPen ? (e.tiltY || 0) / 90 : 0,
      eraser: isPen && (e.buttons & 32) !== 0,
    };
  }

  function penHover(e) {
    if (inputMode === "ink") return;
    const payload = penPayload(e, "hover");
    if (payload) {
      sendJson(payload);
      penInProximity = true;
    }
  }

  function penLeave() {
    if (!penInProximity) return;
    sendJson({ type: "pen", phase: "leave" });
    penInProximity = false;
  }

  function resizeInkPreview() {
    const dpr = window.devicePixelRatio || 1;
    inkPreview.width = Math.round(window.innerWidth * dpr);
    inkPreview.height = Math.round(window.innerHeight * dpr);
    inkCtx.setTransform(dpr, 0, 0, dpr, 0, 0);
  }

  function clearInkPreview() {
    inkCtx.clearRect(0, 0, inkPreview.width, inkPreview.height);
  }

  // Çizgi kalınlığı ekran noktası cinsindendir; önizlemede tabletteki ölçeğe çevrilir
  function inkPreviewWidth() {
    const rect = canvas.getBoundingClientRect();
    return Math.max(1, ink.width * (rect.width / Math.max(1, frameWidth)));
  }

  function startDraw(e) {
    drawPointerId = e.pointerId;
    if (e.pointerType === "pen") penSeen = true;
    if (inputMode === "ink") {
      const n = toNormalized(e.clientX, e.clientY);
      if (!n) return;
      clearTimeout(inkPreviewTimer);
      const id = `${Date.now().toString(36)}${Math.random().toString(36).slice(2, 6)}`;
      inkStroke = { id, last: { x: e.clientX, y: e.clientY } };
      sendJson({ type: "ink", op: "start", id, x: n.x, y: n.y, color: ink.color, width: ink.width });
      inkCtx.strokeStyle = ink.color;
      inkCtx.fillStyle = ink.color;
      inkCtx.lineWidth = inkPreviewWidth();
      inkCtx.lineCap = "round";
      inkCtx.lineJoin = "round";
      inkCtx.beginPath();
      inkCtx.arc(e.clientX, e.clientY, inkCtx.lineWidth / 2, 0, Math.PI * 2);
      inkCtx.fill();
      return;
    }
    const payload = penPayload(e, "down");
    if (payload) {
      sendJson(payload);
      penInProximity = true;
    }
  }

  function moveDraw(e) {
    const events = typeof e.getCoalescedEvents === "function" ? e.getCoalescedEvents() : [];
    const list = events.length ? events : [e];
    if (inputMode === "ink") {
      if (!inkStroke) return;
      const pts = [];
      inkCtx.beginPath();
      inkCtx.moveTo(inkStroke.last.x, inkStroke.last.y);
      for (const ev of list) {
        const n = toNormalized(ev.clientX, ev.clientY);
        if (!n) continue;
        pts.push([+n.x.toFixed(5), +n.y.toFixed(5)]);
        inkCtx.lineTo(ev.clientX, ev.clientY);
        inkStroke.last = { x: ev.clientX, y: ev.clientY };
      }
      inkCtx.stroke();
      if (pts.length) sendJson({ type: "ink", op: "point", id: inkStroke.id, pts });
      return;
    }
    for (const ev of list) {
      const payload = penPayload(ev, "move");
      if (payload) sendJson(payload);
    }
  }

  function endDraw(e) {
    drawPointerId = null;
    if (inputMode === "ink") {
      if (inkStroke) sendJson({ type: "ink", op: "end", id: inkStroke.id });
      inkStroke = null;
      // Çizgi bilgisayardan gelen görüntüde görününce önizlemeyi temizle
      clearTimeout(inkPreviewTimer);
      inkPreviewTimer = setTimeout(clearInkPreview, 600);
      return;
    }
    const payload = penPayload(e, "up") || { type: "pen", phase: "up" };
    sendJson(payload);
    // Parmakla çizimde "havada kalem" durumu yoktur
    if (e.pointerType !== "pen") penLeave();
  }

  // ── Araçlar Menüsü ──────────────────────────────────────────────────────

  const INPUT_HINTS = {
    mouse: "Dokunma fare gibi çalışır. Kalemle dokunursanız çizim programlarına basınçlı kalem olarak gider.",
    pen: "Parmak veya kalem, çizim programlarına (Krita, Photoshop vb.) kalem olarak gider. Kalem kullanınca parmak çizmez; iki parmakla yakınlaştırabilirsiniz.",
    ink: "Bilgisayar ekranının üstüne çizin; çizim her iki ekranda da görünür. Tıklamalar alttaki pencerelere geçer.",
  };

  function setInputMode(mode) {
    if (inputMode === "ink" && mode !== "ink") {
      sendJson({ type: "ink", op: "close" });
      clearInkPreview();
    }
    if (inputMode !== "mouse" && mode === "mouse") penLeave();
    inputMode = mode;
    try { localStorage.setItem(INPUT_MODE_KEY, mode); } catch (_) {}
    inkBar.classList.toggle("hidden", mode !== "ink");
    if (mode === "ink") applySavedPos(inkBar);
    updateToolsMenu();
  }

  function updateToolsMenu() {
    document.querySelectorAll("[data-input-mode]").forEach((b) => {
      b.setAttribute("aria-checked", String(b.dataset.inputMode === inputMode));
    });
    document.querySelectorAll("[data-display-mode]").forEach((b) => {
      b.setAttribute("aria-checked", String(b.dataset.displayMode === displayMode));
    });
    segInk.classList.toggle("hidden", !inkSupported);
    displayModeGroup.classList.toggle("hidden", !extendSupported);
    inputHint.textContent = INPUT_HINTS[inputMode] || "";
    displayHint.textContent = displayMode === "extend"
      ? "Tablet bilgisayarın ek ekranıdır; pencereleri buraya sürükleyebilirsiniz."
      : "Dizüstünün kendi ekranı tablete yansıtılır (ekranı kırık dizüstü için).";
  }

  function closeToolsMenu() {
    toolsMenu.classList.add("hidden");
    btnTools.setAttribute("aria-expanded", "false");
  }

  btnTools.addEventListener("click", () => {
    const open = toolsMenu.classList.toggle("hidden") === false;
    btnTools.setAttribute("aria-expanded", String(open));
    if (open) {
      wirelessPanel.classList.add("hidden");
      placeNearDock(toolsMenu);
    }
  });

  document.querySelectorAll("[data-close]").forEach((b) => {
    b.addEventListener("click", () => {
      document.getElementById(b.dataset.close).classList.add("hidden");
      if (b.dataset.close === "tools-menu") btnTools.setAttribute("aria-expanded", "false");
    });
  });

  // ── Sürüklenebilir Paneller ─────────────────────────────────────────────
  // Dock, menüler ve araç çubukları tutamacından sürüklenir; yeri tablette hatırlanır.

  const POS_KEY = "ekranYansiticiPanelPos";
  let savedPos = {};
  try { savedPos = JSON.parse(localStorage.getItem(POS_KEY) || "{}") || {}; } catch (_) { savedPos = {}; }

  function clampPanel(panel) {
    if (!panel.classList.contains("placed")) return;
    const r = panel.getBoundingClientRect();
    const left = Math.max(4, Math.min(window.innerWidth - r.width - 4, r.left));
    const top = Math.max(4, Math.min(window.innerHeight - r.height - 4, r.top));
    panel.style.left = `${Math.round(left)}px`;
    panel.style.top = `${Math.round(top)}px`;
  }

  function applySavedPos(panel) {
    const pos = savedPos[panel.id];
    if (!pos || panel.classList.contains("hidden")) return false;
    panel.classList.add("placed");
    panel.style.left = `${pos.x * window.innerWidth}px`;
    panel.style.top = `${pos.y * window.innerHeight}px`;
    clampPanel(panel);
    return true;
  }

  // Menü taşınmadıysa dock'un hemen üstünde açılır
  function placeNearDock(panel) {
    if (applySavedPos(panel)) return;
    panel.classList.remove("placed");
    panel.style.left = panel.style.top = "";
    if (dock.classList.contains("placed")) {
      const d = dock.getBoundingClientRect();
      const r = panel.getBoundingClientRect();
      panel.classList.add("placed");
      panel.style.left = `${Math.round(d.right - r.width)}px`;
      panel.style.top = `${Math.round(d.top - r.height - 8)}px`;
      clampPanel(panel);
    }
  }

  function makeDraggable(panel) {
    const handles = panel.querySelectorAll("[data-drag-handle]");
    handles.forEach((handle) => {
      handle.addEventListener("pointerdown", (e) => {
        if (e.target.closest("button")) return;
        e.preventDefault();
        const r = panel.getBoundingClientRect();
        const offX = e.clientX - r.left;
        const offY = e.clientY - r.top;
        panel.classList.add("placed", "dragging");
        panel.style.left = `${r.left}px`;
        panel.style.top = `${r.top}px`;
        handle.setPointerCapture(e.pointerId);
        const move = (ev) => {
          panel.style.left = `${ev.clientX - offX}px`;
          panel.style.top = `${ev.clientY - offY}px`;
          clampPanel(panel);
        };
        const end = () => {
          panel.classList.remove("dragging");
          handle.removeEventListener("pointermove", move);
          handle.removeEventListener("pointerup", end);
          handle.removeEventListener("pointercancel", end);
          const rr = panel.getBoundingClientRect();
          savedPos[panel.id] = { x: rr.left / window.innerWidth, y: rr.top / window.innerHeight };
          try { localStorage.setItem(POS_KEY, JSON.stringify(savedPos)); } catch (_) {}
        };
        handle.addEventListener("pointermove", move);
        handle.addEventListener("pointerup", end);
        handle.addEventListener("pointercancel", end);
      });
    });
  }

  for (const panel of [dock, toolsMenu, wirelessPanel, inkBar, document.getElementById("pad-bar")]) {
    makeDraggable(panel);
  }

  window.addEventListener("resize", () => {
    document.querySelectorAll(".panel.placed").forEach(clampPanel);
  });

  // ── Kablosuz Bağlantı ───────────────────────────────────────────────────
  // Aynı Wi-Fi ağında: sunucu adreslerini gösterir, "Kablosuza geç" sayfayı Wi-Fi adresinden
  // yeniden açar. USB'deyken PIN adresin # kısmında taşınır, böylece tekrar sorulmaz.

  let wirelessUrl = null;

  function renderWireless(info) {
    wirelessAddresses.textContent = "";
    const ips = info.ips || [];
    for (const ip of ips) {
      const row = document.createElement("div");
      row.className = "address";
      row.textContent = `http://${ip}:${info.port}`;
      wirelessAddresses.appendChild(row);
    }
    if (!ips.length) {
      const row = document.createElement("div");
      row.className = "address";
      row.textContent = "Bilgisayar bir Wi-Fi ağına bağlı değil";
      wirelessAddresses.appendChild(row);
    }
    wirelessUrl = ips.length ? `http://${ips[0]}:${info.port}/` : null;
    const onWifi = connectionMode === "wifi";
    btnGoWireless.disabled = !wirelessUrl || onWifi;
    btnGoWireless.textContent = onWifi ? "Zaten kablosuz bağlı" : "Kablosuza geç";
    wirelessPin.textContent = info.pin
      ? `PIN ${info.pin} · Başka bir cihazdan bu adresi açarsanız sorulur`
      : "";
  }

  document.getElementById("btn-open-wireless").addEventListener("click", () => {
    closeToolsMenu();
    wirelessPanel.classList.remove("hidden");
    placeNearDock(wirelessPanel);
    sendJson({ type: "wireless_info" });
  });

  btnGoWireless.addEventListener("click", () => {
    if (!wirelessUrl) return;
    location.href = wifiPin ? `${wirelessUrl}#pin=${wifiPin}` : wirelessUrl;
  });

  document.querySelectorAll("[data-input-mode]").forEach((b) => {
    b.addEventListener("click", () => {
      setInputMode(b.dataset.inputMode);
      closeToolsMenu();
    });
  });

  document.querySelectorAll("[data-display-mode]").forEach((b) => {
    b.addEventListener("click", () => {
      if (b.dataset.displayMode === displayMode) return;
      sendJson({ type: "set_display_mode", mode: b.dataset.displayMode });
      closeToolsMenu();
      showToast(b.dataset.displayMode === "extend" ? "Ek ekran açılıyor" : "Yansıtmaya geçiliyor");
    });
  });

  document.getElementById("ink-undo").addEventListener("click", () => sendJson({ type: "ink", op: "undo" }));
  document.getElementById("ink-clear").addEventListener("click", () => {
    sendJson({ type: "ink", op: "clear" });
    clearInkPreview();
  });
  document.getElementById("ink-close").addEventListener("click", () => setInputMode("mouse"));

  let toastTimer = null;
  function showToast(text) {
    toast.textContent = text;
    toast.classList.remove("hidden");
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => toast.classList.add("hidden"), 3500);
  }

  // Renk ve kalınlık seçicileri (ekrana çizim ve çizim defteri ortak)
  function buildPickers(target, state, onChange) {
    const swatches = document.querySelector(`.swatches[data-target="${target}"]`);
    const widths = document.querySelector(`.widths[data-target="${target}"]`);
    const render = () => {
      swatches.querySelectorAll(".swatch").forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.color === state.color)));
      widths.querySelectorAll(".width-btn").forEach((b) => b.setAttribute("aria-pressed", String(+b.dataset.width === state.width)));
    };
    for (const color of COLORS) {
      const b = document.createElement("button");
      b.type = "button";
      b.className = "swatch";
      b.dataset.color = color;
      b.style.setProperty("--c", color);
      b.setAttribute("aria-label", `Renk ${color}`);
      b.addEventListener("click", () => { state.color = color; render(); onChange && onChange(); });
      swatches.appendChild(b);
    }
    for (const w of WIDTHS) {
      const b = document.createElement("button");
      b.type = "button";
      b.className = "width-btn";
      b.dataset.width = String(w);
      b.setAttribute("aria-label", `Kalınlık ${w}`);
      const dot = document.createElement("span");
      dot.style.width = dot.style.height = `${Math.min(18, w + 3)}px`;
      b.appendChild(dot);
      b.addEventListener("click", () => { state.width = w; render(); onChange && onChange(); });
      widths.appendChild(b);
    }
    render();
  }

  // ── Çizim Defteri ───────────────────────────────────────────────────────
  // Tablette boş bir tuvale çizilir; "Bilgisayara gönder" PNG'yi panoya ve Resimler klasörüne aktarır.

  const padState = { color: COLORS[4], width: WIDTHS[1], eraser: false };
  const padStrokes = [];      // { color, width, eraser, points: [{x, y, p}] } (CSS piksel)
  let padStroke = null;
  let padPointerId = null;

  function resizePad() {
    const dpr = window.devicePixelRatio || 1;
    padCanvas.width = Math.round(padCanvas.clientWidth * dpr);
    padCanvas.height = Math.round(padCanvas.clientHeight * dpr);
    padCtx.setTransform(dpr, 0, 0, dpr, 0, 0);
    redrawPad();
  }

  function padSegment(s, a, b) {
    // Kalemde basınç çizgi kalınlığını belirler; parmakta p sabit 0.5'tir
    padCtx.strokeStyle = s.eraser ? "#ffffff" : s.color;
    padCtx.lineWidth = (s.eraser ? s.width * 4 : s.width) * (0.35 + 1.3 * b.p);
    padCtx.lineCap = "round";
    padCtx.lineJoin = "round";
    padCtx.beginPath();
    padCtx.moveTo(a.x, a.y);
    padCtx.lineTo(b.x, b.y);
    padCtx.stroke();
  }

  function redrawPad() {
    padCtx.fillStyle = "#ffffff";
    padCtx.fillRect(0, 0, padCanvas.clientWidth, padCanvas.clientHeight);
    for (const s of padStrokes) {
      const pts = s.points;
      if (pts.length === 1) padSegment(s, pts[0], { ...pts[0], x: pts[0].x + 0.01 });
      for (let i = 1; i < pts.length; i++) padSegment(s, pts[i - 1], pts[i]);
    }
  }

  function padPoint(e) {
    const rect = padCanvas.getBoundingClientRect();
    const p = e.pointerType === "pen" ? Math.max(0.05, e.pressure || 0) : 0.5;
    return { x: e.clientX - rect.left, y: e.clientY - rect.top, p };
  }

  padCanvas.addEventListener("pointerdown", (e) => {
    if (padPointerId !== null) return;
    if (e.pointerType === "pen") penSeen = true;
    else if (penSeen && e.pointerType === "touch") return;  // avuç içi koruması
    padPointerId = e.pointerId;
    padCanvas.setPointerCapture(e.pointerId);
    const eraser = padState.eraser || (e.pointerType === "pen" && (e.buttons & 32) !== 0);
    padStroke = { color: padState.color, width: padState.width, eraser, points: [padPoint(e)] };
    padStrokes.push(padStroke);
    const pt = padStroke.points[0];
    padSegment(padStroke, pt, { ...pt, x: pt.x + 0.01 });
  });

  padCanvas.addEventListener("pointermove", (e) => {
    if (e.pointerId !== padPointerId || !padStroke) return;
    const events = typeof e.getCoalescedEvents === "function" ? e.getCoalescedEvents() : [];
    for (const ev of (events.length ? events : [e])) {
      const pt = padPoint(ev);
      padSegment(padStroke, padStroke.points[padStroke.points.length - 1], pt);
      padStroke.points.push(pt);
    }
  });

  function padEnd(e) {
    if (e.pointerId !== padPointerId) return;
    padPointerId = null;
    padStroke = null;
  }
  padCanvas.addEventListener("pointerup", padEnd);
  padCanvas.addEventListener("pointercancel", padEnd);

  function setPadEraser(on) {
    padState.eraser = on;
    padEraser.setAttribute("aria-pressed", String(on));
  }

  document.getElementById("btn-open-pad").addEventListener("click", () => {
    closeToolsMenu();
    pad.classList.remove("hidden");
    applySavedPos(document.getElementById("pad-bar"));
    resizePad();
  });
  document.getElementById("pad-close").addEventListener("click", () => pad.classList.add("hidden"));
  document.getElementById("pad-undo").addEventListener("click", () => { padStrokes.pop(); redrawPad(); });
  document.getElementById("pad-clear").addEventListener("click", () => { padStrokes.length = 0; redrawPad(); });
  padEraser.addEventListener("click", () => setPadEraser(!padState.eraser));
  padSend.addEventListener("click", () => {
    if (!padStrokes.length) {
      showToast("Önce bir şey çizin");
      return;
    }
    if (!ws || ws.readyState !== WebSocket.OPEN) {
      showToast("Bilgisayara bağlı değil");
      return;
    }
    padSend.disabled = true;
    padSendLabel.textContent = "Gönderiliyor";
    sendJson({ type: "drawing", png: padCanvas.toDataURL("image/png") });
  });

  window.addEventListener("resize", () => {
    resizeInkPreview();
    if (!pad.classList.contains("hidden")) resizePad();
  });

  buildPickers("ink", ink);
  buildPickers("pad", padState, () => setPadEraser(false));
  resizeInkPreview();
  try {
    const saved = localStorage.getItem(INPUT_MODE_KEY);
    if (saved === "pen" || saved === "ink") inputMode = saved;
  } catch (_) {}
  inkBar.classList.toggle("hidden", inputMode !== "ink");
  updateToolsMenu();

  // ── Tam Ekran & Zoom Sıfırlama ──────────────────────────────────────────

  function updateFullscreenButton() {
    const isFs = Boolean(document.fullscreenElement);
    fullscreenIcon.setAttribute("href", isFs ? "#i-minimize" : "#i-maximize");
    btnFullscreen.title = isFs ? "Tam ekrandan çık" : "Tam ekran";
    btnFullscreen.setAttribute("aria-label", btnFullscreen.title);
    setTimeout(fitCanvasToViewport, 80);
  }

  btnFullscreen.addEventListener("click", async () => {
    try {
      if (!document.fullscreenElement) {
        await document.documentElement.requestFullscreen();
        if (screen.orientation && screen.orientation.lock) {
          screen.orientation.lock("landscape").catch(() => {});
        }
        requestWakeLock();
      } else {
        await document.exitFullscreen();
      }
    } catch (_) {}
  });

  document.addEventListener("fullscreenchange", updateFullscreenButton);

  btnZoomReset.addEventListener("click", () => {
    zoom = 1.0;
    panX = 0;
    panY = 0;
    applyTransform();
  });

  btnRetry.addEventListener("click", connect);

  // Başlat
  applySavedPos(dock);
  if (!inkBar.classList.contains("hidden")) applySavedPos(inkBar);
  fitCanvasToViewport();
  updateFullscreenButton();
  connect();
})();
