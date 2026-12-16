// Vẽ lại những gì server gửi về: ô đất, cây, người chơi khác, con vật, mưa.
// Client không tự quyết định luật chơi. Hình dạng từng loại lấy từ assets/manifest.json.
import * as THREE from 'three';
import { loadTexture, loadModel } from './assets.js';

const BASE = 'assets/';

export class WorldView {
  constructor(scene) {
    this.scene = scene;
    this.tiles = new Map();    // "x,z" -> { group, soil, crop, cropKey }
    this.others = new Map();   // id người chơi -> { mesh, tx, ty, tz, ry }
    this.animals = new Map();  // id con vật -> { mesh, products, count, tx, tz, hunger, kind }
    this.rain = null;
    this.objectMeshes = [];
  }

  // Xoá mọi thứ đã vẽ, dùng khi vào lại phòng sau khi mất kết nối
  reset() {
    for (const v of this.tiles.values()) this.scene.remove(v.group);
    for (const o of this.others.values()) this.scene.remove(o.mesh);
    for (const o of this.animals.values()) this.scene.remove(o.mesh, o.products);
    for (const m of this.objectMeshes) this.scene.remove(m);
    this.tiles.clear();
    this.others.clear();
    this.animals.clear();
    this.objectMeshes = [];
    this.setWeather({ rain: false });
  }

  async load(manifest) {
    this.manifest = manifest;
    const tex = manifest.textures;
    const [tilled, wet] = await Promise.all([loadTexture(BASE + tex.soil_tilled), loadTexture(BASE + tex.soil_wet)]);
    this.matTilled = new THREE.MeshStandardMaterial({ map: tilled, color: tilled ? 0xffffff : 0x8b5a2b });
    this.matWet = new THREE.MeshStandardMaterial({ map: wet, color: wet ? 0xffffff : 0x4e3017 });
    this.tileGeo = new THREE.PlaneGeometry(0.96, 0.96);
    this.tileGeo.rotateX(-Math.PI / 2);

    // Tải sẵn model cho mọi loại cây và con vật có trong manifest
    this.cropModels = {};
    for (const [kind, spec] of Object.entries(manifest.crops)) {
      this.cropModels[kind] = await Promise.all(spec.models.map((m) => loadModel(BASE + m)));
    }
    this.objectModels = {};
    for (const [kind, spec] of Object.entries(manifest.objects ?? {})) {
      this.objectModels[kind] = await loadModel(BASE + spec.model);
    }
    this.animalModels = {};
    for (const [kind, spec] of Object.entries(manifest.animals)) {
      this.animalModels[kind] = {
        body: await loadModel(BASE + spec.model),
        product: spec.product ? await loadModel(BASE + spec.product.model) : null,
      };
    }
  }

  // ---------- Ô đất và cây ----------
  makeCrop(kind, stage) {
    const model = this.cropModels[kind]?.[stage];
    if (model) return model.clone();
    const spec = this.manifest.crops[kind] ?? { heights: [0.5], ripe_color: '#e6c229' };
    const h = spec.heights[Math.min(stage, spec.heights.length - 1)];
    const ripe = stage === spec.heights.length - 1;
    const m = new THREE.Mesh(new THREE.BoxGeometry(0.3, h, 0.3),
      new THREE.MeshStandardMaterial({ color: ripe ? spec.ripe_color : '#3c9a3c' }));
    m.position.y = h / 2;
    m.castShadow = true;
    const g = new THREE.Group();
    g.add(m);
    return g;
  }

