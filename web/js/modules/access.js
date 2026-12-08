import { api } from "../api.js";
import { escapeHtml, initials, openModal, toast } from "../ui.js";

const moduleLabels = {
  dashboard: "Resumen",
  identity: "Usuarios y accesos",
  providers: "Proveedores",
  inventory: "Inventario",
  sales: "Ventas",
  purchasing: "Compras",
  accounting: "Contabilidad",
  projects: "Proyectos",
};

const actionLabels = {
  read: "Consultar",
  create: "Crear",
  update: "Modificar",
  archive: "Activar / desactivar",
  export: "Exportar",
  approve: "Aprobar",
  receive: "Recibir",
  adjust: "Ajustar",
  cancel: "Anular",
};

export async function renderAccess(container, context) {
  container.innerHTML = '<div class="empty-state"><div><h2>Cargando accesos…</h2></div></div>';
  try {
    const data = await api("/api/access");
    const permissions = new Set(context.permissions);
    const canCreateRole = permissions.has("identity.roles.create");
    const canUpdateRole = permissions.has("identity.roles.update");
    const canCreateUser = permissions.has("identity.users.create");
    const canUpdateUser = permissions.has("identity.users.update");
    const rolesHtml = data.roles.length ? data.roles.map(role => {
      const canEditThisRole = canUpdateRole && !role.is_system &&
        role.permission_codes.every(code => context.isMaster || context.permissions.includes(code));
      return `<div class="role-row">
      <div><strong>${escapeHtml(role.name)} ${role.is_system ? '<span class="pill active">Sistema</span>' : ""}</strong><p>${escapeHtml(role.description || "Sin descripción")} · ${role.permission_codes.length} permisos</p></div>
      ${canEditThisRole ? `<button class="button button-quiet button-small" data-edit-role="${escapeHtml(role.id)}">Editar accesos</button>` : ""}
    </div>`;
    }).join("") : '<p class="muted">Aún no hay roles configurados.</p>';
    const userRows = data.users.length ? data.users.map(user => {
      const active = user.active && user.account_active;
      return `<tr><td><div class="person"><span class="person-avatar">${escapeHtml(initials(user.display_name))}</span><span><strong>${escapeHtml(user.display_name)}</strong><small class="muted" style="display:block;margin-top:3px">${escapeHtml(user.email)}</small></span></div></td>
        <td>${user.is_master ? '<span class="pill active">Administrador maestro</span>' : escapeHtml(user.roles.join(", ") || "Sin rol")}</td>
        <td><span class="pill ${active ? "active" : "inactive"}">${active ? "Activo" : "Inactivo"}</span></td>
        <td>${canUpdateUser && !user.is_master ? `<button class="button button-quiet button-small" data-user-id="${escapeHtml(user.id)}" data-next-active="${active ? "false" : "true"}">${active ? "Desactivar" : "Activar"}</button>` : ""}</td></tr>`;
    }).join("") : '<tr><td colspan="4" class="table-empty">No hay usuarios registrados en esta empresa.</td></tr>';

    container.innerHTML = `<div class="page-heading"><div><span class="eyebrow">Seguridad y organización</span><h2>Usuarios y accesos</h2><p>La jerarquía se define por roles y permisos seleccionables de módulos, submódulos y acciones; no hay rangos numéricos.</p></div></div>
      <div class="access-layout">
        <section class="card"><div class="card-head"><div><h3>Roles de acceso</h3><p>${data.roles.length} roles disponibles para esta empresa</p></div>${canCreateRole ? '<button class="button button-primary button-small" data-new-role>＋ Crear rol</button>' : ""}</div>
          <div class="role-list">${rolesHtml}</div>
        </section>
        <section class="card table-card"><div class="table-head"><div><h3>Usuarios</h3><p>${data.users.length} cuentas asociadas a esta empresa</p></div>${canCreateUser ? '<button class="button button-primary button-small" data-new-user>＋ Crear usuario</button>' : ""}</div>
          <div class="table-scroll"><table><thead><tr><th>Usuario</th><th>Roles / nivel de acceso</th><th>Estado</th><th>Acciones</th></tr></thead><tbody>${userRows}</tbody></table></div>
        </section>
      </div>
      <div class="card notice-card"><span class="notice-icon">✓</span><span>El administrador maestro conserva acceso total. Los demás usuarios solo reciben permisos incluidos en su propio alcance. Las acciones de aprobación se asignan explícitamente por rol y no dependen de un número jerárquico.</span></div>`;

    container.querySelector("[data-new-role]")?.addEventListener("click", () => openRoleForm(null, data, context));
    container.querySelectorAll("[data-edit-role]").forEach(button => button.addEventListener("click", () => {
      const role = data.roles.find(item => item.id === button.dataset.editRole);
      if (role) openRoleForm(role, data, context);
    }));
    container.querySelector("[data-new-user]")?.addEventListener("click", () => openUserForm(data, context));
    container.querySelectorAll("[data-user-id]").forEach(button => button.addEventListener("click", async () => {
      try {
        await api(`/api/users/${button.dataset.userId}/active`, {
          method: "PATCH",
          body: { active: button.dataset.nextActive === "true" },
        });
        toast(button.dataset.nextActive === "true" ? "Acceso de usuario activado." : "Acceso de usuario desactivado.");
        await renderAccess(container, context);
      } catch (error) {
        toast(error.message);
      }
    }));
  } catch (error) {
    container.innerHTML = `<div class="card empty-state"><div><h2>No se pudo cargar la configuración</h2><p>${escapeHtml(error.message)}</p></div></div>`;
  }
}

