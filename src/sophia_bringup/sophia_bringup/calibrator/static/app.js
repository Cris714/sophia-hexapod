const state = {
  config: {},
  selectedLabel: null,
  lastSentAt: 0,
};

const SEND_INTERVAL_MS = 55;
const NS = "http://www.w3.org/2000/svg";

const LEG_ANCHORS = {
  ul: [[350, 270], [250, 205], [150, 165]],
  cl: [[340, 350], [235, 350], [120, 350]],
  bl: [[350, 430], [250, 495], [150, 535]],
  ur: [[550, 270], [650, 205], [750, 165]],
  cr: [[560, 350], [665, 350], [780, 350]],
  br: [[550, 430], [650, 495], [750, 535]],
};

const JOINT_INDEX = { c: 0, f: 1, t: 2 };
const JOINT_CLASS = { c: "coxa", f: "femur", t: "tibia" };

const refs = {
  svg: document.getElementById("hexapod-svg"),
  panelEmpty: document.getElementById("panel-empty"),
  panelContent: document.getElementById("panel-content"),
  jointTitle: document.getElementById("joint-title"),
  jointCode: document.getElementById("joint-code"),
  readyState: document.getElementById("ready-state"),
  pinInput: document.getElementById("pin-input"),
  minAngleInput: document.getElementById("min-angle-input"),
  maxAngleInput: document.getElementById("max-angle-input"),
  minPulseInput: document.getElementById("min-pulse-input"),
  maxPulseInput: document.getElementById("max-pulse-input"),
  angleReadout: document.getElementById("angle-readout"),
  exactAngleInput: document.getElementById("exact-angle-input"),
  angleSlider: document.getElementById("angle-slider"),
  angleZeroBtn: document.getElementById("angle-zero-btn"),
  angleNinetyBtn: document.getElementById("angle-ninety-btn"),
  anglePlusBtn: document.getElementById("angle-plus-btn"),
  angleMinusBtn: document.getElementById("angle-minus-btn"),
  centerBtn: document.getElementById("center-btn"),
  readyBtn: document.getElementById("ready-btn"),
  saveBtn: document.getElementById("save-btn"),
  syncBtn: document.getElementById("sync-btn"),
  syncStatus: document.getElementById("sync-status"),
  statusBadge: document.getElementById("status-badge"),
  setHomeBtn: document.getElementById("set-home-btn"),
  relativeSlider: document.getElementById("relative-slider"),
  relativeReadout: document.getElementById("relative-readout"),
  invertCheckbox: document.getElementById("invert-checkbox"),
  homeReadout: document.getElementById("home-readout"),
};

function clamp(value, min, max) {
  return Math.max(min, Math.min(max, value));
}

function parseLabel(label) {
  return {
    leg: label.slice(0, 2),
    joint: label.slice(2, 3),
  };
}

function getJointPosition(label) {
  const parsed = parseLabel(label);
  const legPoints = LEG_ANCHORS[parsed.leg];
  if (!legPoints) return null;
  return legPoints[JOINT_INDEX[parsed.joint]];
}

function allJointLabels() {
  return Object.keys(state.config).sort();
}

function createSvgElement(tag, attrs = {}) {
  const el = document.createElementNS(NS, tag);
  Object.entries(attrs).forEach(([key, value]) => {
    el.setAttribute(key, value);
  });
  return el;
}

function isReady(label) {
  return Boolean(state.config[label]?.calibrated_ready);
}

function setJointReady(label, ready) {
  if (!state.config[label]) return;
  state.config[label].calibrated_ready = ready;
}

function setJointCircleRadius(circle, baseRadius, enlarged) {
  circle.setAttribute("r", String(enlarged ? baseRadius + 6 : baseRadius));
}

function toggleReady(label) {
  setJointReady(label, !isReady(label));
  if (label === state.selectedLabel) {
    updatePanelFromState();
  }
  drawHexapod();
}

