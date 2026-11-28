"use strict";

const SEND_INTERVAL_MS = 100; // doit rester bien inférieur au délai de sécurité du serveur
const DEFAULT_PORT = 8080;

const $ = (id) => document.getElementById(id);
const linkPill = $("link");
const videoPill = $("video-state");
const video = $("video");
const noVideo = $("no-video");
const joystick = $("joystick");
const knob = $("knob");
const robotSelect = $("robot-select");
const dialog = $("robots-dialog");

// ---------------------------------------------------------------- robot piloté

let robots = [];
let current = null;
// Incrémenté à chaque changement de robot : les connexions et les nouvelles
// tentatives lancées pour le robot précédent s'abandonnent d'elles-mêmes.
let session = 0;
let ws = null;
let pc = null;

// Le robot « local » est celui qui sert cette page ; les autres sont joints
// directement par leur adresse.
const hostOf = (robot) => (robot.local ? location.hostname : robot.host);
const authorityOf = (robot) => (robot.local ? location.host : `${robot.host}:${robot.port}`);

function selectRobot(robot) {
  stopNow();
  session += 1;
  if (ws) { ws.onclose = null; ws.close(); ws = null; }
  if (pc) { pc.onconnectionstatechange = null; pc.close(); pc = null; }
  video.srcObject = null;
  noVideo.classList.remove("hidden");
  setPill(linkPill, false, "hors ligne");
  setPill(videoPill, false, "vidéo");

  current = robot;
  robotSelect.value = robot.id;
  try { localStorage.setItem("robot", robot.id); } catch { /* stockage indisponible */ }
  connectControl(session);
  startVideo(session);
}

async function loadRobots() {
  robots = await (await fetch("/api/robots")).json();
  robotSelect.replaceChildren(...robots.map((robot) => new Option(robot.name, robot.id)));
  if (current) robotSelect.value = current.id;
  renderRobotList();
}

robotSelect.addEventListener("change", () => {
  selectRobot(robots.find((robot) => robot.id === robotSelect.value));
  robotSelect.blur(); // rend les flèches du clavier au pilotage
});

// ---------------------------------------------------------------- commande

let target = { x: 0, y: 0 };
let wasMoving = false;

function connectControl(forSession) {
  if (forSession !== session) return;
  const scheme = location.protocol === "https:" ? "wss" : "ws";
  const socket = new WebSocket(`${scheme}://${authorityOf(current)}/ws`);
  ws = socket;
  socket.onopen = () => setPill(linkPill, true, "en ligne");
  socket.onmessage = (event) => {
    const msg = JSON.parse(event.data);
    if (msg.t === "pong") {
      setPill(linkPill, true, `en ligne · ${Math.round(performance.now() - msg.ts)} ms`);
    }
  };
  socket.onclose = () => {
    setPill(linkPill, false, "hors ligne");
    setTimeout(() => connectControl(forSession), 1000);
  };
}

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

function setPill(pill, ok, text) {
  pill.classList.toggle("ok", ok);
  pill.classList.toggle("off", !ok);
  pill.textContent = text;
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
  if (dialog.open) return; // on est en train de saisir un robot, pas de piloter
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
    setPill(videoPill, false, "vidéo");
    noVideo.classList.remove("hidden");
    setTimeout(() => startVideo(forSession), 2000);
  };
  try {
    const config = await fetchJson(`${location.protocol}//${authorityOf(robot)}/api/config`);
    const url = `${location.protocol}//${hostOf(robot)}:${config.videoPort}/${config.videoPath}/whep`;
    peer.addTransceiver("video", { direction: "recvonly" });
    peer.ontrack = (event) => {
      if (forSession !== session) return;
      video.srcObject = event.streams[0];
      noVideo.classList.add("hidden");
      setPill(videoPill, true, "vidéo");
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

async function fetchJson(url) {
  const response = await fetch(url, { signal: AbortSignal.timeout(4000) });
  if (!response.ok) throw new Error(`${url} : ${response.status}`);
  return response.json();
}

// ---------------------------------------------------------------- gestion des robots

const addForm = $("add-form");
const addError = $("add-error");

function renderRobotList() {
  $("robot-list").replaceChildren(...robots.map((robot) => {
    const item = document.createElement("li");
    const name = document.createElement("span");
    name.className = "name";
    name.textContent = robot.name;
    const address = document.createElement("small");
    address.textContent = robot.local ? "ce robot" : `${robot.host}:${robot.port}`;
    item.append(name, address);
    if (!robot.local) {
      const remove = document.createElement("button");
      remove.type = "button";
      remove.textContent = "Retirer";
      remove.addEventListener("click", () => removeRobot(robot));
      item.append(remove);
    }
    return item;
  }));
}

async function removeRobot(robot) {
  if (!confirm(`Retirer « ${robot.name} » de la liste ?`)) return;
  await fetch(`/api/robots/${robot.id}`, { method: "DELETE" });
  await loadRobots();
  if (current.id === robot.id) selectRobot(robots[0]);
}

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

    const response = await fetch("/api/robots", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ name: $("add-name").value.trim() || remote.name, host, port }),
    });
    const body = await response.json();
    if (!response.ok) throw new Error(body.error);

    await loadRobots();
    addForm.reset();
    dialog.close();
    selectRobot(robots.find((robot) => robot.id === body.id));
  } catch (error) {
    addError.textContent = error.message;
  } finally {
    $("add-submit").disabled = false;
  }
});

$("add-host").addEventListener("input", () => { addError.textContent = ""; });

$("manage").addEventListener("click", () => {
  stopNow();
  addError.textContent = "";
  dialog.showModal();
});
$("close-dialog").addEventListener("click", () => dialog.close());

// ---------------------------------------------------------------- démarrage

async function main() {
  await loadRobots();
  let remembered = null;
  try { remembered = localStorage.getItem("robot"); } catch { /* stockage indisponible */ }
  selectRobot(robots.find((robot) => robot.id === remembered) || robots[0]);
}

main();
