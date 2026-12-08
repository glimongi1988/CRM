let toastTimer;

export function escapeHtml(value) {
  return String(value == null ? "" : value).replace(/[&<>"']/g, character => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"
  }[character]));
}

export function initials(value) {
  return String(value || "?").trim().split(/\s+/).slice(0, 2).map(part => part[0] || "").join("").toUpperCase();
}

export function toast(message) {
  const element = document.getElementById("toast");
  element.textContent = message;
  element.classList.remove("is-hidden");
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => element.classList.add("is-hidden"), 3400);
}

export function openModal(title, subtitle, body, onSubmit) {
  const root = document.getElementById("modalRoot");
  root.innerHTML = `<div class="modal-backdrop" id="modalBackdrop"><section class="modal" role="dialog" aria-modal="true" aria-labelledby="modalTitle"><header class="modal-head"><div><h2 id="modalTitle">${escapeHtml(title)}</h2><p>${escapeHtml(subtitle)}</p></div><button class="icon-button" id="closeModal" type="button" aria-label="Cerrar">×</button></header><form id="modalForm">${body}<div class="modal-actions"><button class="button button-quiet" id="cancelModal" type="button">Cancelar</button><button class="button button-primary" type="submit">Guardar</button></div></form></section></div>`;
  const close = () => { root.innerHTML = ""; };
  root.querySelector("#closeModal").addEventListener("click", close);
  root.querySelector("#cancelModal").addEventListener("click", close);
  root.querySelector("#modalBackdrop").addEventListener("click", event => {
    if (event.target.id === "modalBackdrop") close();
  });
  root.querySelector("#modalForm").addEventListener("submit", async event => {
    event.preventDefault();
    const submit = root.querySelector('[type="submit"]');
    submit.disabled = true;
    try {
      const shouldClose = await onSubmit(new FormData(event.currentTarget));
      if (shouldClose !== false) close();
    } catch (error) {
      toast(error.message || "No se pudo guardar.");
    } finally {
      if (submit.isConnected) submit.disabled = false;
    }
  });
  const firstInput = root.querySelector("input:not([type=hidden]):not([disabled]), select:not([disabled]), textarea:not([disabled])");
  if (firstInput) firstInput.focus();
}
