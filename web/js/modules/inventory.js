import { escapeHtml } from "../ui.js";

export function renderInventory(container) {
  container.innerHTML = `<div class="page-heading"><div><span class="eyebrow">Catálogo y existencias</span><h2>Inventario</h2><p>El esquema SQL ya está separado en su propio módulo y enlazado con proveedores mediante claves foráneas.</p></div></div>
    <section class="card empty-state"><div><span class="notice-icon" style="margin:auto">▦</span><h2>Base de inventario preparada</h2><p>La migración incluye productos, imágenes externas, costos/precios por moneda, movimientos auditables, reservas y una vista de stock disponible. El siguiente paso de desarrollo será activar las operaciones de catálogo y existencias sin acoplarlas al módulo de Proveedores.</p><span class="pill active">PostgreSQL · esquema inventory</span></div></section>
    <div class="card notice-card"><span class="notice-icon">↔</span><span>Los compromisos se calculan desde reservas activas; pedidos y compras podrán comunicarse con inventario usando IDs y servicios del módulo, manteniendo las transacciones dentro del mismo servidor SQL.</span></div>`;
}
