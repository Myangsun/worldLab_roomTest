import * as THREE from "https://unpkg.com/three@0.160.0/build/three.module.js";
import { OrbitControls } from "https://unpkg.com/three@0.160.0/examples/jsm/controls/OrbitControls.js";
import { GLTFLoader } from "https://unpkg.com/three@0.160.0/examples/jsm/loaders/GLTFLoader.js";

const viewer = document.getElementById("viewer");
const cameraInfo = document.getElementById("cameraInfo");
const selectedA = document.getElementById("selectedA");
const selectedB = document.getElementById("selectedB");
const command = document.getElementById("command");
const meshPathInput = document.getElementById("meshPath");
const loadBtn = document.getElementById("loadBtn");
const fileInput = document.getElementById("fileInput");
const setA = document.getElementById("setA");
const setB = document.getElementById("setB");

const renderer = new THREE.WebGLRenderer({ antialias: true });
renderer.setSize(viewer.clientWidth, viewer.clientHeight);
renderer.setPixelRatio(window.devicePixelRatio);
viewer.appendChild(renderer.domElement);

const scene = new THREE.Scene();
scene.background = new THREE.Color(0x111111);

const camera = new THREE.PerspectiveCamera(
  60,
  viewer.clientWidth / viewer.clientHeight,
  0.1,
  1000,
);
camera.position.set(0, 1.6, 4);

const controls = new OrbitControls(camera, renderer.domElement);
controls.enableDamping = true;
controls.target.set(0, 1, 0);

const light = new THREE.HemisphereLight(0xffffff, 0x444444, 1.2);
scene.add(light);

const grid = new THREE.GridHelper(10, 10, 0x333333, 0x222222);
scene.add(grid);

const loader = new GLTFLoader();
let currentObject = null;

function clearScene() {
  if (currentObject) {
    scene.remove(currentObject);
    currentObject.traverse((child) => {
      if (child.isMesh) {
        child.geometry.dispose();
        if (child.material) {
          if (Array.isArray(child.material)) {
            child.material.forEach((mat) => mat.dispose());
          } else {
            child.material.dispose();
          }
        }
      }
    });
    currentObject = null;
  }
}

function fitCameraToObject(object) {
  const box = new THREE.Box3().setFromObject(object);
  const size = box.getSize(new THREE.Vector3());
  const center = box.getCenter(new THREE.Vector3());

  const maxDim = Math.max(size.x, size.y, size.z);
  const fov = camera.fov * (Math.PI / 180);
  const distance = maxDim / (2 * Math.tan(fov / 2));

  camera.position.set(
    center.x,
    center.y + size.y * 0.2,
    center.z + distance * 1.2,
  );
  controls.target.copy(center);
  controls.update();
}

function loadMesh(url) {
  clearScene();
  loader.load(
    url,
    (gltf) => {
      currentObject = gltf.scene;
      scene.add(gltf.scene);
      fitCameraToObject(gltf.scene);
    },
    undefined,
    (error) => {
      console.error("Failed to load mesh", error);
    },
  );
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

function updateSelection() {
  selectedA.textContent = picked.A
    ? `A: ${picked.A.azimuth.toFixed(1)}°, pitch ${picked.A.pitch.toFixed(1)}°`
    : "A: none";
  selectedB.textContent = picked.B
    ? `B: ${picked.B.azimuth.toFixed(1)}°, pitch ${picked.B.pitch.toFixed(1)}°`
    : "B: none";

  if (picked.A && picked.B) {
    command.textContent = `--azimuths ${picked.A.azimuth.toFixed(
      1,
    )},${picked.B.azimuth.toFixed(1)} --pitch ${picked.A.pitch.toFixed(1)}`;
  } else {
    command.textContent = "--azimuths ... --pitch ...";
  }
}

setA.addEventListener("click", () => {
  const offset = new THREE.Vector3().subVectors(
    camera.position,
    controls.target,
  );
  const spherical = new THREE.Spherical().setFromVector3(offset);
  picked.A = {
    azimuth: THREE.MathUtils.radToDeg(spherical.theta),
    pitch: 90 - THREE.MathUtils.radToDeg(spherical.phi),
  };
  updateSelection();
});

setB.addEventListener("click", () => {
  const offset = new THREE.Vector3().subVectors(
    camera.position,
    controls.target,
  );
  const spherical = new THREE.Spherical().setFromVector3(offset);
  picked.B = {
    azimuth: THREE.MathUtils.radToDeg(spherical.theta),
    pitch: 90 - THREE.MathUtils.radToDeg(spherical.phi),
  };
  updateSelection();
});

loadBtn.addEventListener("click", () => {
  loadMesh(meshPathInput.value);
});

fileInput.addEventListener("change", (event) => {
  const file = event.target.files?.[0];
  if (!file) return;
  const url = URL.createObjectURL(file);
  loadMesh(url);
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
