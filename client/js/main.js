import * as THREE from 'three';
import { Player } from './player.js';
import { loadTexture } from './assets.js';
import { Net, serverUrl } from './net.js';
import { WorldView } from './world.js';
import { TOOLS } from './tools.js';
import { loadLang, t, applyDom } from './i18n.js';
import { ViewModel } from './viewmodel.js';

const PROTOCOL_VERSION = 2;   // khớp config.PROTOCOL_VERSION ở server

await loadLang();
applyDom();
const manifest = await (await fetch('assets/manifest.json')).json();

// ---------- Cảnh 3D ----------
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

const grassTex = await loadTexture('assets/' + manifest.textures.grass, 32);   // 1 lần lặp = 2 m
const ground = new THREE.Mesh(new THREE.PlaneGeometry(64, 64),
  new THREE.MeshStandardMaterial({ map: grassTex, color: grassTex ? 0xffffff : 0x6aa84f }));
ground.rotation.x = -Math.PI / 2;
ground.receiveShadow = true;
scene.add(ground);

const world = new WorldView(scene);
await world.load(manifest);

const player = new Player(camera, renderer.domElement);
scene.add(camera);                               // camera phải nằm trong scene thì dụng cụ gắn vào nó mới hiện
const viewModel = new ViewModel(camera);
await viewModel.load(manifest, TOOLS);

addEventListener('resize', () => {
  camera.aspect = innerWidth / innerHeight;
  camera.updateProjectionMatrix();
  renderer.setSize(innerWidth, innerHeight);
});

// ---------- Giao diện ----------
const startEl = document.getElementById('start');
const hud = document.getElementById('hud');
const msgEl = document.getElementById('msg');
const bar = document.getElementById('toolbar');
let msgTimer;
function showMsg(text, ms = 1500) {
  msgEl.textContent = text;
  clearTimeout(msgTimer);
  msgTimer = setTimeout(() => { msgEl.textContent = ''; }, ms);
}

let tool = 0;
TOOLS.forEach((tl, i) => {
  const d = document.createElement('div');
  d.className = 'slot';
  d.textContent = `${i + 1} ${t('tool.' + tl.id)}`;
  d.style.backgroundImage = `url(assets/icons/${tl.icon}.png)`;
  bar.appendChild(d);
});
function selectTool(i) {
  tool = i;
  viewModel.select(TOOLS[i].id);
  [...bar.children].forEach((c, j) => c.classList.toggle('active', j === i));
}
selectTool(0);

// ---------- Mạng: mỗi loại tin nhắn một hàm ----------
let net = null, myId = null, inv = {}, money = 0, rtt = 0, online = 0, weather = {};
let roomCode = '', objects = [], fatal = false;
const TOKEN_KEY = 'farm_token';           // token khách lưu trong trình duyệt, giữ túi đồ giữa các lần chơi
const params = new URLSearchParams(location.search);
document.getElementById('room').value = (params.get('room') || '').toUpperCase();

const handlers = {
  welcome(m) {
    myId = m.id;
    roomCode = m.room;
    localStorage.setItem(TOKEN_KEY, m.token);
    params.set('room', m.room);                           // link trên thanh địa chỉ = link mời bạn bè
    history.replaceState(null, '', `${location.pathname}?${params}`);
    inv = m.inv;
    money = m.money;
    objects = m.world.objects;
    world.setObjects(objects);
    camera.position.set(m.spawn.x, 1.7, m.spawn.z);   // server chọn chỗ xuất hiện
    m.world.tiles.forEach((tile) => world.setTile(tile));
    world.setAnimals(m.world.animals);
    weather = m.world.weather;
    world.setWeather(weather);
  },
  state(m) {
    online = m.players.length;
    world.setPlayers(m.players, myId);
    world.setAnimals(m.animals);
  },
  tiles(m) { m.list.forEach((tile) => world.setTile(tile)); },
  weather(m) { weather = m.weather; world.setWeather(weather); },
  inv(m) { inv = m.inv; money = m.money; },
  info(m) { showMsg(t('msg.' + m.code, m.params)); },
  error(m) { fatal = true; showMsg(t('net.' + m.code), 10000); },   // lỗi khiến server đóng kết nối
  pong(m) { rtt = performance.now() - m.c; },
  close() { if (!fatal) showMsg(t('net.disconnected'), 10000); },
};

