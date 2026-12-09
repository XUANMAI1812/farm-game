import * as THREE from 'three';
import { Player } from './player.js';
import { loadTexture } from './assets.js';
import { loadLang, applyDom } from './i18n.js';

await loadLang();   // tải lang/en.json (hoặc ?lang=...)
applyDom();         // dịch các chữ trong index.html

const renderer = new THREE.WebGLRenderer({ antialias: true });
renderer.setSize(innerWidth, innerHeight);
renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
renderer.shadowMap.enabled = true;
document.body.appendChild(renderer.domElement);

const scene = new THREE.Scene();
scene.background = new THREE.Color(0x87ceeb);
scene.fog = new THREE.Fog(0x87ceeb, 30, 80);
const camera = new THREE.PerspectiveCamera(75, innerWidth / innerHeight, 0.1, 200);

scene.add(new THREE.HemisphereLight(0xffffff, 0x556b2f, 0.8));
const sun = new THREE.DirectionalLight(0xffffff, 1.6);
sun.position.set(20, 30, 10);
sun.castShadow = true;
Object.assign(sun.shadow.camera, { left: -30, right: 30, top: 30, bottom: -30 });
sun.shadow.mapSize.set(2048, 2048);
scene.add(sun);

const grassTex = await loadTexture('assets/textures/grass.png', 32);   // 1 lần lặp = 2 m
const ground = new THREE.Mesh(new THREE.PlaneGeometry(64, 64),
  new THREE.MeshStandardMaterial({ map: grassTex, color: grassTex ? 0xffffff : 0x6aa84f }));
ground.rotation.x = -Math.PI / 2;
ground.receiveShadow = true;
scene.add(ground);

const player = new Player(camera, renderer.domElement);

addEventListener('resize', () => {
  camera.aspect = innerWidth / innerHeight;
  camera.updateProjectionMatrix();
  renderer.setSize(innerWidth, innerHeight);
});

const startEl = document.getElementById('start');
document.getElementById('play').onclick = () => player.controls.lock();
player.controls.addEventListener('lock', () => { startEl.style.display = 'none'; });
player.controls.addEventListener('unlock', () => { startEl.style.display = 'flex'; });

const clock = new THREE.Clock();
renderer.setAnimationLoop(() => {
  const dt = Math.min(clock.getDelta(), 0.1);
  player.update(dt);
  renderer.render(scene, camera);
});
