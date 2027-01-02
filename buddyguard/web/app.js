"use strict";

const SEND_INTERVAL_MS = 100; // doit rester bien inférieur au délai de sécurité du serveur
const DEFAULT_PORT = 8080;
const HOME_REFRESH_MS = 10000;

const $ = (id) => document.getElementById(id);
const homeView = $("home");
const pilotView = $("pilot");
const statusPill = $("status");
const batteryPill = $("battery");
const video = $("video");
const noVideo = $("no-video");
const joystick = $("joystick");
const knob = $("knob");
const dialog = $("add-dialog");

// Le robot « local » est celui qui sert cette page ; les autres sont joints
// directement par leur adresse.
const hostOf = (robot) => (robot.local ? location.hostname : robot.host);
const authorityOf = (robot) => (robot.local ? location.host : `${robot.host}:${robot.port}`);
const configUrl = (robot) => `${location.protocol}//${authorityOf(robot)}/api/config`;

const baseUrl = (robot) => `${location.protocol}//${authorityOf(robot)}`;

async function fetchJson(url) {
  const response = await fetch(url, { signal: AbortSignal.timeout(4000) });
  if (!response.ok) throw new Error(`${url} : ${response.status}`);
  return response.json();
}

// ---------------------------------------------------------------- sessions

// Chaque robot protégé délivre son propre jeton après mot de passe et code.
// Il est gardé sur cet appareil et envoyé dans un en-tête, jamais en cookie.
const LOCAL = { id: "local", local: true };
const tokenKey = (robot) => `buddyguard-token:${authorityOf(robot)}`;
const tokenOf = (robot) => localStorage.getItem(tokenKey(robot));
const authHeaders = (robot) => (tokenOf(robot) ? { Authorization: `Bearer ${tokenOf(robot)}` } : {});

// Requête vers le robot qui sert cette page. Un refus efface la session et
// redemande la connexion.
async function localFetch(path, options = {}) {
  const response = await fetch(path, { ...options, headers: { ...options.headers, ...authHeaders(LOCAL) } });
  if (response.status === 401) {
    localStorage.removeItem(tokenKey(LOCAL));
    location.hash = "#/";
    await unlock({ ...LOCAL, name: document.title }, false);
    return localFetch(path, options);
  }
  return response;
}

// Vrai si le robot est ouvert ou si la session enregistrée est encore valable.
async function hasAccess(robot) {
  const config = await fetchJson(`${baseUrl(robot)}/api/config`);
  if (!config.authRequired) return true;
  if (!tokenOf(robot)) return false;
  const response = await fetch(`${baseUrl(robot)}/api/session`, { headers: authHeaders(robot) });
  if (!response.ok) localStorage.removeItem(tokenKey(robot));
  return response.ok;
}

const loginDialog = $("login-dialog");
const loginForm = $("login-form");
const loginError = $("login-error");
let loginTarget = null;
let loginDone = null;

// Ouvre la fenêtre de connexion. Résout à true une fois la session ouverte,
// à false si la personne annule (impossible pour le robot local).
function unlock(robot, cancellable = true) {
  if (loginDone) loginDone(false);
  loginTarget = robot;
  $("login-title").textContent = robot.local ? "Connexion" : `Déverrouiller « ${robot.name} »`;
  $("login-close").hidden = !cancellable;
  loginError.textContent = "";
  loginForm.reset();
  if (!loginDialog.open) loginDialog.showModal();
  return new Promise((resolve) => { loginDone = resolve; });
}

function finishLogin(result) {
  const done = loginDone;
  loginDone = null;
  loginTarget = null;
  if (loginDialog.open) loginDialog.close();
  if (done) done(result);
}

loginForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  loginError.textContent = "";
  $("login-submit").disabled = true;
  try {
    const response = await fetch(`${baseUrl(loginTarget)}/api/login`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ password: $("login-password").value, code: $("login-code").value }),
    });
    const body = await response.json();
    if (!response.ok) throw new Error(body.error);
    localStorage.setItem(tokenKey(loginTarget), body.token);
    finishLogin(true);
  } catch (error) {
    loginError.textContent = error.message || "Robot injoignable.";
    $("login-code").value = "";
  } finally {
    $("login-submit").disabled = false;
  }
});
$("login-close").addEventListener("click", () => finishLogin(false));
// Échap ne ferme la fenêtre que si l'annulation est permise.
loginDialog.addEventListener("cancel", (event) => {
  event.preventDefault();
  if (!$("login-close").hidden) finishLogin(false);
});

$("logout").addEventListener("click", async () => {
  await fetch("/api/logout", { method: "POST", headers: authHeaders(LOCAL) });
  localStorage.removeItem(tokenKey(LOCAL));
  location.reload();
});

// ---------------------------------------------------------------- accueil

let robots = [];
// id du robot -> true (en ligne), false (hors ligne), absent (vérification en cours)
const online = new Map();
// id du robot -> dernier état de batterie connu (absent : pas de jauge ou pas d'accès)
const batteries = new Map();

// « 62 % », « 62 % · en charge », « 8 % · à recharger »
function batteryLabel(battery) {
  if (battery.charging) return battery.percent >= 100 ? "100 % · chargé" : `${battery.percent} % · en charge`;
  if (battery.low) return `${battery.percent} % · à recharger`;
  return `${battery.percent} %`;
}

async function checkBattery(robot) {
  try {
    const response = await fetch(`${baseUrl(robot)}/api/battery`, {
      headers: authHeaders(robot),
      signal: AbortSignal.timeout(4000),
    });
    const battery = response.ok ? (await response.json()).battery : null;
    if (battery) batteries.set(robot.id, battery);
    else batteries.delete(robot.id);
  } catch {
    batteries.delete(robot.id);
  }
}

async function loadRobots() {
  robots = await (await localFetch("/api/robots")).json();
  renderHome();
  await Promise.all(robots.map(checkRobot));
}

async function checkRobot(robot) {
  if (robot.local) {
    online.set(robot.id, true); // il vient de servir cette page
  } else {
    try {
      await fetchJson(configUrl(robot));
      online.set(robot.id, true);
    } catch {
      online.set(robot.id, false);
    }
  }
  if (online.get(robot.id)) await checkBattery(robot);
  else batteries.delete(robot.id);
  renderHome();
}

function renderHome() {
  const known = robots.filter((robot) => online.has(robot.id));
  const up = known.filter((robot) => online.get(robot.id)).length;
  const down = known.length - up;

  let headline = "Recherche des robots…";
  if (known.length === robots.length && robots.length > 0) {
    if (down === 0) headline = robots.length === 1 ? "Votre robot est en ligne." : "Tous vos robots sont en ligne.";
    else headline = down === 1 ? "Un robot ne répond pas." : `${down} robots ne répondent pas.`;
  }
  $("headline").textContent = headline;
  $("subline").textContent = robots.length > 1 ? `${up} robot${up > 1 ? "s" : ""} sur ${robots.length} en ligne` : "\u00a0";

  $("robots").replaceChildren(...robots.map(robotCard));
}

function robotCard(robot) {
  const state = online.get(robot.id);
  const card = document.createElement("li");
  card.className = "card " + (state === true ? "online" : state === false ? "offline" : "");

  const info = document.createElement("div");
  info.className = "info";
  const name = document.createElement("span");
  name.className = "name";
  name.textContent = robot.name;
  const status = document.createElement("span");
  status.className = "state";
  status.textContent = state === true ? "En ligne" : state === false ? "Hors ligne" : "Vérification…";
  const battery = state === true && batteries.get(robot.id);
  if (battery) status.textContent += ` · batterie ${batteryLabel(battery)}`;
  info.append(name, status);

  const side = document.createElement("div");
  side.className = "side";
  const action = document.createElement("button");
  action.type = "button";
  if (state === false) {
    action.className = "btn outline";
    action.textContent = "Réessayer";
    action.addEventListener("click", () => { online.delete(robot.id); renderHome(); checkRobot(robot); });
  } else {
    action.className = "btn primary";
    action.textContent = "Piloter";
    action.addEventListener("click", () => { location.hash = `#/robot/${robot.id}`; });
  }
  side.append(action);
  if (!robot.local) {
    const remove = document.createElement("button");
    remove.type = "button";
    remove.className = "btn link";
    remove.textContent = "Retirer";
    remove.addEventListener("click", () => removeRobot(robot));
    side.append(remove);
  }

  card.append(info, side);
  return card;
}