function drawHexapod() {
  refs.svg.innerHTML = "";

  const lineLayer = createSvgElement("g");
  const jointLayer = createSvgElement("g");

  Object.values(LEG_ANCHORS).forEach((points) => {
    for (let i = 0; i < points.length - 1; i += 1) {
      const [x1, y1] = points[i];
      const [x2, y2] = points[i + 1];
      lineLayer.appendChild(createSvgElement("line", {
        x1, y1, x2, y2, class: "servo-line",
      }));
    }
  });

  const body = createSvgElement("ellipse", {
    cx: 450,
    cy: 350,
    rx: 130,
    ry: 95,
    class: "body-core",
  });

  const bodyInner = createSvgElement("ellipse", {
    cx: 450,
    cy: 350,
    rx: 92,
    ry: 60,
    class: "body-inner",
  });

  refs.svg.appendChild(lineLayer);
  refs.svg.appendChild(body);
  refs.svg.appendChild(bodyInner);

  allJointLabels().forEach((label) => {
    const pos = getJointPosition(label);
    if (!pos) return;

    const parsed = parseLabel(label);
    const [x, y] = pos;
    const isActive = label === state.selectedLabel;
    const readyClass = isReady(label) ? " ready" : "";
    const classes = `servo-joint ${JOINT_CLASS[parsed.joint]}${isActive ? " active" : ""}${readyClass}`;
    const baseRadius = parsed.joint === "c" ? 14 : 12;

    const hit = createSvgElement("circle", {
      cx: x,
      cy: y,
      r: 24,
      class: "joint-hit",
      "data-label": label,
      tabindex: 0,
    });

    const circle = createSvgElement("circle", {
      cx: x,
      cy: y,
      r: baseRadius,
      class: classes,
      "data-label": label,
    });

    const text = createSvgElement("text", {
      x,
      y: y - 19,
      "text-anchor": "middle",
      "font-size": "12",
      fill: "#3a4f48",
      class: "joint-label",
      "font-family": "Fira Mono, Consolas, monospace",
    });
    text.textContent = label.toUpperCase();

    const selectCurrent = () => selectJoint(label);

    const enlarge = () => setJointCircleRadius(circle, baseRadius, true);
    const resetSize = () => setJointCircleRadius(circle, baseRadius, false);

    hit.addEventListener("click", selectCurrent);
    hit.addEventListener("mouseenter", enlarge);
    hit.addEventListener("mouseleave", resetSize);
    hit.addEventListener("focus", enlarge);
    hit.addEventListener("blur", resetSize);
    hit.addEventListener("keydown", (event) => {
      if (event.key === "Enter" || event.key === " ") {
        event.preventDefault();
        selectCurrent();
      }
    });

    jointLayer.appendChild(hit);
    jointLayer.appendChild(circle);
    jointLayer.appendChild(text);

    if (isReady(label)) {
      const badge = createSvgElement("circle", {
        cx: x + 18,
        cy: y + 18,
        r: 13,
        class: "joint-ready-badge",
        tabindex: 0,
      });
      const check = createSvgElement("path", {
        d: `M ${x + 12} ${y + 18} L ${x + 17} ${y + 23} L ${x + 25} ${y + 14}`,
        class: "joint-ready-check",
      });

      const unmark = () => toggleReady(label);
      badge.addEventListener("click", unmark);
      badge.addEventListener("keydown", (event) => {
        if (event.key === "Enter" || event.key === " ") {
          event.preventDefault();
          unmark();
        }
      });

      jointLayer.appendChild(badge);
      jointLayer.appendChild(check);
    }
  });

  refs.svg.appendChild(jointLayer);
}

function setPanelVisible(visible) {
  refs.panelEmpty.classList.toggle("hidden", visible);
  refs.panelContent.classList.toggle("hidden", !visible);
}

function updatePanelFromState() {
  const label = state.selectedLabel;
  if (!label) {
    setPanelVisible(false);
    return;
  }

  const servo = state.config[label];
  if (!servo) {
    setPanelVisible(false);
    return;
  }

  setPanelVisible(true);
  refs.jointTitle.textContent = servo.name;
  refs.jointCode.textContent = `[${label.toUpperCase()}]`;
  refs.readyState.classList.toggle("done", Boolean(servo.calibrated_ready));
  refs.readyState.textContent = servo.calibrated_ready ? "Listo para deploy" : "Pendiente de calibrar";
  refs.readyBtn.textContent = servo.calibrated_ready ? "Quitar listo" : "Marcar listo";
  refs.pinInput.value = servo.pin;
  refs.minAngleInput.value = servo.min_angle;
  refs.maxAngleInput.value = servo.max_angle;
  refs.minPulseInput.value = servo.min_pulse;
  refs.maxPulseInput.value = servo.max_pulse;
  refs.angleSlider.min = servo.min_angle;
  refs.angleSlider.max = servo.max_angle;
  refs.angleSlider.value = servo.angle;
  refs.exactAngleInput.value = servo.angle;
  refs.angleReadout.textContent = `${servo.angle}°`;

  // Update relative controls
  const relativeValue = servo.invert 
    ? (servo.home_angle - servo.angle) 
    : (servo.angle - servo.home_angle);
  
  refs.relativeSlider.value = relativeValue;
  refs.relativeReadout.textContent = `${relativeValue}°`;
  refs.invertCheckbox.checked = !!servo.invert;
  refs.homeReadout.textContent = `${servo.home_angle}°`;
}

