// Dụng cụ cầm trên tay (viewmodel). Gắn vào camera nên luôn nằm ở góc phải màn hình.
import * as THREE from 'three';
import { loadModel } from './assets.js';

export class ViewModel {
  constructor(camera) {
    this.root = new THREE.Group();
    this.root.position.set(0.35, -0.32, -0.55);   // phải, dưới, trước mắt (m)
    camera.add(this.root);
    this.models = {};
    this.current = null;
    this.swing = 0;                                // > 0 khi đang vung dụng cụ
  }

  async load(manifest, tools) {
    for (const tl of tools) {
      const spec = manifest.held?.[tl.id];
      if (!spec) { this.models[tl.id] = null; continue; }   // ví dụ tay không: không vẽ gì
      this.models[tl.id] = (await loadModel('assets/' + spec.model)) ?? this.fallback(spec.color);
    }
  }

  fallback(color) {
    const g = new THREE.Group();
    const handle = new THREE.Mesh(new THREE.BoxGeometry(0.04, 0.04, 0.4),
      new THREE.MeshStandardMaterial({ color: '#6d4c41' }));
    const head = new THREE.Mesh(new THREE.BoxGeometry(0.12, 0.1, 0.1),
      new THREE.MeshStandardMaterial({ color }));
    head.position.z = -0.22;
    g.add(handle, head);
    return g;
  }

  select(id) {
    if (this.current) this.root.remove(this.current);
    this.current = this.models[id] ?? null;
    if (this.current) this.root.add(this.current);
  }

  use() { this.swing = 1; }

  update(dt, moving, time) {
    this.swing = Math.max(0, this.swing - dt * 4);           // một lần vung mất 0,25 giây
    const bob = moving ? Math.sin(time * 10) * 0.015 : 0;    // lắc nhẹ khi đi bộ
    this.root.rotation.x = -Math.sin(this.swing * Math.PI) * 0.9;
    this.root.position.y = -0.32 + bob;
  }
}
