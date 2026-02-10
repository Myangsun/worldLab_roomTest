import * as THREE from "https://cdnjs.cloudflare.com/ajax/libs/three.js/0.178.0/three.module.js";
import { OrbitControls } from "https://cdn.jsdelivr.net/npm/three@0.178.0/examples/jsm/controls/OrbitControls.js";
import { SplatMesh } from "@sparkjsdev/spark";

const viewer = document.getElementById("viewer");
const cameraInfo = document.getElementById("cameraInfo");
const selectedA = document.getElementById("selectedA");
const selectedB = document.getElementById("selectedB");
const roomSelect = document.getElementById("roomSelect");
const loadRoomBtn = document.getElementById("loadRoom");
const splatSelect = document.getElementById("splatSelect");
const loadBtn = document.getElementById("loadBtn");
const fileInput = document.getElementById("fileInput");
const setA = document.getElementById("setA");
const setB = document.getElementById("setB");
const statusEl = document.getElementById("status");
const diagnosticsEl = document.getElementById("diagnostics");
const saveViewsBtn = document.getElementById("saveViews");

let initialAzimuth = NaN;
let initialPitch = NaN;
let hasInitialAngles = false;
let currentRoom = roomSelect?.value || "room1";

const renderer = new THREE.WebGLRenderer({ antialias: true });
renderer.setSize(viewer.clientWidth, viewer.clientHeight);
renderer.setPixelRatio(window.devicePixelRatio);
viewer.appendChild(renderer.domElement);

const scene = new THREE.Scene();
scene.background = new THREE.Color(0x101010);

const camera = new THREE.PerspectiveCamera(
  60,
  viewer.clientWidth / viewer.clientHeight,
  0.1,
  1000,
);
camera.position.set(0, 0, 4);

const controls = new OrbitControls(camera, renderer.domElement);
controls.enableDamping = true;
controls.target.set(0, 0, 0);

let splat = null;

function setStatus(message) {
  if (statusEl) {
    statusEl.textContent = `status: ${message}`;
  }
}

function setDiagnostics(message) {
  if (diagnosticsEl) {
    diagnosticsEl.textContent = `diagnostics: ${message}`;
  }
}

function clearSplat() {
  if (splat) {
    scene.remove(splat);
    splat.dispose();
    splat = null;
  }
}

function fitCameraToSplat(mesh) {
  const box = mesh.getBoundingBox?.() || new THREE.Box3().setFromObject(mesh);
  const size = box.getSize(new THREE.Vector3());
  const center = box.getCenter(new THREE.Vector3());

  const maxDim = Math.max(size.x, size.y, size.z, 1);
  const fov = camera.fov * (Math.PI / 180);
  const distance = maxDim / (2 * Math.tan(fov / 2));

  camera.position.set(center.x, center.y, center.z + distance * 1.2);
  controls.target.copy(center);
  if (hasInitialAngles) {
    applyCameraAngles(center, distance * 1.2, initialAzimuth, initialPitch);
  }
  controls.update();
}

function applyCameraAngles(target, radius, azimuthDeg, pitchDeg) {
  const theta = THREE.MathUtils.degToRad(azimuthDeg);
  const phi = THREE.MathUtils.degToRad(90 - pitchDeg);
  const x = radius * Math.sin(phi) * Math.sin(theta);
  const y = radius * Math.cos(phi);
  const z = radius * Math.sin(phi) * Math.cos(theta);
  camera.position.set(target.x + x, target.y + y, target.z + z);
}

async function loadSplatFromUrl(url) {
  setStatus("loading (url)...");
  setDiagnostics("fetching...");
  clearSplat();
  try {
    const resp = await fetch(url, { method: "GET" });
    if (!resp.ok) {
      setStatus("failed to load");
      setDiagnostics(`fetch ${resp.status} ${resp.statusText}`);
      return;
    }
    setDiagnostics("fetch ok");
    splat = new SplatMesh({ url });
    scene.add(splat);
    await splat.initialized;
    splat.rotation.x = Math.PI;
    fitCameraToSplat(splat);
    setStatus("loaded");
    setDiagnostics("splat initialized");
  } catch (error) {
    console.error("Failed to load splat from url", error);
    setStatus("failed to load (see console)");
    setDiagnostics("error in console");
  }
}

async function loadSplatFromFile(file) {
  setStatus("loading (file)...");
  try {
    const bytes = await file.arrayBuffer();
    clearSplat();
    splat = new SplatMesh({ fileBytes: bytes });
    scene.add(splat);
    await splat.initialized;
    splat.rotation.x = Math.PI;
    fitCameraToSplat(splat);
    setStatus("loaded");
  } catch (error) {
    console.error("Failed to load splat from file", error);
    setStatus("failed to load (see console)");
  }
}