  setTile(t) {
    const key = `${t.x},${t.z}`;
    let v = this.tiles.get(key);
    if (t.s === 'grass') {                       // trở về cỏ thì xoá
      if (v) { this.scene.remove(v.group); this.tiles.delete(key); }
      return;
    }
    if (!v) {
      const group = new THREE.Group();
      group.position.set(t.x + 0.5, 0, t.z + 0.5);
      const soil = new THREE.Mesh(this.tileGeo, this.matTilled);
      soil.position.y = 0.01;
      soil.receiveShadow = true;
      group.add(soil);
      this.scene.add(group);
      v = { group, soil, crop: null, cropKey: '' };
      this.tiles.set(key, v);
    }
    v.soil.material = t.wet ? this.matWet : this.matTilled;
    const cropKey = t.crop ? `${t.crop.kind}:${t.crop.stage}` : '';
    if (cropKey !== v.cropKey) {
      if (v.crop) v.group.remove(v.crop);
      v.crop = t.crop ? this.makeCrop(t.crop.kind, t.crop.stage) : null;
      if (v.crop) v.group.add(v.crop);
      v.cropKey = cropKey;
    }
  }

  // ---------- Vật cố định (thùng bán hàng...) ----------
  setObjects(list) {
    for (const o of list) {
      const model = this.objectModels[o.kind];
      let mesh;
      if (model) mesh = model.clone();
      else {
        const spec = this.manifest.objects?.[o.kind] ?? { size: [1, 1, 1], color: '#999999' };
        const [w, h, d] = spec.size;
        mesh = new THREE.Mesh(new THREE.BoxGeometry(w, h, d), new THREE.MeshStandardMaterial({ color: spec.color }));
        mesh.position.y = h / 2;
        mesh.castShadow = true;
        const g = new THREE.Group();
        g.add(mesh);
        mesh = g;
      }
      mesh.position.x = o.x;
      mesh.position.z = o.z;
      this.scene.add(mesh);
      this.objectMeshes.push(mesh);
    }
  }

  // ---------- Người chơi khác ----------
  makeLabel(text, y) {
    const c = document.createElement('canvas');
    c.width = 256; c.height = 64;
    const ctx = c.getContext('2d');
    ctx.fillStyle = 'rgba(0,0,0,.5)';
    ctx.fillRect(0, 0, 256, 64);
    ctx.font = 'bold 32px sans-serif';
    ctx.textAlign = 'center';
    ctx.fillStyle = '#fff';
    ctx.fillText(text, 128, 44);
    const s = new THREE.Sprite(new THREE.SpriteMaterial({ map: new THREE.CanvasTexture(c) }));
    s.scale.set(1.2, 0.3, 1);
    s.position.y = y;
    return s;
  }

  makeAvatar(name) {
    const g = new THREE.Group();
    const body = new THREE.Mesh(new THREE.CapsuleGeometry(0.3, 1.0, 4, 8),
      new THREE.MeshStandardMaterial({ color: 0x3f7fbf }));
    body.position.y = 0.8;                       // cao 1.6 m
    body.castShadow = true;
    const nose = new THREE.Mesh(new THREE.BoxGeometry(0.15, 0.15, 0.3),
      new THREE.MeshStandardMaterial({ color: 0xffcc99 }));
    nose.position.set(0, 1.45, -0.3);            // chỉ hướng nhìn (-Z giống camera)
    g.add(body, nose, this.makeLabel(name, 2.0));
    return g;
  }

  setPlayers(list, myId) {
    const seen = new Set();
    for (const p of list) {
      if (p.id === myId) continue;
      seen.add(p.id);
      let o = this.others.get(p.id);
      if (!o) {
        o = { mesh: this.makeAvatar(p.name) };
        o.mesh.position.set(p.x, 0, p.z);
        this.scene.add(o.mesh);
        this.others.set(p.id, o);
      }
      Object.assign(o, { tx: p.x, ty: p.y - 1.7, tz: p.z, ry: p.ry });
    }
    for (const [id, o] of this.others) {
      if (!seen.has(id)) { this.scene.remove(o.mesh); this.others.delete(id); }
    }
  }