function permissionGroups(permissions, selectedCodes) {
  const allowed = permissions;
  const groups = new Map();
  allowed.forEach(permission => {
    if (!groups.has(permission.module)) groups.set(permission.module, new Map());
    const submodules = groups.get(permission.module);
    if (!submodules.has(permission.submodule)) submodules.set(permission.submodule, []);
    submodules.get(permission.submodule).push(permission);
  });
  return Array.from(groups.entries()).map(([module, submodules]) => `<section class="permission-group">
    <h4>${escapeHtml(moduleLabels[module] || module)}</h4>
    ${Array.from(submodules.entries()).map(([submodule, items]) => `<div class="permission-subgroup"><strong>${escapeHtml(submodule)}</strong>
      ${items.map(permission => `<label class="permission-check"><input type="checkbox" name="permission_codes" value="${escapeHtml(permission.code)}" ${selectedCodes.has(permission.code) ? "checked" : ""}><span>${escapeHtml(permission.label)} <small class="muted">(${escapeHtml(actionLabels[permission.action] || permission.action)})</small></span></label>`).join("")}
    </div>`).join("")}
  </section>`).join("");
}

function openRoleForm(role, data, context) {
  const availablePermissions = data.permissions.filter(permission =>
    context.isMaster || context.permissions.includes(permission.code)
  );
  const selected = new Set(role ? role.permission_codes : []);
  const body = `<div class="form-grid">
    <label class="field"><span>Nombre del rol</span><input name="name" required maxlength="80" value="${escapeHtml(role ? role.name : "")}" placeholder="Ej. Compras"></label>
    <label class="field"><span>Descripción</span><input name="description" maxlength="240" value="${escapeHtml(role ? role.description : "")}" placeholder="Responsabilidades y alcance"></label>
    <div class="field span-2"><span>Accesos permitidos por módulo y submódulo</span><p class="muted" style="margin:0;font-size:10px">Selecciona acciones concretas. Puedes volver a editar estos accesos cuando cambien las responsabilidades.</p></div>
    <div class="permission-groups span-2">${permissionGroups(availablePermissions, selected)}</div>
  </div>`;
  openModal(
    role ? "Editar rol y accesos" : "Crear rol de acceso",
    "Los permisos se comparten por rol dentro de esta empresa.",
    body,
    async formData => {
      const payload = {
        name: formData.get("name"),
        description: formData.get("description"),
        permission_codes: formData.getAll("permission_codes"),
      };
      if (role) {
        await api(`/api/roles/${role.id}`, { method: "PUT", body: payload });
        toast("Rol actualizado.");
      } else {
        await api("/api/roles", { method: "POST", body: payload });
        toast("Rol creado.");
      }
      await renderAccess(document.getElementById("pageContent"), context);
      return true;
    },
  );
}

function openUserForm(data, context) {
  const roles = data.roles.filter(role =>
    role.active &&
    (context.isMaster || (!role.is_system && role.permission_codes.every(code => context.permissions.includes(code))))
  );
  const roleOptions = roles.map(role => `<label class="permission-check"><input type="checkbox" name="role_ids" value="${escapeHtml(role.id)}"><span>${escapeHtml(role.name)} <small class="muted">${role.permission_codes.length} permisos</small></span></label>`).join("");
  const body = `<div class="form-grid">
    <label class="field"><span>Nombre completo</span><input name="name" required maxlength="120" placeholder="Nombre y apellido"></label>
    <label class="field"><span>Correo electrónico</span><input name="email" type="email" required maxlength="254" placeholder="persona@empresa.com"></label>
    <label class="field span-2"><span>Contraseña inicial</span><input name="password" type="password" minlength="12" required autocomplete="new-password"><small class="muted" style="font-size:9px">Mínimo 12 caracteres. Se almacena únicamente como hash.</small></label>
    <div class="field span-2"><span>Roles asignados</span><div class="permission-groups">${roleOptions || '<p class="muted">Crea primero un rol de acceso.</p>'}</div></div>
  </div>`;
  openModal(
    "Crear usuario",
    "El usuario solo podrá acceder a los módulos incluidos en sus roles.",
    body,
    async formData => {
      const payload = {
        name: formData.get("name"),
        email: formData.get("email"),
        password: formData.get("password"),
        role_ids: formData.getAll("role_ids"),
      };
      await api("/api/users", { method: "POST", body: payload });
      toast("Usuario creado con los roles seleccionados.");
      await renderAccess(document.getElementById("pageContent"), context);
      return true;
    },
  );
}
