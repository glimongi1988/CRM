import { api, setCsrfToken } from "./api.js";
import { renderAccess } from "./modules/access.js";
import { renderInventory } from "./modules/inventory.js";
import { renderProviders } from "./modules/providers.js";
import { escapeHtml, initials, openModal, toast } from "./ui.js";

const navigation = [
  { id: "dashboard", label: "Resumen", symbol: "◫", permissions: ["dashboard.overview.read"] },
  { id: "access", label: "Usuarios y accesos", symbol: "♙", permissions: ["identity.access.read"] },
  { id: "providers", label: "Proveedores", symbol: "⇄", permissions: ["providers.directory.read"] },
  { id: "inventory", label: "Inventario", symbol: "▦", permissions: ["inventory.catalog.read", "inventory.stock.read"] },
  { id: "sales", label: "Ventas", symbol: "↗", permissions: ["sales.orders.read", "sales.orders.create", "sales.orders.approve"] },
  { id: "purchasing", label: "Compras", symbol: "⇅", permissions: ["purchasing.orders.read", "purchasing.orders.create", "purchasing.orders.approve"] },
  { id: "accounting", label: "Contabilidad", symbol: "◉", permissions: ["accounting.reports.read"] },
  { id: "projects", label: "Proyectos", symbol: "▤", permissions: ["projects.workspace.read"] },
];

const loginView = document.getElementById("loginView");
const appShell = document.getElementById("appShell");
const pageContent = document.getElementById("pageContent");
const loginForm = document.getElementById("loginForm");
let currentSession = null;
let activePage = "dashboard";

function permittedItems() {
  const permissions = new Set(currentSession.permissions);
  return navigation.filter(item => item.permissions.some(code => permissions.has(code)));
}

function showLogin() {
  currentSession = null;
  appShell.classList.add("is-hidden");
  loginView.classList.remove("is-hidden");
  document.querySelector('[name="password"]').value = "";
  document.querySelector('[name="password"]').focus();
}

function showApp(sessionData) {
  currentSession = sessionData;
  setCsrfToken(sessionData.csrf_token);
  loginView.classList.add("is-hidden");
  appShell.classList.remove("is-hidden");
  document.getElementById("companyName").textContent = sessionData.company.name;
  document.getElementById("companyRif").textContent = sessionData.company.rif;
  document.getElementById("topCompanyName").textContent = sessionData.company.name;
  document.documentElement.style.setProperty("--primary", sessionData.company.primary_color);
  document.documentElement.style.setProperty("--primary-dark", `color-mix(in srgb, ${sessionData.company.primary_color} 76%, #101624)`);
  document.documentElement.style.setProperty("--primary-container", `color-mix(in srgb, ${sessionData.company.primary_color} 13%, white)`);
  document.documentElement.style.setProperty("--teal", sessionData.company.accent_color);
  document.documentElement.style.setProperty("--teal-container", `color-mix(in srgb, ${sessionData.company.accent_color} 15%, white)`);
  const companyAvatar = document.getElementById("companyAvatar");
  companyAvatar.style.background = sessionData.company.primary_color;
  companyAvatar.innerHTML = sessionData.company.logo_available
    ? `<img src="/api/companies/${encodeURIComponent(sessionData.company.id)}/logo" alt="">`
    : escapeHtml(initials(sessionData.company.name).slice(0, 1));
  document.getElementById("userName").textContent = sessionData.user.name;
  document.getElementById("userEmail").textContent = sessionData.user.email;
  document.getElementById("userAvatar").textContent = initials(sessionData.user.name);
  document.getElementById("masterBadge").classList.toggle("is-hidden", !sessionData.user.is_master);
  const accessible = permittedItems();
  if (!accessible.some(item => item.id === activePage)) activePage = accessible[0]?.id || "dashboard";
  renderNavigation();
  renderPage();
}

function renderNavigation() {
  const nav = document.getElementById("mainNav");
  nav.innerHTML = permittedItems().map(item => `<button class="nav-item ${activePage === item.id ? "active" : ""}" type="button" data-page="${item.id}"><span class="nav-symbol" aria-hidden="true">${item.symbol}</span><span>${item.label}</span></button>`).join("");
  nav.querySelectorAll("[data-page]").forEach(button => button.addEventListener("click", () => {
    activePage = button.dataset.page;
    document.getElementById("sidebar").classList.remove("is-open");
    renderNavigation();
    renderPage();
  }));
  const active = navigation.find(item => item.id === activePage);
  document.getElementById("pageTitle").textContent = active ? active.label : "Resumen";
}