  // ---------- Con vật ----------
  makeAnimal(kind) {
    const model = this.animalModels[kind]?.body;
    if (model) return model.clone();
    const spec = this.manifest.animals[kind] ?? { size: [0.4, 0.4, 0.6], color: '#cccccc' };
    const [w, h, d] = spec.size;
    const body = new THREE.Mesh(new THREE.BoxGeometry(w, h, d), new THREE.MeshStandardMaterial({ color: spec.color }));
    body.position.y = h / 2 + 0.1;
    body.castShadow = true;
    const head = new THREE.Mesh(new THREE.BoxGeometry(w * 0.4, h * 0.4, d * 0.3),
      new THREE.MeshStandardMaterial({ color: '#d32f2f' }));
    head.position.set(0, h + 0.15, d / 2 - 0.05);   // đầu ở phía trước (+Z)
    const g = new THREE.Group();
    g.add(body, head);
    return g;
  }

  makeProduct(kind) {
    const model = this.animalModels[kind]?.product;
    if (model) return model.clone();
    const color = this.manifest.animals[kind]?.product?.color ?? '#ffffff';
    const m = new THREE.Mesh(new THREE.SphereGeometry(0.04, 8, 6), new THREE.MeshStandardMaterial({ color }));
    m.scale.y = 1.3;
    m.position.y = 0.05;
    return m;
  }

  setAnimals(list) {
    for (const a of list) {
      let o = this.animals.get(a.id);
      if (!o) {
        const mesh = this.makeAnimal(a.kind);
        mesh.userData.animalId = a.id;           // để raycast biết đang nhắm con nào
        mesh.position.set(a.x, 0, a.z);
        o = { mesh, products: new THREE.Group(), count: 0, kind: a.kind };
        this.scene.add(mesh, o.products);
        this.animals.set(a.id, o);
      }
      Object.assign(o, { tx: a.x, tz: a.z, hunger: a.hunger });
      if (a.products !== o.count) {
        o.products.clear();
        for (let i = 0; i < a.products; i++) {
          const e = this.makeProduct(a.kind);
          e.position.x = 0.12 * i;
          o.products.add(e);
        }
        o.products.position.set(a.x + 0.3, 0, a.z);
        o.count = a.products;
      }
    }
  }

  // ---------- Thời tiết ----------
  setWeather(weather) {
    const on = !!weather.rain;
    if (on && !this.rain) {
      const N = 3000, pos = new Float32Array(N * 3);
      for (let i = 0; i < N; i++) {
        pos[i * 3] = (Math.random() - 0.5) * 60;
        pos[i * 3 + 1] = Math.random() * 25;
        pos[i * 3 + 2] = (Math.random() - 0.5) * 60;
      }
      const geo = new THREE.BufferGeometry();
      geo.setAttribute('position', new THREE.BufferAttribute(pos, 3));
      this.rain = new THREE.Points(geo,
        new THREE.PointsMaterial({ color: 0xaaccff, size: 0.08, transparent: true, opacity: 0.7 }));
      this.scene.add(this.rain);
    } else if (!on && this.rain) {
      this.scene.remove(this.rain);
      this.rain.geometry.dispose();
      this.rain = null;
    }
  }

  // ---------- Mỗi khung hình: làm mượt chuyển động ----------
  update(dt) {
    const k = 1 - Math.exp(-10 * dt);
    for (const o of this.others.values()) {
      const m = o.mesh;
      m.position.x += (o.tx - m.position.x) * k;
      m.position.y += (o.ty - m.position.y) * k;
      m.position.z += (o.tz - m.position.z) * k;
      m.rotation.y = o.ry;
    }
    for (const o of this.animals.values()) {
      const m = o.mesh, dx = o.tx - m.position.x, dz = o.tz - m.position.z;
      if (Math.hypot(dx, dz) > 0.01) m.rotation.y = Math.atan2(dx, dz);   // quay mặt (+Z) theo hướng đi
      m.position.x += dx * k;
      m.position.z += dz * k;
    }
    if (this.rain) {
      const a = this.rain.geometry.attributes.position;
      for (let i = 0; i < a.count; i++) {
        let y = a.getY(i) - 15 * dt;
        if (y < 0) y += 25;
        a.setY(i, y);
      }
      a.needsUpdate = true;
    }
  }
}
