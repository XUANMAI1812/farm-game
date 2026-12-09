// Đa ngôn ngữ. Chọn ngôn ngữ bằng ?lang=vi hoặc localStorage 'lang'; mặc định tiếng Anh.
// Thêm ngôn ngữ = thêm file lang/<mã>.json với cùng các khoá như en.json.
let dict = {};

export function currentLang() {
  return new URLSearchParams(location.search).get('lang') || localStorage.getItem('lang') || 'en';
}

export async function loadLang(code = currentLang()) {
  for (const c of [code, 'en']) {                 // thiếu file thì quay về tiếng Anh
    try {
      const res = await fetch(`lang/${c}.json`);
      if (res.ok) {
        dict = await res.json();
        document.documentElement.lang = c;
        return c;
      }
    } catch { /* thử ngôn ngữ tiếp theo */ }
  }
  return 'en';
}

// t('msg.planted', { crop: 'corn' }) -> "Planted corn".
// Giá trị tham số cũng được dịch nếu có khoá "<tên>.<giá trị>", ví dụ crop.corn.
export function t(key, params = {}) {
  let s = dict[key] ?? key;
  for (const [k, v] of Object.entries(params)) {
    s = s.replaceAll(`{${k}}`, dict[`${k}.${v}`] ?? v);
  }
  return s;
}

// Dịch các phần tử HTML có data-i18n / data-i18n-placeholder
export function applyDom(root = document) {
  root.querySelectorAll('[data-i18n]').forEach((el) => { el.textContent = t(el.dataset.i18n); });
  root.querySelectorAll('[data-i18n-placeholder]').forEach((el) => { el.placeholder = t(el.dataset.i18nPlaceholder); });
}