function renderDashboard(container) {
  const available = permittedItems();
  container.innerHTML = `<div class="page-heading"><div><span class="eyebrow">Espacio de trabajo</span><h2>Hola, ${escapeHtml(currentSession.user.name.split(" ")[0])}</h2><p>Tu empresa está organizada por módulos independientes con acceso definido por roles.</p></div></div>
    <div class="stats-grid">
      <article class="card stat-card"><div class="stat-label">Módulos disponibles</div><div class="stat-value">${available.length}</div><div class="stat-foot">Según tus permisos</div></article>
      <article class="card stat-card"><div class="stat-label">Empresa activa</div><div class="stat-value" style="font-size:17px">${escapeHtml(currentSession.company.name)}</div><div class="stat-foot">${escapeHtml(currentSession.company.rif)}</div></article>
      <article class="card stat-card"><div class="stat-label">Modelo de acceso</div><div class="stat-value" style="font-size:17px">Por permisos</div><div class="stat-foot">Sin jerarquías numéricas</div></article>
      <article class="card stat-card"><div class="stat-label">Base SQL</div><div class="stat-value" style="font-size:17px">PostgreSQL</div><div class="stat-foot">Esquemas por módulo</div></article>
    </div>
    <section class="card"><div class="card-head"><div><h3>Inicio operativo</h3><p>Elige una sección desde la navegación.</p></div></div><div class="role-list">${available.filter(item => item.id !== "dashboard").map(item => `<div class="role-row"><strong>${item.symbol} &nbsp; ${item.label}</strong><button class="button button-quiet button-small" data-open-page="${item.id}">Abrir →</button></div>`).join("") || '<p class="muted">No hay otros módulos asignados a esta cuenta.</p>'}</div></section>`;
  container.querySelectorAll("[data-open-page]").forEach(button => button.addEventListener("click", () => {
    activePage = button.dataset.openPage;
    renderNavigation();
    renderPage();
  }));
}

function renderPlaceholder(module, container) {
  const message = {
    sales: "El módulo de Ventas se conectará a productos y reservas a través de sus servicios, sin escribir directamente en las tablas de Inventario.",
    purchasing: "Las compras utilizarán el directorio de Proveedores y registrarán recepciones mediante el servicio del módulo de Inventario.",
    accounting: "La Contabilidad tendrá su propio esquema y recibirá eventos confirmados de los módulos operativos.",
    projects: "Los proyectos conservarán sus datos y permisos en un módulo independiente.",
  }[module] || "Este módulo se habilitará en una fase posterior.";
  container.innerHTML = `<div class="page-heading"><div><span class="eyebrow">Módulo independiente</span><h2>${navigation.find(item => item.id === module)?.label || "Módulo"}</h2><p>${message}</p></div></div><section class="card empty-state"><div><span class="notice-icon" style="margin:auto">◌</span><h2>Espacio modular preparado</h2><p>El código y los datos se añaden dentro de su módulo y se integran mediante permisos y servicios explícitos.</p></div></section>`;
}

function renderPage() {
  const context = {
    user: currentSession.user,
    company: currentSession.company,
    permissions: currentSession.permissions,
    isMaster: currentSession.user.is_master,
  };
  const page = document.createElement("div");
  pageContent.replaceChildren(page);
  if (activePage === "dashboard") renderDashboard(page);
  else if (activePage === "access") renderAccess(page, context);
  else if (activePage === "providers") renderProviders(page, context);
  else if (activePage === "inventory") renderInventory(page);
  else renderPlaceholder(activePage, page);
  pageContent.focus({ preventScroll: true });
}

function readLogo(file) {
  if (!file || !file.size) return Promise.resolve(null);
  if (!["image/png", "image/jpeg", "image/webp", "image/gif"].includes(file.type)) {
    return Promise.reject(new Error("El logo debe ser PNG, JPG, WEBP o GIF."));
  }
  if (file.size > 256 * 1024) return Promise.reject(new Error("El logo debe pesar como máximo 256 KB."));
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onerror = () => reject(new Error("No se pudo leer el logo."));
    reader.onload = () => resolve({
      logo_data: String(reader.result).split(",")[1],
      logo_mime_type: file.type,
    });
    reader.readAsDataURL(file);
  });
}

async function openCompanySwitcher() {
  try {
    const result = await api("/api/companies");
    const companies = result.companies;
    const body = `<div class="form-grid"><label class="field span-2"><span>Empresa</span><select name="rif" required>${companies.map(company => `<option value="${escapeHtml(company.rif)}" ${company.id === result.active_company_id ? "selected" : ""}>${escapeHtml(company.name)} · ${escapeHtml(company.rif)}</option>`).join("")}</select></label></div>
      ${currentSession.user.is_master ? '<div class="modal-actions" style="justify-content:flex-start"><button class="button button-secondary" type="button" data-create-company>＋ Crear empresa</button><button class="button button-quiet" type="button" data-company-branding>Colores y logo</button></div>' : ""}`;
    openModal("Cambiar empresa", "Solo verás las empresas a las que pertenece tu cuenta.", body, async data => {
      const sessionData = await api("/api/session/company", { method: "POST", body: { rif: data.get("rif") } });
      showApp(sessionData);
      toast(`Empresa activa: ${sessionData.company.name}`);
      return true;
    });
    document.querySelector("[data-create-company]")?.addEventListener("click", openCompanyForm);
    document.querySelector("[data-company-branding]")?.addEventListener("click", openCompanyBrandingForm);
  } catch (error) {
    toast(error.message);
  }
}

