import { api } from "../api.js";
import { escapeHtml, openModal, toast } from "../ui.js";

const stateLabels = { active: "Activo", inactive: "Inactivo" };

function providerRows(providers, permissions) {
  if (!providers.length) {
    return '<tr><td class="table-empty" colspan="7">No hay proveedores para mostrar. Registra el primero para comenzar.</td></tr>';
  }
  return providers.map(provider => {
    const statusClass = provider.status === "active" ? "active" : "inactive";
    const phoneClass = provider.phone_status === "active" ? "active" : "inactive";
    return `<tr>
      <td><div class="person"><span class="person-avatar">${escapeHtml(provider.name.slice(0, 1).toUpperCase())}</span><span><strong>${escapeHtml(provider.name)}</strong><small class="muted" style="display:block;margin-top:3px">${escapeHtml(provider.rif)}</small></span></div></td>
      <td>${escapeHtml(provider.city)}, ${escapeHtml(provider.state)}</td>
      <td>${escapeHtml(provider.assigned_salesperson || "Sin asignar")}</td>
      <td>${escapeHtml(provider.address)}</td>
      <td>${escapeHtml(provider.phone || "—")}<small style="display:block;margin-top:3px"><span class="pill ${phoneClass}">Teléfono ${stateLabels[provider.phone_status]}</span></small></td>
      <td><span class="pill ${statusClass}">${stateLabels[provider.status]}</span></td>
      <td><div class="inventory-actions">
        ${permissions.has("providers.directory.update") ? `<button class="button button-secondary button-small" data-edit-provider="${escapeHtml(provider.id)}">Editar</button>` : ""}
        ${permissions.has("providers.directory.archive") ? `<button class="button button-quiet button-small" data-toggle-provider="${escapeHtml(provider.id)}" data-next-status="${provider.status === "active" ? "inactive" : "active"}">${provider.status === "active" ? "Desactivar" : "Activar"}</button>` : ""}
      </div></td>
    </tr>`;
  }).join("");
}

export async function renderProviders(container, context) {
  container.innerHTML = '<div class="empty-state"><div><h2>Cargando proveedores…</h2></div></div>';
  try {
    const [providerResult, assigneeResult] = await Promise.all([
      api("/api/providers"),
      api("/api/providers/assignees")
    ]);
    const permissions = new Set(context.permissions);
    let providers = providerResult.providers;
    const assignees = assigneeResult.users;
    const activeCount = providers.filter(provider => provider.status === "active").length;
    const phoneCount = providers.filter(provider => provider.phone_status === "active").length;
    container.innerHTML = `<div class="page-heading"><div><span class="eyebrow">Directorio comercial</span><h2>Proveedores</h2><p>Centraliza los datos fiscales, comerciales y de contacto de LIMZA GROUP, C.A.</p></div><div class="welcome-actions">
      ${permissions.has("providers.directory.export") ? '<a class="button button-secondary" href="/api/providers/export.csv">Exportar CSV</a>' : ""}
      ${permissions.has("providers.directory.create") ? '<button class="button button-primary" data-new-provider>＋ Nuevo proveedor</button>' : ""}
    </div></div>
    <div class="stats-grid">
      <article class="card stat-card"><div class="stat-label">Proveedores registrados</div><div class="stat-value">${providers.length}</div><div class="stat-foot">En esta empresa</div></article>
      <article class="card stat-card"><div class="stat-label">Proveedores activos</div><div class="stat-value">${activeCount}</div><div class="stat-foot">Disponibles para compras</div></article>
      <article class="card stat-card"><div class="stat-label">Teléfonos activos</div><div class="stat-value">${phoneCount}</div><div class="stat-foot">Contactos confirmados</div></article>
      <article class="card stat-card"><div class="stat-label">Vendedores asignados</div><div class="stat-value">${new Set(providers.map(provider => provider.assigned_salesperson_user_id).filter(Boolean)).size}</div><div class="stat-foot">Responsables comerciales</div></article>
    </div>
    <section class="card table-card"><div class="table-head"><div><h3>Directorio de proveedores</h3><p>RIF único por empresa · datos aislados por compañía</p></div></div>
      <div class="table-tools"><input id="providerSearch" class="search-box" type="search" placeholder="Buscar por nombre, RIF, ciudad, teléfono o vendedor" aria-label="Buscar proveedores"><select id="providerStatus" class="filter-select" aria-label="Filtrar por estado"><option value="all">Todos los estados</option><option value="active">Activos</option><option value="inactive">Inactivos</option></select></div>
      <div class="table-scroll"><table><thead><tr><th>Proveedor / RIF</th><th>Ciudad / estado</th><th>Vendedor asignado</th><th>Dirección</th><th>Teléfono</th><th>Estado</th><th>Acciones</th></tr></thead><tbody id="providerRows">${providerRows(providers, permissions)}</tbody></table></div>
    </section>
    <div class="card notice-card"><span class="notice-icon">i</span><span>El RIF se normaliza al formato venezolano y no puede duplicarse dentro de LIMZA GROUP. La desactivación conserva el historial y no elimina registros.</span></div>`;

    const refresh = async (rebuild = false) => {
      if (rebuild) {
        await renderProviders(container, context);
        return;
      }
      const params = new URLSearchParams({
        search: container.querySelector("#providerSearch").value.trim(),
        status: container.querySelector("#providerStatus").value,
      });
      const result = await api(`/api/providers?${params.toString()}`);
      providers = result.providers;
      container.querySelector("#providerRows").innerHTML = providerRows(providers, permissions);
    };
    let searchTimer;
    container.querySelector("#providerSearch").addEventListener("input", () => {
      clearTimeout(searchTimer);
      searchTimer = setTimeout(() => refresh().catch(error => toast(error.message)), 220);
    });
    container.querySelector("#providerStatus").addEventListener("change", () => refresh().catch(error => toast(error.message)));
    container.querySelector("[data-new-provider]")?.addEventListener("click", () => openProviderForm(null, assignees, refresh));
    container.querySelector("#providerRows").addEventListener("click", async event => {
      const button = event.target.closest("button");
      if (!button) return;
      const provider = providers.find(item => item.id === button.dataset.editProvider || item.id === button.dataset.toggleProvider);
      if (!provider) return;
      if (button.dataset.editProvider) {
        openProviderForm(provider, assignees, refresh);
      } else if (button.dataset.toggleProvider) {
        try {
          await api(`/api/providers/${provider.id}/status`, { method: "PATCH", body: { status: button.dataset.nextStatus } });
          toast(button.dataset.nextStatus === "active" ? "Proveedor activado." : "Proveedor desactivado.");
          await renderProviders(container, context);
        } catch (error) {
          toast(error.message);
        }
      }
    });
  } catch (error) {
    container.innerHTML = `<div class="card empty-state"><div><h2>No se pudo cargar el directorio</h2><p>${escapeHtml(error.message)}</p></div></div>`;
  }
}