function updateCameraInfo() {
  const offset = new THREE.Vector3().subVectors(
    camera.position,
    controls.target,
  );
  const spherical = new THREE.Spherical().setFromVector3(offset);
  const azimuth = THREE.MathUtils.radToDeg(spherical.theta);
  const pitch = 90 - THREE.MathUtils.radToDeg(spherical.phi);
  cameraInfo.textContent = `azimuth: ${azimuth.toFixed(1)}, pitch: ${pitch.toFixed(
    1,
  )}, fov: ${camera.fov.toFixed(1)}`;
}

const picked = { A: null, B: null };

function formatVec3(vec) {
  return `${vec.x.toFixed(3)},${vec.y.toFixed(3)},${vec.z.toFixed(3)}`;
}

function captureCameraState() {
  const offset = new THREE.Vector3().subVectors(
    camera.position,
    controls.target,
  );
  const spherical = new THREE.Spherical().setFromVector3(offset);
  return {
    azimuth: THREE.MathUtils.radToDeg(spherical.theta),
    pitch: 90 - THREE.MathUtils.radToDeg(spherical.phi),
    position: camera.position.clone(),
    target: controls.target.clone(),
  };
}

function applyCameraState(state) {
  camera.position.copy(state.position);
  controls.target.copy(state.target);
  controls.update();
}

function saveCurrentFrame(filename) {
  renderer.render(scene, camera);
  const dataUrl = renderer.domElement.toDataURL("image/png");
  const link = document.createElement("a");
  link.href = dataUrl;
  link.download = filename;
  document.body.appendChild(link);
  link.click();
  document.body.removeChild(link);
}

function updateSelection() {
  selectedA.textContent = picked.A
    ? `A: ${picked.A.azimuth.toFixed(1)}°, pitch ${picked.A.pitch.toFixed(1)}°, pos ${formatVec3(
        picked.A.position,
      )}`
    : "A: none";
  selectedB.textContent = picked.B
    ? `B: ${picked.B.azimuth.toFixed(1)}°, pitch ${picked.B.pitch.toFixed(1)}°, pos ${formatVec3(
        picked.B.position,
      )}`
    : "B: none";

  if (picked.A && picked.B) {
    saveViewsBtn.disabled = false;
  } else {
    saveViewsBtn.disabled = true;
  }
}

setA.addEventListener("click", () => {
  picked.A = captureCameraState();
  updateSelection();
});

setB.addEventListener("click", () => {
  picked.B = captureCameraState();
  updateSelection();
});

loadBtn.addEventListener("click", () => {
  loadSplatFromUrl(getSplatUrl());
});

saveViewsBtn.addEventListener("click", () => {
  if (!(picked.A && picked.B)) {
    setStatus("pick two views first");
    return;
  }
  applyCameraState(picked.A);
  saveCurrentFrame(`${currentRoom}_view_A.png`);
  applyCameraState(picked.B);
  saveCurrentFrame(`${currentRoom}_view_B.png`);
  setStatus("views saved");
});

fileInput.addEventListener("change", (event) => {
  const file = event.target.files?.[0];
  if (!file) return;
  loadSplatFromFile(file);
});

window.addEventListener("resize", () => {
  renderer.setSize(viewer.clientWidth, viewer.clientHeight);
  camera.aspect = viewer.clientWidth / viewer.clientHeight;
  camera.updateProjectionMatrix();
});

function animate() {
  requestAnimationFrame(animate);
  controls.update();
  updateCameraInfo();
  renderer.render(scene, camera);
}

animate();

setDiagnostics("ready");

async function loadViewerConfig() {
  try {
    const resp = await fetch(`/out/${currentRoom}/viewer_config.json`, {
      method: "GET",
    });
    if (!resp.ok) {
      setDiagnostics(`config ${resp.status} ${resp.statusText}`);
      return;
    }
    const data = await resp.json();
    if (Number.isFinite(data.initial_azimuth)) {
      initialAzimuth = data.initial_azimuth;
    }
    if (Number.isFinite(data.initial_pitch)) {
      initialPitch = data.initial_pitch;
    }
    hasInitialAngles =
      Number.isFinite(initialAzimuth) && Number.isFinite(initialPitch);
    setDiagnostics(`config loaded (${currentRoom})`);
  } catch (error) {
    setDiagnostics(`config error: ${error?.message || error}`);
  }
}

loadViewerConfig();

function getSplatUrl() {
  const fileName = splatSelect.value;
  return `/out/${currentRoom}/assets/${fileName}`;
}

function updateCommandForRoom() {
  if (!(picked.A && picked.B)) {
    return;
  }
}

loadRoomBtn.addEventListener("click", () => {
  currentRoom = roomSelect.value;
  setDiagnostics(`room set: ${currentRoom}`);
  loadViewerConfig();
  loadSplatFromUrl(getSplatUrl());
  updateCommandForRoom();
});
