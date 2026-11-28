"use strict";

const SEND_INTERVAL_MS = 100; // doit rester bien inférieur au délai de sécurité du serveur

const $ = (id) => document.getElementById(id);
const linkPill = $("link");
const videoPill = $("video-state");
const video = $("video");
const noVideo = $("no-video");
const joystick = $("joystick");
const knob = $("knob");

// ---------------------------------------------------------------- commande

let ws = null;
let target = { x: 0, y: 0 };
let wasMoving = false;

function connectControl() {
  const scheme = location.protocol === "https:" ? "wss" : "ws";
  ws = new WebSocket(`${scheme}://${location.host}/ws`);
  ws.onopen = () => setPill(linkPill, true, "en ligne");
  ws.onmessage = (event) => {
    const msg = JSON.parse(event.data);
    if (msg.t === "pong") {
      setPill(linkPill, true, `en ligne · ${Math.round(performance.now() - msg.ts)} ms`);
    }
  };
  ws.onclose = () => {
    setPill(linkPill, false, "hors ligne");
    setTimeout(connectControl, 1000);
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

function iceGathered(pc, timeoutMs) {
  return new Promise((resolve) => {
    if (pc.iceGatheringState === "complete") return resolve();
    const timer = setTimeout(resolve, timeoutMs);
    pc.addEventListener("icegatheringstatechange", () => {
      if (pc.iceGatheringState === "complete") { clearTimeout(timer); resolve(); }
    });
  });
}

async function startVideo(url) {
  const pc = new RTCPeerConnection();
  const retry = () => {
    pc.close();
    setPill(videoPill, false, "vidéo");
    noVideo.classList.remove("hidden");
    setTimeout(() => startVideo(url), 2000);
  };
  try {
    pc.addTransceiver("video", { direction: "recvonly" });
    pc.ontrack = (event) => {
      video.srcObject = event.streams[0];
      noVideo.classList.add("hidden");
      setPill(videoPill, true, "vidéo");
    };
    pc.onconnectionstatechange = () => {
      if (["failed", "disconnected", "closed"].includes(pc.connectionState)) retry();
    };
    await pc.setLocalDescription(await pc.createOffer());
    await iceGathered(pc, 2000);
    const response = await fetch(url, {
      method: "POST",
      headers: { "Content-Type": "application/sdp" },
      body: pc.localDescription.sdp,
    });
    if (!response.ok) throw new Error(`WHEP ${response.status}`);
    await pc.setRemoteDescription({ type: "answer", sdp: await response.text() });
  } catch (error) {
    console.warn("vidéo :", error);
    pc.onconnectionstatechange = null;
    retry();
  }
}

async function main() {
  connectControl();
  const config = await (await fetch("/api/config")).json();
  startVideo(`${location.protocol}//${location.hostname}:${config.videoPort}/${config.videoPath}/whep`);
}

main();