async function removeRobot(robot) {
  if (!confirm(`Retirer « ${robot.name} » de la liste ?`)) return;
  await localFetch(`/api/robots/${robot.id}`, { method: "DELETE" });
  online.delete(robot.id);
  await loadRobots();
}

setInterval(() => {
  if (!homeView.hidden && !dialog.open && !loginDialog.open) robots.forEach(checkRobot);
}, HOME_REFRESH_MS);

// ---------------------------------------------------------------- navigation

function route() {
  const match = location.hash.match(/^#\/robot\/(.+)$/);
  const robot = match && robots.find((candidate) => candidate.id === match[1]);
  if (robot) {
    homeView.hidden = true;
    pilotView.hidden = false;
    startPiloting(robot);
  } else {
    stopPiloting();
    pilotView.hidden = true;
    homeView.hidden = false;
    robots.forEach(checkRobot);
  }
}
addEventListener("hashchange", route);

// ---------------------------------------------------------------- robot piloté

let current = null;
// Incrémenté à chaque changement de robot : les connexions et les nouvelles
// tentatives lancées pour le robot précédent s'abandonnent d'elles-mêmes.
let session = 0;
let ws = null;
let pc = null;
let linkUp = false;
let videoUp = false;
let latencyMs = null;
let battery = null;
let stopped = false;

async function startPiloting(robot) {
  stopPiloting();
  const mine = session;
  $("pilot-name").textContent = robot.name;
  // Un robot protégé demande son mot de passe et son code avant tout.
  let allowed = false;
  try {
    allowed = (await hasAccess(robot)) || (await unlock(robot));
  } catch {
    allowed = true; // injoignable : l'écran de pilotage l'affichera hors ligne
  }
  if (mine !== session) return;
  if (!allowed) { location.hash = "#/"; return; }
  current = robot;
  connectControl(session);
  startVideo(session);
}

function stopPiloting() {
  stopNow();
  session += 1;
  if (ws) { ws.onclose = null; ws.close(); ws = null; }
  if (pc) { pc.onconnectionstatechange = null; pc.close(); pc = null; }
  video.srcObject = null;
  current = null;
  linkUp = false;
  videoUp = false;
  latencyMs = null;
  battery = null;
  stopped = false;
  renderStatus();
}

function renderStatus() {
  noVideo.hidden = videoUp;
  $("stopped").hidden = !linkUp || !stopped;
  batteryPill.hidden = !linkUp || !battery;
  if (linkUp && battery) {
    batteryPill.textContent = `Batterie ${batteryLabel(battery)}`;
    batteryPill.classList.toggle("low", battery.low);
    const details = `${battery.volts.toFixed(1)} V, ${Math.abs(battery.amps).toFixed(1)} A`;
    batteryPill.title = battery.minutesLeft === null ? details : `${details}, environ ${battery.minutesLeft} min restantes`;
  }
  statusPill.classList.toggle("off", !linkUp);
  if (!linkUp) { statusPill.textContent = "Hors ligne"; return; }
  const label = videoUp ? "En direct" : "En ligne";
  statusPill.textContent = latencyMs === null ? label : `${label} · ${latencyMs} ms`;
}

// ---------------------------------------------------------------- commande

let target = { x: 0, y: 0 };
let wasMoving = false;

function connectControl(forSession) {
  if (forSession !== session) return;
  const robot = current;
  const scheme = location.protocol === "https:" ? "wss" : "ws";
  const token = tokenOf(robot);
  const query = token ? `?token=${encodeURIComponent(token)}` : "";
  const socket = new WebSocket(`${scheme}://${authorityOf(robot)}/ws${query}`);
  ws = socket;
  let opened = false;
  socket.onopen = () => { opened = true; linkUp = true; renderStatus(); };
  socket.onmessage = (event) => {
    const msg = JSON.parse(event.data);
    if (msg.t === "pong") {
      latencyMs = Math.round(performance.now() - msg.ts);
      battery = msg.battery || null;
      stopped = Boolean(msg.stopped);
      renderStatus();
    }
  };
  socket.onclose = () => {
    linkUp = false;
    latencyMs = null;
    battery = null;
    renderStatus();
    setTimeout(async () => {
      if (forSession !== session) return;
      // Un refus immédiat peut venir d'une session expirée ou révoquée.
      if (!opened && !(await hasAccess(robot).catch(() => true))) { startPiloting(robot); return; }
      connectControl(forSession);
    }, 1000);
  };
}

$("rearm").addEventListener("click", () => send({ t: "rearm" }));

function send(message) {
  if (ws && ws.readyState === WebSocket.OPEN) ws.send(JSON.stringify(message));
}

// Tant que le joystick est actif, la consigne est renvoyée en continu : si la
// page ou le réseau se fige, le serveur ne reçoit plus rien et coupe les moteurs.
setInterval(() => {
  const moving = target.x !== 0 || target.y !== 0;
  if (moving) send({ t: "drive", x: target.x, y: target.y });
  else if (wasMoving) send({ t: "stop" });
  wasMoving = moving;
}, SEND_INTERVAL_MS);

setInterval(() => send({ t: "ping", ts: performance.now() }), 2000);

function stopNow() {
  target = { x: 0, y: 0 };
  wasMoving = false;
  keys.clear();
  moveKnob(0, 0);
  send({ t: "stop" });
}

// ---------------------------------------------------------------- joystick

function moveKnob(x, y) {
  const reach = joystick.clientWidth / 2 - knob.clientWidth / 2;
  knob.style.transform = `translate(${x * reach}px, ${-y * reach}px)`;
}

function onPointer(event) {
  const rect = joystick.getBoundingClientRect();
  const radius = rect.width / 2;
  let x = (event.clientX - rect.left - radius) / radius;
  let y = -(event.clientY - rect.top - radius) / radius;
  const length = Math.hypot(x, y);
  if (length > 1) { x /= length; y /= length; }
  if (length < 0.12) { x = 0; y = 0; } // zone morte
  target = { x, y };
  moveKnob(x, y);
}

joystick.addEventListener("pointerdown", (event) => {
  joystick.setPointerCapture(event.pointerId);
  onPointer(event);
});
joystick.addEventListener("pointermove", (event) => {
  if (joystick.hasPointerCapture(event.pointerId)) onPointer(event);
});
for (const type of ["pointerup", "pointercancel", "lostpointercapture"]) {
  joystick.addEventListener(type, stopNow);
}

// ---------------------------------------------------------------- clavier

// event.code désigne la position physique : KeyW/A/S/D = ZQSD sur un AZERTY.
const KEYS = {
  ArrowUp: [0, 1], KeyW: [0, 1],
  ArrowDown: [0, -1], KeyS: [0, -1],
  ArrowLeft: [-1, 0], KeyA: [-1, 0],
  ArrowRight: [1, 0], KeyD: [1, 0],
};
const keys = new Set();

function applyKeys() {
  let x = 0, y = 0;
  for (const code of keys) { x += KEYS[code][0]; y += KEYS[code][1]; }
  target = { x: Math.sign(x) * 0.6, y: Math.sign(y) };
  moveKnob(target.x, target.y);
}

addEventListener("keydown", (event) => {
  if (pilotView.hidden || dialog.open || loginDialog.open) return; // on ne pilote que depuis l'écran de pilotage
  if (event.code === "Space") { event.preventDefault(); stopNow(); return; }
  if (!(event.code in KEYS)) return;
  event.preventDefault();
  keys.add(event.code);
  applyKeys();
});
addEventListener("keyup", (event) => {
  if (keys.delete(event.code)) applyKeys();
});

$("stop").addEventListener("click", stopNow);
addEventListener("blur", stopNow);
document.addEventListener("visibilitychange", () => { if (document.hidden) stopNow(); });

// ---------------------------------------------------------------- vidéo (WebRTC / WHEP)

function iceGathered(peer, timeoutMs) {
  return new Promise((resolve) => {
    if (peer.iceGatheringState === "complete") return resolve();
    const timer = setTimeout(resolve, timeoutMs);
    peer.addEventListener("icegatheringstatechange", () => {
      if (peer.iceGatheringState === "complete") { clearTimeout(timer); resolve(); }
    });
  });
}

async function startVideo(forSession) {
  if (forSession !== session) return;
  const robot = current;
  const peer = new RTCPeerConnection();
  pc = peer;
  const retry = () => {
    peer.onconnectionstatechange = null;
    peer.close();
    if (forSession !== session) return;
    videoUp = false;
    renderStatus();
    setTimeout(() => startVideo(forSession), 2000);
  };
  try {
    const config = await fetchJson(configUrl(robot));
    const token = tokenOf(robot);
    const query = token ? `?token=${encodeURIComponent(token)}` : "";
    const url = `${location.protocol}//${hostOf(robot)}:${config.videoPort}/${config.videoPath}/whep${query}`;
    peer.addTransceiver("video", { direction: "recvonly" });
    peer.ontrack = (event) => {
      if (forSession !== session) return;
      video.srcObject = event.streams[0];
      videoUp = true;
      renderStatus();
    };
    peer.onconnectionstatechange = () => {
      if (["failed", "disconnected", "closed"].includes(peer.connectionState)) retry();
    };
    await peer.setLocalDescription(await peer.createOffer());
    await iceGathered(peer, 2000);
    const response = await fetch(url, {
      method: "POST",
      headers: { "Content-Type": "application/sdp" },
      body: peer.localDescription.sdp,
    });
    if (!response.ok) throw new Error(`WHEP ${response.status}`);
    await peer.setRemoteDescription({ type: "answer", sdp: await response.text() });
  } catch (error) {
    if (forSession === session) console.warn("vidéo :", error);
    retry();
  }
}

// ---------------------------------------------------------------- ajout d'un robot

const addForm = $("add-form");
const addError = $("add-error");

addForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  addError.textContent = "";
  $("add-submit").disabled = true;
  try {
    // Accepte « machine », « machine:port » ou une URL collée telle quelle.
    const typed = $("add-host").value.trim().replace(/^https?:\/\//, "").replace(/\/.*$/, "");
    const [host, portText] = typed.split(":");
    const port = portText ? Number(portText) : DEFAULT_PORT;

    // Le robot doit répondre avant d'être enregistré : cela évite les fautes
    // de frappe et permet de reprendre le nom qu'il s'est lui-même donné.
    let remote;
    try {
      remote = await fetchJson(`${location.protocol}//${host}:${port}/api/config`);
    } catch {
      throw new Error("Robot injoignable à cette adresse. Est-il allumé et connecté au même réseau ?");
    }

    const response = await localFetch("/api/robots", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ name: $("add-name").value.trim() || remote.name, host, port }),
    });
    const body = await response.json();
    if (!response.ok) throw new Error(body.error);

    addForm.reset();
    dialog.close();
    await loadRobots();
  } catch (error) {
    addError.textContent = error.message;
  } finally {
    $("add-submit").disabled = false;
  }
});

$("add-host").addEventListener("input", () => { addError.textContent = ""; });
$("add-open").addEventListener("click", () => { addError.textContent = ""; dialog.showModal(); });
$("add-close").addEventListener("click", () => dialog.close());

// ---------------------------------------------------------------- démarrage

async function start() {
  const config = await fetchJson("/api/config");
  document.title = config.name;
  $("open-warning").hidden = config.authRequired;
  await loadRobots(); // demande la connexion si le robot est protégé
  $("logout").hidden = !config.authRequired;
  route();
}
start();