function selectJoint(label) {
  state.selectedLabel = label;
  updatePanelFromState();
  drawHexapod();
}

function updateSelectedField(field, rawValue) {
  const label = state.selectedLabel;
  if (!label) return;
  const servo = state.config[label];
  if (!servo) return;

  const value = Number.parseInt(rawValue, 10);
  if (Number.isNaN(value)) return;

  servo[field] = value;

  if (field === "min_angle" || field === "max_angle") {
    const min = servo.min_angle;
    const max = servo.max_angle;
    servo.angle = clamp(servo.angle, min, max);
    refs.angleSlider.min = min;
    refs.angleSlider.max = max;
    refs.angleSlider.value = servo.angle;
    refs.exactAngleInput.value = servo.angle;
    refs.angleReadout.textContent = `${servo.angle}°`;
  }
}

async function sendSelected() {
  const label = state.selectedLabel;
  if (!label) return;
  const servo = state.config[label];
  if (!servo) return;

  await fetch(`/api/move/${label}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(servo),
  });
}

async function setSelectedAngle(nextAngle, publish = false) {
  const label = state.selectedLabel;
  if (!label) return;
  const servo = state.config[label];
  if (!servo) return;

  const bounded = clamp(nextAngle, servo.min_angle, servo.max_angle);
  servo.angle = bounded;
  
  if (refs.angleSlider.value != bounded) {
    refs.angleSlider.value = bounded;
  }
  if (refs.exactAngleInput.value != bounded) {
    refs.exactAngleInput.value = bounded;
  }
  refs.angleReadout.textContent = `${bounded}°`;

  const relativeValue = servo.invert 
    ? (servo.home_angle - servo.angle) 
    : (servo.angle - servo.home_angle);
  
  if (refs.relativeSlider.value != relativeValue) {
    refs.relativeSlider.value = relativeValue;
  }
  refs.relativeReadout.textContent = `${relativeValue}°`;

  if (publish) {
    await sendSelected();
  }
}

function setSyncing(isSyncing) {
  refs.saveBtn.disabled = isSyncing;
  refs.syncBtn.disabled = isSyncing;
  refs.syncStatus.classList.toggle("hidden", !isSyncing);
}

async function triggerSync() {
  setSyncing(true);
  try {
    const res = await fetch("/api/sync", {
      method: "POST"
    });
    const result = await res.json();
    if (result.status !== "ok") {
      alert(`Error al sincronizar: ${result.message}`);
    } else {
      refs.syncBtn.textContent = "Sincronizado";
      setTimeout(() => {
        refs.syncBtn.textContent = "Sincronizar a Robot";
      }, 1200);
    }
  } catch (err) {
    alert("Error de red al sincronizar.");
  } finally {
    setSyncing(false);
  }
}

async function saveConfig() {
  setSyncing(true);
  try {
    await fetch("/api/save", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(state.config),
    });
    refs.saveBtn.textContent = "Guardado";
    setTimeout(() => {
      refs.saveBtn.textContent = "Guardar y Sinc";
    }, 1200);
  } finally {
    setSyncing(false);
  }
  await triggerSync();
}

async function checkStatus() {
  try {
    const response = await fetch("/api/status");
    const status = await response.json();

    if (status.mcu_connected) {
      refs.statusBadge.className = "status connected";
      refs.statusBadge.textContent = "MCU conectado";
      return;
    }

    refs.statusBadge.className = "status disconnected";
    refs.statusBadge.textContent = status.agent_running
      ? "Esperando suscriptor MCU"
      : "Agente micro-ROS apagado";
  } catch {
    refs.statusBadge.className = "status disconnected";
    refs.statusBadge.textContent = "Estado no disponible";
  }
}

function bindEvents() {
  refs.pinInput.addEventListener("change", (e) => updateSelectedField("pin", e.target.value));
  refs.minAngleInput.addEventListener("change", (e) => updateSelectedField("min_angle", e.target.value));
  refs.maxAngleInput.addEventListener("change", (e) => updateSelectedField("max_angle", e.target.value));
  refs.minPulseInput.addEventListener("change", (e) => updateSelectedField("min_pulse", e.target.value));
  refs.maxPulseInput.addEventListener("change", (e) => updateSelectedField("max_pulse", e.target.value));

  refs.angleSlider.addEventListener("input", async (e) => {
    const label = state.selectedLabel;
    if (!label) return;
    const servo = state.config[label];
    if (!servo) return;

    const angle = Number.parseInt(e.target.value, 10);
    if (Number.isNaN(angle)) return;
    await setSelectedAngle(angle, false);

    const now = Date.now();
    if (now - state.lastSentAt > SEND_INTERVAL_MS) {
      state.lastSentAt = now;
      await sendSelected();
    }
  });

  refs.angleSlider.addEventListener("change", sendSelected);

  refs.exactAngleInput.addEventListener("change", async (e) => {
    const value = Number.parseInt(e.target.value, 10);
    if (Number.isNaN(value)) return;
    await setSelectedAngle(value, true);
  });

  refs.angleZeroBtn.addEventListener("click", async () => {
    await setSelectedAngle(0, true);
  });

  refs.angleNinetyBtn.addEventListener("click", async () => {
    await setSelectedAngle(90, true);
  });

  refs.anglePlusBtn.addEventListener("click", async () => {
    const label = state.selectedLabel;
    if (!label) return;
    const servo = state.config[label];
    if (!servo) return;
    await setSelectedAngle(servo.angle + 90, true);
  });

  refs.angleMinusBtn.addEventListener("click", async () => {
    const label = state.selectedLabel;
    if (!label) return;
    const servo = state.config[label];
    if (!servo) return;
    await setSelectedAngle(servo.angle - 90, true);
  });

  refs.saveBtn.addEventListener("click", saveConfig);
  refs.syncBtn.addEventListener("click", triggerSync);

  refs.centerBtn.addEventListener("click", async () => {
    const label = state.selectedLabel;
    if (!label) return;
    const servo = state.config[label];
    if (!servo) return;

    const midpoint = Math.round((servo.min_angle + servo.max_angle) / 2);
    await setSelectedAngle(midpoint, true);
  });

  refs.readyBtn.addEventListener("click", () => {
    const label = state.selectedLabel;
    if (!label) return;
    toggleReady(label);
  });

  refs.setHomeBtn.addEventListener("click", async () => {
    const label = state.selectedLabel;
    if (!label) return;
    const servo = state.config[label];
    if (!servo) return;

    servo.home_angle = servo.angle;
    refs.homeReadout.textContent = `${servo.home_angle}°`;
    refs.relativeSlider.value = 0;
    refs.relativeReadout.textContent = "0°";
    await saveConfig();
  });

  const updateFromRelative = async () => {
    const label = state.selectedLabel;
    if (!label) return;
    const servo = state.config[label];
    if (!servo) return;

    const rel = parseInt(refs.relativeSlider.value, 10);
    const invert = refs.invertCheckbox.checked ? -1 : 1;
    const newAngle = servo.home_angle + (rel * invert);
    
    refs.relativeReadout.textContent = `${rel}°`;
    await setSelectedAngle(newAngle, false);

    const now = Date.now();
    if (now - state.lastSentAt > SEND_INTERVAL_MS) {
      state.lastSentAt = now;
      await sendSelected();
    }
  };

  refs.relativeSlider.addEventListener("input", updateFromRelative);
  refs.relativeSlider.addEventListener("change", sendSelected);
  
  refs.invertCheckbox.addEventListener("change", (e) => {
    const label = state.selectedLabel;
    if (!label) return;
    const servo = state.config[label];
    if (!servo) return;
    
    servo.invert = e.target.checked;
    updateFromRelative();
  });
}

async function init() {
  const response = await fetch("/api/config");
  state.config = await response.json();

  // Backward compatible flag initialization for existing config files.
  allJointLabels().forEach((label) => {
    if (typeof state.config[label].calibrated_ready !== "boolean") {
      state.config[label].calibrated_ready = false;
    }
    if (typeof state.config[label].home_angle !== "number") {
      state.config[label].home_angle = state.config[label].angle || 90;
    }
    if (typeof state.config[label].invert !== "boolean") {
      state.config[label].invert = false;
    }
  });

  bindEvents();
  drawHexapod();

  const firstLabel = allJointLabels()[0];
  if (firstLabel) {
    selectJoint(firstLabel);
  }

  checkStatus();
  setInterval(checkStatus, 1000);
}

init();
