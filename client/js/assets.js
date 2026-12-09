// Tải asset. Thiếu file thì trả về null để code dùng hình khối thay thế.
import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';

const texLoader = new THREE.TextureLoader();
const gltfLoader = new GLTFLoader();

export function loadTexture(url, repeat = 1) {
  return new Promise((resolve) => {
    texLoader.load(url, (tex) => {
      tex.colorSpace = THREE.SRGBColorSpace;
      tex.wrapS = tex.wrapT = THREE.RepeatWrapping;
      tex.repeat.set(repeat, repeat);
      resolve(tex);
    }, undefined, () => resolve(null));
  });
}

export function loadModel(url) {
  return new Promise((resolve) => {
    gltfLoader.load(url, (gltf) => {
      gltf.scene.traverse((o) => { if (o.isMesh) { o.castShadow = true; o.receiveShadow = true; } });
      resolve(gltf.scene);
    }, undefined, () => resolve(null));
  });
}