function openProviderForm(provider, assignees, refresh) {
  const value = provider || {};
  const selectedAssignee = value.assigned_salesperson_user_id || "";
  const body = `<div class="form-grid">
    <label class="field"><span>Nombre del proveedor</span><input name="name" required maxlength="160" value="${escapeHtml(value.name)}" placeholder="Razón social"></label>
    <label class="field"><span>RIF</span><input name="rif" required maxlength="18" value="${escapeHtml(value.rif)}" placeholder="J-123456789"></label>
    <label class="field span-2"><span>Dirección</span><input name="address" required maxlength="240" value="${escapeHtml(value.address)}"></label>
    <label class="field"><span>Ciudad</span><input name="city" required maxlength="100" value="${escapeHtml(value.city)}"></label>
    <label class="field"><span>Estado</span><input name="state" required maxlength="100" value="${escapeHtml(value.state)}"></label>
    <label class="field"><span>Vendedor asignado</span><select name="assigned_salesperson_user_id"><option value="">Sin asignar</option>${assignees.map(user => `<option value="${escapeHtml(user.id)}" ${selectedAssignee === user.id ? "selected" : ""}>${escapeHtml(user.display_name)} · ${escapeHtml(user.email)}</option>`).join("")}</select></label>
    <label class="field"><span>Teléfono</span><input name="phone" type="tel" maxlength="40" value="${escapeHtml(value.phone)}" placeholder="+58 212 555 0000"></label>
    <label class="field"><span>Estado del teléfono</span><select name="phone_status"><option value="inactive" ${value.phone_status !== "active" ? "selected" : ""}>Inactivo / sin verificar</option><option value="active" ${value.phone_status === "active" ? "selected" : ""}>Activo</option></select></label>
    <label class="field"><span>Estado del proveedor</span><select name="status"><option value="active" ${value.status !== "inactive" ? "selected" : ""}>Activo</option><option value="inactive" ${value.status === "inactive" ? "selected" : ""}>Inactivo</option></select></label>
    <label class="field span-2"><span>Notas (opcional)</span><textarea name="notes" maxlength="2000" placeholder="Condiciones comerciales, horario o información adicional">${escapeHtml(value.notes)}</textarea></label>
  </div>`;
  openModal(
    provider ? "Editar proveedor" : "Registrar proveedor",
    "Los datos se guardan en el módulo de Proveedores de la empresa activa.",
    body,
    async data => {
      const payload = {
        name: data.get("name"),
        rif: data.get("rif"),
        address: data.get("address"),
        city: data.get("city"),
        state: data.get("state"),
        assigned_salesperson_user_id: data.get("assigned_salesperson_user_id") || null,
        phone: data.get("phone"),
        phone_status: data.get("phone_status"),
        status: data.get("status"),
        notes: data.get("notes"),
      };
      if (provider) {
        await api(`/api/providers/${provider.id}`, { method: "PUT", body: payload });
        toast("Proveedor actualizado.");
      } else {
        await api("/api/providers", { method: "POST", body: payload });
        toast("Proveedor registrado.");
      }
      await refresh(true);
      return true;
    },
  );
}