function openCompanyForm() {
  const body = `<div class="form-grid">
    <label class="field span-2"><span>Nombre de la empresa</span><input name="name" required maxlength="120" placeholder="Razón social"></label>
    <label class="field span-2"><span>RIF</span><input name="rif" required maxlength="18" placeholder="J-123456789"></label>
    <label class="field"><span>Moneda base</span><select name="base_currency"><option value="VES">VES</option><option value="USD">USD</option></select></label>
    <label class="field"><span>Logo (PNG/JPG/WEBP/GIF; máximo 256 KB)</span><input name="logo" type="file" accept="image/png,image/jpeg,image/webp,image/gif"></label>
    <label class="field"><span>Color principal</span><input name="primary_color" type="color" value="#3C4A91"></label>
    <label class="field"><span>Color de acento</span><input name="accent_color" type="color" value="#087C72"></label>
  </div>`;
  openModal("Crear empresa", "Se abrirá un espacio vacío, aislado y con el administrador maestro.", body, async data => {
    const logo = await readLogo(data.get("logo"));
    const payload = {
      name: data.get("name"),
      rif: data.get("rif"),
      base_currency: data.get("base_currency"),
      primary_color: data.get("primary_color"),
      accent_color: data.get("accent_color"),
      ...(logo || {}),
    };
    const company = await api("/api/companies", { method: "POST", body: payload });
    try {
      const sessionData = await api("/api/session/company", { method: "POST", body: { rif: company.rif } });
      showApp(sessionData);
      toast("Empresa creada con catálogo y operaciones vacíos.");
    } catch (error) {
      toast(`Empresa creada. No se pudo activar: ${error.message} Puedes cambiar a ella desde el selector.`);
    }
    return true;
  });
}

function openCompanyBrandingForm() {
  const company = currentSession.company;
  const body = `<div class="form-grid">
    <label class="field"><span>Color principal</span><input name="primary_color" type="color" value="${escapeHtml(company.primary_color)}"></label>
    <label class="field"><span>Color de acento</span><input name="accent_color" type="color" value="${escapeHtml(company.accent_color)}"></label>
    <label class="field span-2"><span>Logo (PNG/JPG/WEBP/GIF; máximo 256 KB)</span><input name="logo" type="file" accept="image/png,image/jpeg,image/webp,image/gif"></label>
    ${company.logo_available ? '<label class="permission-check span-2"><input name="remove_logo" type="checkbox" value="true"><span>Quitar el logo actual</span></label>' : ""}
  </div>`;
  openModal("Identidad de la empresa", "Personaliza los colores y el logo del espacio activo.", body, async data => {
    const logo = await readLogo(data.get("logo"));
    const result = await api("/api/companies/branding", {
      method: "PATCH",
      body: {
        primary_color: data.get("primary_color"),
        accent_color: data.get("accent_color"),
        remove_logo: data.get("remove_logo") === "true",
        ...(logo || {}),
      },
    });
    showApp({ ...currentSession, company: { ...currentSession.company, ...result } });
    toast("Identidad de empresa actualizada.");
    return true;
  });
}

loginForm.addEventListener("submit", async event => {
  event.preventDefault();
  const data = new FormData(loginForm);
  const error = document.getElementById("loginError");
  const submit = loginForm.querySelector('[type="submit"]');
  error.textContent = "";
  submit.disabled = true;
  try {
    const result = await api("/api/auth/login", {
      method: "POST",
      body: {
        email: data.get("email"),
        company_rif: data.get("company_rif"),
        password: data.get("password"),
      },
    });
    showApp(result);
  } catch (loginError) {
    error.textContent = loginError.message || "No se pudo iniciar sesión.";
  } finally {
    submit.disabled = false;
  }
});

document.getElementById("logoutButton").addEventListener("click", async () => {
  try {
    await api("/api/auth/logout", { method: "POST", body: {} });
  } catch (error) {
    toast(error.message);
  } finally {
    setCsrfToken("");
    showLogin();
  }
});

document.getElementById("menuToggle").addEventListener("click", () => {
  document.getElementById("sidebar").classList.toggle("is-open");
});
document.getElementById("companySwitcher").addEventListener("click", openCompanySwitcher);

async function restoreSession() {
  try {
    showApp(await api("/api/session"));
  } catch (error) {
    if (error.message !== "Inicia sesión para continuar.") toast(error.message);
    showLogin();
  }
}

restoreSession();