function connect(name) {
  net = new Net(serverUrl(), handlers);
  net.ready
    .then(() => net.send({
      t: 'hello', v: PROTOCOL_VERSION, name,
      token: localStorage.getItem(TOKEN_KEY),
      room: document.getElementById('room').value.trim().toUpperCase() || null,
    }))
    .catch(() => showMsg(t('net.cannot_connect')));
}

document.getElementById('play').onclick = () => {
  if (!net) connect(document.getElementById('name').value.trim() || 'Farmer');
  player.controls.lock();
};
player.controls.addEventListener('lock', () => { startEl.style.display = 'none'; });
player.controls.addEventListener('unlock', () => { startEl.style.display = 'flex'; });

// Gửi vị trí 10 lần/giây, đo ping mỗi 2 giây
setInterval(() => {
  if (!net || !myId) return;
  const p = camera.position;
  net.send({ t: 'move', x: +p.x.toFixed(2), y: +p.y.toFixed(2), z: +p.z.toFixed(2), ry: +player.yaw().toFixed(3) });
}, 100);
setInterval(() => net?.send({ t: 'ping', c: performance.now() }), 2000);

// ---------- Nhắm và tương tác ----------
const ray = new THREE.Raycaster();
ray.far = 3.5;                                   // khớp REACH ở server
const CENTER = new THREE.Vector2(0, 0);
const marker = new THREE.Mesh(new THREE.BoxGeometry(1, 0.05, 1),
  new THREE.MeshBasicMaterial({ color: 0xffff00, wireframe: true }));
scene.add(marker);
let aimTile = null, aimAnimal = null;

function updateAim() {
  ray.setFromCamera(CENTER, camera);
  aimAnimal = null;
  const hitA = ray.intersectObjects([...world.animals.values()].map((o) => o.mesh), true)[0];
  if (hitA) {
    let o = hitA.object;
    while (o && !o.userData.animalId) o = o.parent;
    aimAnimal = o ? o.userData.animalId : null;
  }
  const hitG = ray.intersectObject(ground)[0];
  aimTile = hitG ? { x: Math.floor(hitG.point.x), z: Math.floor(hitG.point.z) } : null;
  marker.visible = !!aimTile && !aimAnimal;
  if (aimTile) marker.position.set(aimTile.x + 0.5, 0.03, aimTile.z + 0.5);
}

addEventListener('keydown', (e) => {
  if (!player.locked) return;
  const n = Number(e.key);
  if (n >= 1 && n <= TOOLS.length) selectTool(n - 1);
  if (e.code === 'KeyR') net?.send({ t: 'act', action: 'set_rain', on: !weather.rain });
  if (e.code === 'KeyF') net?.send({ t: 'act', action: 'sell' });
});

addEventListener('mousedown', (e) => {
  if (!player.locked || e.button !== 0 || !net) return;
  const tl = TOOLS[tool];
  viewModel.use();
  if (aimAnimal && tl.animal) net.send({ t: 'act', ...tl.animal, target: aimAnimal });
  else if (aimTile && tl.tile) net.send({ t: 'act', ...tl.tile, x: aimTile.x, z: aimTile.z });
});

function drawHud() {
  const lines = [
    [t('hud.online', { n: online }), t('hud.ping', { ms: Math.round(rtt) }), weather.rain ? t('hud.rain') : t('hud.sunny')].join('   '),
    [roomCode && t('hud.room', { code: roomCode }), t('hud.money', { n: money }),
      ...Object.entries(inv).map(([item, n]) => `${t('item.' + item)}: ${n}`)].filter(Boolean).join('   '),
  ];
  const bin = objects.find((o) => o.kind === 'shipping_bin');
  if (bin && Math.hypot(camera.position.x - bin.x, camera.position.z - bin.z) < 3.5) lines.push(t('hud.sell_hint'));
  const a = aimAnimal && world.animals.get(aimAnimal);
  if (a) {
    lines.push(t('hud.hunger', { animal: a.kind, n: a.hunger }));
    if (a.count) lines.push(t('hud.products', { animal: a.kind, n: a.count }));
  }
  hud.textContent = lines.filter(Boolean).join('\n');
}

// ---------- Vòng lặp khung hình ----------
const clock = new THREE.Clock();
renderer.setAnimationLoop(() => {
  const dt = Math.min(clock.getDelta(), 0.1);
  player.update(dt);
  world.update(dt);
  viewModel.update(dt, player.moving, clock.elapsedTime);
  updateAim();
  drawHud();
  renderer.render(scene, camera);
});
