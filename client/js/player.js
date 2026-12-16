// Điều khiển góc nhìn thứ nhất: chuột xoay, WASD đi, Space nhảy.
import * as THREE from 'three';
import { PointerLockControls } from 'three/addons/controls/PointerLockControls.js';

const SPEED = 4.5;     // m/s
const JUMP = 5.0;      // m/s
const GRAVITY = 15.0;  // m/s²
const EYE = 1.7;       // chiều cao mắt (m)
const LIMIT = 30;      // biên bản đồ (m), khớp MAP_LIMIT ở server

export class Player {
  constructor(camera, dom) {
    this.camera = camera;
    this.controls = new PointerLockControls(camera, dom);
    this.vy = 0;
    this.keys = {};
    camera.position.set(0, EYE, 5);
    addEventListener('keydown', (e) => { this.keys[e.code] = true; });
    addEventListener('keyup', (e) => { this.keys[e.code] = false; });
  }

  get locked() { return this.controls.isLocked; }

  get moving() {
    const k = this.keys;
    return this.locked && !!(k.KeyW || k.KeyA || k.KeyS || k.KeyD);
  }

  yaw() { return new THREE.Euler().setFromQuaternion(this.camera.quaternion, 'YXZ').y; }

  update(dt) {
    if (!this.locked) return;
    const k = this.keys;
    const f = (k.KeyW ? 1 : 0) - (k.KeyS ? 1 : 0);
    const r = (k.KeyD ? 1 : 0) - (k.KeyA ? 1 : 0);
    const len = Math.hypot(f, r) || 1;           // đi chéo không nhanh hơn
    this.controls.moveForward((f / len) * SPEED * dt);
    this.controls.moveRight((r / len) * SPEED * dt);

    const p = this.camera.position;
    if (k.Space && p.y <= EYE) this.vy = JUMP;
    this.vy -= GRAVITY * dt;
    p.y += this.vy * dt;
    if (p.y <= EYE) { p.y = EYE; this.vy = 0; }
    p.x = Math.max(-LIMIT, Math.min(LIMIT, p.x));
    p.z = Math.max(-LIMIT, Math.min(LIMIT, p.z));
  }
}
