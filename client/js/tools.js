// Thanh công cụ. Mỗi công cụ nói nó làm gì khi bấm lên ô đất (tile) hoặc lên con vật (animal).
// Tên hiển thị lấy từ i18n: tool.<id>. Icon: assets/icons/<icon>.png.
// Thêm công cụ = thêm một dòng; server phải có action cùng tên.
export const TOOLS = [
  { id: 'hoe', icon: 'hoe', tile: { action: 'hoe' } },
  { id: 'seed_corn', icon: 'seed_corn', tile: { action: 'plant', crop: 'corn' } },
  { id: 'watering_can', icon: 'watering_can', tile: { action: 'water' } },
  { id: 'hand', icon: 'hand', tile: { action: 'harvest' }, animal: { action: 'collect' } },
  { id: 'feed', icon: 'feed', animal: { action: 'feed' } },
];
