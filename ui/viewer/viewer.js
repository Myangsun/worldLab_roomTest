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
const meshStatus = document.getElementById("meshStatus");
const copyMeshPathBtn = document.getElementById("copyMeshPath");
const forceMaterialToggle = document.getElementById("forceMaterial");
const wireframeToggle = document.getElementById("wireframe");
const normalizeScaleToggle = document.getElementById("normalizeScale");
const showHelpersToggle = document.getElementById("showHelpers");
const fileInput = document.getElementById("fileInput");
const setA = document.getElementById("setA");
const setB = document.getElementById("setB");
const copyCmdBtn = document.getElementById("copyCmd");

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

const ambient = new THREE.AmbientLight(0xffffff, 0.6);
scene.add(ambient);

const hemi = new THREE.HemisphereLight(0xffffff, 0x444444, 0.8);
scene.add(hemi);

const dirLight = new THREE.DirectionalLight(0xffffff, 1.0);
dirLight.position.set(5, 10, 7);
scene.add(dirLight);

const fillLight = new THREE.DirectionalLight(0xffffff, 0.6);
fillLight.position.set(-5, 5, -7);
scene.add(fillLight);

const grid = new THREE.GridHelper(10, 10, 0x333333, 0x222222);
scene.add(grid);

const loader = new GLTFLoader();
let currentObject = null;
let boxHelper = null;
let axesHelper = null;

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
  if (boxHelper) {
    scene.remove(boxHelper);
    boxHelper = null;
  }
  if (axesHelper) {
    scene.remove(axesHelper);
    axesHelper = null;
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
  if (meshStatus) {
    meshStatus.textContent = "status: loading...";
  }
  clearScene();
  loader.load(
    url,
    (gltf) => {
      currentObject = gltf.scene;
      currentObject.rotation.x = Math.PI;
      currentObject.traverse((child) => {
        if (child.isMesh && child.geometry) {
          if (!child.geometry.attributes.normal) {
            child.geometry.computeVertexNormals();
          }
        }
      });
      currentObject.traverse((child) => {
        if (!child.isMesh) return;
        if (forceMaterialToggle?.checked) {
          child.material = new THREE.MeshStandardMaterial({
            color: 0xdddddd,
            roughness: 0.8,
            metalness: 0.1,
            side: THREE.DoubleSide,
            wireframe: wireframeToggle?.checked ?? false,
          });
          return;
        }
        if (child.material) {
          child.material.wireframe = wireframeToggle?.checked ?? false;
        }
      });
      const bounds = new THREE.Box3().setFromObject(currentObject);
      const size = bounds.getSize(new THREE.Vector3());
      const center = bounds.getCenter(new THREE.Vector3());
      const maxDim = Math.max(size.x, size.y, size.z);
      if ((normalizeScaleToggle?.checked ?? false) && maxDim > 0) {
        const scale = 1 / maxDim;
        currentObject.scale.setScalar(scale);
        currentObject.position.sub(center.multiplyScalar(scale));
      }
      if (showHelpersToggle?.checked) {
        boxHelper = new THREE.Box3Helper(
          new THREE.Box3().setFromObject(currentObject),
          0x00ff00,
        );
        axesHelper = new THREE.AxesHelper(1);
        scene.add(boxHelper);
        scene.add(axesHelper);
      }
      scene.add(gltf.scene);
      fitCameraToObject(gltf.scene);
      if (meshStatus) {
        const meshCount = (() => {
          let count = 0;
          currentObject.traverse((child) => {
            if (child.isMesh) count += 1;
          });
          return count;
        })();
        meshStatus.textContent = `status: loaded (meshes: ${meshCount}, size: ${maxDim.toFixed(
          3,
        )})`;
      }
    },
    undefined,
    (error) => {
      console.error("Failed to load mesh", error);
      if (meshStatus) {
        meshStatus.textContent = "status: failed (see console)";
      }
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

function normalizeCommandText(text) {
  return text.replace(/\s+/g, " ").trim();
}

async function copyToClipboard(text) {
  const value = normalizeCommandText(text);
  if (!value) {
    throw new Error("command is empty");
  }
  if (navigator.clipboard?.writeText) {
    await navigator.clipboard.writeText(value);
    return;
  }
  const temp = document.createElement("textarea");
  temp.value = value;
  temp.setAttribute("readonly", "");
  temp.style.position = "absolute";
  temp.style.left = "-9999px";
  document.body.appendChild(temp);
  temp.select();
  const ok = document.execCommand("copy");
  document.body.removeChild(temp);
  if (!ok) {
    throw new Error("execCommand copy failed");
  }
}

function formatVec3(vec) {
  return `${vec.x.toFixed(3)},${vec.y.toFixed(3)},${vec.z.toFixed(3)}`;
}

function captureCameraState() {
  return {
    azimuth: THREE.MathUtils.radToDeg(
      new THREE.Spherical().setFromVector3(
        new THREE.Vector3().subVectors(camera.position, controls.target),
      ).theta,
    ),
    pitch: 90
      - THREE.MathUtils.radToDeg(
        new THREE.Spherical().setFromVector3(
          new THREE.Vector3().subVectors(camera.position, controls.target),
        ).phi,
      ),
    position: camera.position.clone(),
    target: controls.target.clone(),
  };
}

function inferRoomFromMeshPath(rawPath) {
  if (!rawPath) return null;
  const normalized = rawPath.replace(/\\/g, "/");
  const match = normalized.match(/\/out\/([^/]+)\/assets\//);
  return match ? match[1] : null;
}

function buildCommand(azimuthA, azimuthB, pitch) {
  const room = inferRoomFromMeshPath(meshPathInput.value);
  const hasPositions = picked.A?.position && picked.B?.position;
  if (hasPositions) {
    const positions = `${formatVec3(picked.A.position)};${formatVec3(
      picked.B.position,
    )}`;
    const target = formatVec3(picked.A.target);
    if (room) {
      return `python -m src.pipeline.run --input-dir ./data/${room} --output-dir ./out/${room} --render-only --render-source mesh --camera-positions="${positions}" --camera-target=${target} --azimuths ${azimuthA} ${azimuthB} --pitch ${pitch}`;
    }
    return "python -m src.pipeline.run --input-dir <input_dir> --output-dir <output_dir> --render-only --render-source mesh --camera-positions="
      + `"${positions}" --camera-target=${target} --azimuths ${azimuthA} ${azimuthB} --pitch ${pitch}`;
  }
  if (room) {
    return `python -m src.pipeline.run --input-dir ./data/${room} --output-dir ./out/${room} --render-only --azimuths ${azimuthA} ${azimuthB} --pitch ${pitch}`;
  }
  return "python -m src.pipeline.run --input-dir <input_dir> --output-dir <output_dir> --render-only --azimuths "
    + `${azimuthA} ${azimuthB} --pitch ${pitch}`;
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
    command.textContent = buildCommand(
      picked.A.azimuth.toFixed(1),
      picked.B.azimuth.toFixed(1),
      picked.A.pitch.toFixed(1),
    );
    if (copyCmdBtn) {
      copyCmdBtn.disabled = false;
    }
  } else {
    command.textContent =
      "python -m src.pipeline.run --input-dir <input_dir> --output-dir <output_dir> --render-only --render-source mesh --camera-positions=\"x,y,z;x,y,z\" --camera-target=x,y,z";
    if (copyCmdBtn) {
      copyCmdBtn.disabled = true;
    }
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
  loadMesh(meshPathInput.value);
});

window.addEventListener("load", () => {
  if (meshPathInput?.value) {
    loadMesh(meshPathInput.value);
  }
});

copyMeshPathBtn?.addEventListener("click", async () => {
  try {
    await copyToClipboard(meshPathInput.value);
  } catch (error) {
    console.error("Failed to copy mesh path", error);
  }
});

fileInput.addEventListener("change", (event) => {
  const file = event.target.files?.[0];
  if (!file) return;
  const url = URL.createObjectURL(file);
  loadMesh(url);
});

copyCmdBtn?.addEventListener("click", async () => {
  if (!(picked.A && picked.B)) {
    return;
  }
  try {
    await copyToClipboard(command.textContent);
  } catch (error) {
    console.error("Failed to copy command", error);
  }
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
