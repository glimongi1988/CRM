CREATE SCHEMA IF NOT EXISTS core;
CREATE SCHEMA IF NOT EXISTS identity;
CREATE SCHEMA IF NOT EXISTS providers;
CREATE SCHEMA IF NOT EXISTS inventory;
CREATE SCHEMA IF NOT EXISTS sales;
CREATE SCHEMA IF NOT EXISTS purchasing;
CREATE SCHEMA IF NOT EXISTS audit;

CREATE TABLE core.companies (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    name varchar(120) NOT NULL,
    rif varchar(16) NOT NULL UNIQUE,
    base_currency char(3) NOT NULL DEFAULT 'VES',
    primary_color char(7) NOT NULL DEFAULT '#3C4A91',
    accent_color char(7) NOT NULL DEFAULT '#087C72',
    logo_data bytea,
    logo_mime_type varchar(40),
    active boolean NOT NULL DEFAULT true,
    created_at timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT companies_rif_format CHECK (rif ~ '^[JGVE]-[0-9]{9}$'),
    CONSTRAINT companies_primary_color CHECK (primary_color ~ '^#[0-9A-Fa-f]{6}$'),
    CONSTRAINT companies_accent_color CHECK (accent_color ~ '^#[0-9A-Fa-f]{6}$'),
    CONSTRAINT companies_logo_pair CHECK ((logo_data IS NULL) = (logo_mime_type IS NULL))
);

CREATE UNIQUE INDEX core_companies_name_lower_idx ON core.companies (lower(name));

INSERT INTO core.companies (id, name, rif, base_currency, primary_color, accent_color)
VALUES ('832e4bd7-9e0a-46f7-a8e3-d6c1075c0447', 'LIMZA GROUP, C.A.', 'J-503931205', 'VES', '#3C4A91', '#087C72')
ON CONFLICT (rif) DO NOTHING;

CREATE TABLE identity.permissions (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    code varchar(120) NOT NULL UNIQUE,
    module varchar(40) NOT NULL,
    submodule varchar(60) NOT NULL,
    action varchar(40) NOT NULL,
    label varchar(120) NOT NULL
);

INSERT INTO identity.permissions (code, module, submodule, action, label) VALUES
    ('dashboard.overview.read', 'dashboard', 'overview', 'read', 'Ver resumen'),
    ('identity.access.read', 'identity', 'access', 'read', 'Consultar usuarios, roles y permisos'),
    ('identity.users.create', 'identity', 'users', 'create', 'Crear usuarios'),
    ('identity.users.read', 'identity', 'users', 'read', 'Consultar usuarios'),
    ('identity.users.update', 'identity', 'users', 'update', 'Modificar y activar usuarios'),
    ('identity.roles.create', 'identity', 'roles', 'create', 'Crear roles de acceso'),
    ('identity.roles.read', 'identity', 'roles', 'read', 'Consultar roles y permisos'),
    ('identity.roles.update', 'identity', 'roles', 'update', 'Modificar roles y permisos'),
    ('providers.directory.create', 'providers', 'directory', 'create', 'Crear proveedores'),
    ('providers.directory.read', 'providers', 'directory', 'read', 'Consultar proveedores'),
    ('providers.directory.update', 'providers', 'directory', 'update', 'Modificar proveedores'),
    ('providers.directory.archive', 'providers', 'directory', 'archive', 'Activar o desactivar proveedores'),
    ('providers.directory.export', 'providers', 'directory', 'export', 'Exportar proveedores'),
    ('inventory.catalog.create', 'inventory', 'catalog', 'create', 'Crear productos'),
    ('inventory.catalog.read', 'inventory', 'catalog', 'read', 'Consultar catálogo'),
    ('inventory.catalog.update', 'inventory', 'catalog', 'update', 'Modificar productos'),
    ('inventory.catalog.archive', 'inventory', 'catalog', 'archive', 'Archivar productos'),
    ('inventory.stock.read', 'inventory', 'stock', 'read', 'Consultar existencias'),
    ('inventory.stock.adjust', 'inventory', 'stock', 'adjust', 'Ajustar existencias'),
    ('inventory.reports.export', 'inventory', 'reports', 'export', 'Exportar informes de inventario'),
    ('sales.orders.create', 'sales', 'orders', 'create', 'Crear pedidos de venta'),
    ('sales.orders.read', 'sales', 'orders', 'read', 'Consultar pedidos de venta'),
    ('sales.orders.approve', 'sales', 'orders', 'approve', 'Aprobar pedidos de venta'),
    ('sales.orders.cancel', 'sales', 'orders', 'cancel', 'Anular pedidos de venta'),
    ('purchasing.orders.create', 'purchasing', 'orders', 'create', 'Crear órdenes de compra'),
    ('purchasing.orders.read', 'purchasing', 'orders', 'read', 'Consultar órdenes de compra'),
    ('purchasing.orders.approve', 'purchasing', 'orders', 'approve', 'Aprobar órdenes de compra'),
    ('purchasing.orders.receive', 'purchasing', 'orders', 'receive', 'Registrar recepción de compras'),
    ('accounting.reports.read', 'accounting', 'reports', 'read', 'Consultar informes contables'),
    ('projects.workspace.read', 'projects', 'workspace', 'read', 'Consultar proyectos')
ON CONFLICT (code) DO NOTHING;

CREATE TABLE identity.roles (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    company_id uuid NOT NULL REFERENCES core.companies(id),
    name varchar(80) NOT NULL,
    description varchar(240) NOT NULL DEFAULT '',
    is_system boolean NOT NULL DEFAULT false,
    active boolean NOT NULL DEFAULT true,
    created_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (company_id, id),
    UNIQUE (company_id, name)
);

CREATE TABLE identity.users (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    email varchar(254) NOT NULL,
    display_name varchar(120) NOT NULL,
    password_hash varchar(256) NOT NULL,
    active boolean NOT NULL DEFAULT true,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (email)
);

CREATE TABLE identity.user_companies (
    company_id uuid NOT NULL REFERENCES core.companies(id),
    user_id uuid NOT NULL REFERENCES identity.users(id) ON DELETE CASCADE,
    is_master boolean NOT NULL DEFAULT false,
    active boolean NOT NULL DEFAULT true,
    created_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (company_id, user_id)
);

CREATE TABLE identity.role_permissions (
    company_id uuid NOT NULL,
    role_id uuid NOT NULL,
    permission_id uuid NOT NULL REFERENCES identity.permissions(id),
    PRIMARY KEY (company_id, role_id, permission_id),
    FOREIGN KEY (company_id, role_id) REFERENCES identity.roles(company_id, id) ON DELETE CASCADE
);

CREATE TABLE identity.user_roles (
    company_id uuid NOT NULL,
    user_id uuid NOT NULL,
    role_id uuid NOT NULL,
    PRIMARY KEY (company_id, user_id, role_id),
    FOREIGN KEY (company_id, user_id) REFERENCES identity.user_companies(company_id, user_id) ON DELETE CASCADE,
    FOREIGN KEY (company_id, role_id) REFERENCES identity.roles(company_id, id) ON DELETE CASCADE
);

CREATE TABLE identity.sessions (
    token_hash char(64) PRIMARY KEY,
    company_id uuid NOT NULL,
    user_id uuid NOT NULL,
    csrf_hash char(64) NOT NULL,
    expires_at timestamptz NOT NULL,
    revoked_at timestamptz,
    created_at timestamptz NOT NULL DEFAULT now(),
    last_seen_at timestamptz NOT NULL DEFAULT now(),
    FOREIGN KEY (company_id, user_id) REFERENCES identity.user_companies(company_id, user_id) ON DELETE CASCADE
);

CREATE INDEX identity_sessions_expiry_idx ON identity.sessions (expires_at);
CREATE INDEX identity_user_companies_active_idx ON identity.user_companies (company_id, active);

INSERT INTO identity.roles (company_id, name, description, is_system)
SELECT id, 'Propietario', 'Acceso total a todos los módulos y funciones.', true
FROM core.companies
WHERE rif = 'J-503931205'
ON CONFLICT (company_id, name) DO NOTHING;

INSERT INTO identity.role_permissions (company_id, role_id, permission_id)
SELECT role.company_id, role.id, permission.id
FROM identity.roles AS role
CROSS JOIN identity.permissions AS permission
JOIN core.companies AS company ON company.id = role.company_id
WHERE company.rif = 'J-503931205' AND role.name = 'Propietario'
ON CONFLICT DO NOTHING;

CREATE TABLE providers.suppliers (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    company_id uuid NOT NULL REFERENCES core.companies(id),
    name varchar(160) NOT NULL,
    rif varchar(16) NOT NULL,
    address varchar(240) NOT NULL,
    city varchar(100) NOT NULL,
    state varchar(100) NOT NULL,
    assigned_salesperson_user_id uuid,
    phone varchar(40) NOT NULL DEFAULT '',
    phone_status varchar(10) NOT NULL DEFAULT 'inactive',
    status varchar(10) NOT NULL DEFAULT 'active',
    notes text NOT NULL DEFAULT '',
    created_by_user_id uuid NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (company_id, id),
    UNIQUE (company_id, rif),
    FOREIGN KEY (company_id, assigned_salesperson_user_id) REFERENCES identity.user_companies(company_id, user_id),
    FOREIGN KEY (company_id, created_by_user_id) REFERENCES identity.user_companies(company_id, user_id),
    CONSTRAINT suppliers_rif_format CHECK (rif ~ '^[JGVE]-[0-9]{9}$'),
    CONSTRAINT suppliers_phone_status CHECK (phone_status IN ('active', 'inactive')),
    CONSTRAINT suppliers_status CHECK (status IN ('active', 'inactive')),
    CONSTRAINT suppliers_active_phone_required CHECK (phone_status <> 'active' OR length(trim(phone)) > 0)
);

CREATE INDEX suppliers_company_name_idx ON providers.suppliers (company_id, lower(name));
CREATE INDEX suppliers_company_status_idx ON providers.suppliers (company_id, status);

CREATE TABLE inventory.products (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    company_id uuid NOT NULL REFERENCES core.companies(id),
    code varchar(80) NOT NULL,
    name varchar(180) NOT NULL,
    category varchar(100) NOT NULL,
    subcategory varchar(100) NOT NULL DEFAULT '',
    brand varchar(100) NOT NULL DEFAULT '',
    supplier_id uuid,
    supplier_reference varchar(100) NOT NULL DEFAULT '',
    barcode varchar(100) NOT NULL DEFAULT '',
    unit varchar(40) NOT NULL DEFAULT 'Unidad',
    package_multiple numeric(18, 4) NOT NULL DEFAULT 1 CHECK (package_multiple > 0),
    purchase_cost numeric(18, 4) NOT NULL DEFAULT 0 CHECK (purchase_cost >= 0),
    purchase_currency char(3) NOT NULL DEFAULT 'USD' CHECK (purchase_currency IN ('USD', 'VES')),
    sale_price numeric(18, 4) NOT NULL DEFAULT 0 CHECK (sale_price >= 0),
    sale_currency char(3) NOT NULL DEFAULT 'USD' CHECK (sale_currency IN ('USD', 'VES')),
    stock_on_hand numeric(18, 4) NOT NULL DEFAULT 0 CHECK (stock_on_hand >= 0),
    reorder_point numeric(18, 4) NOT NULL DEFAULT 0 CHECK (reorder_point >= 0),
    description text NOT NULL DEFAULT '',
    active boolean NOT NULL DEFAULT true,
    created_by_user_id uuid NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (company_id, id),
    UNIQUE (company_id, code),
    FOREIGN KEY (company_id, supplier_id) REFERENCES providers.suppliers(company_id, id),
    FOREIGN KEY (company_id, created_by_user_id) REFERENCES identity.user_companies(company_id, user_id)
);

CREATE UNIQUE INDEX inventory_products_company_barcode_idx
    ON inventory.products (company_id, barcode)
    WHERE barcode <> '';
CREATE INDEX inventory_products_company_category_idx
    ON inventory.products (company_id, category, subcategory);

CREATE TABLE inventory.product_images (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    company_id uuid NOT NULL,
    product_id uuid NOT NULL,
    storage_key varchar(500) NOT NULL,
    mime_type varchar(80) NOT NULL,
    byte_size bigint NOT NULL CHECK (byte_size > 0),
    sort_order integer NOT NULL DEFAULT 0,
    created_at timestamptz NOT NULL DEFAULT now(),
    FOREIGN KEY (company_id, product_id) REFERENCES inventory.products(company_id, id) ON DELETE CASCADE
);

CREATE TABLE inventory.stock_movements (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    company_id uuid NOT NULL,
    product_id uuid NOT NULL,
    movement_type varchar(24) NOT NULL,
    quantity_delta numeric(18, 4) NOT NULL CHECK (quantity_delta <> 0),
    previous_stock numeric(18, 4) NOT NULL CHECK (previous_stock >= 0),
    new_stock numeric(18, 4) NOT NULL CHECK (new_stock >= 0),
    source_module varchar(40) NOT NULL DEFAULT 'inventory',
    source_record_id uuid,
    reason varchar(240) NOT NULL,
    created_by_user_id uuid NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    FOREIGN KEY (company_id, product_id) REFERENCES inventory.products(company_id, id),
    FOREIGN KEY (company_id, created_by_user_id) REFERENCES identity.user_companies(company_id, user_id),
    CONSTRAINT stock_movement_type CHECK (movement_type IN ('opening', 'receipt', 'dispatch', 'adjustment', 'return'))
);

CREATE INDEX inventory_stock_movements_product_idx
    ON inventory.stock_movements (company_id, product_id, created_at DESC);

CREATE TABLE inventory.stock_reservations (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    company_id uuid NOT NULL,
    product_id uuid NOT NULL,
    source_module varchar(40) NOT NULL,
    source_record_id uuid NOT NULL,
    quantity numeric(18, 4) NOT NULL CHECK (quantity > 0),
    status varchar(12) NOT NULL DEFAULT 'reserved',
    created_at timestamptz NOT NULL DEFAULT now(),
    released_at timestamptz,
    FOREIGN KEY (company_id, product_id) REFERENCES inventory.products(company_id, id),
    CONSTRAINT stock_reservation_status CHECK (status IN ('reserved', 'released', 'fulfilled'))
);

CREATE INDEX inventory_stock_reservations_active_idx
    ON inventory.stock_reservations (company_id, product_id)
    WHERE status = 'reserved';

CREATE VIEW inventory.product_availability AS
SELECT
    product.company_id,
    product.id AS product_id,
    product.code,
    product.name,
    product.stock_on_hand,
    COALESCE(SUM(reservation.quantity) FILTER (WHERE reservation.status = 'reserved'), 0) AS committed_stock,
    product.stock_on_hand - COALESCE(SUM(reservation.quantity) FILTER (WHERE reservation.status = 'reserved'), 0) AS available_stock
FROM inventory.products AS product
LEFT JOIN inventory.stock_reservations AS reservation
    ON reservation.company_id = product.company_id AND reservation.product_id = product.id
GROUP BY product.company_id, product.id;

CREATE TABLE audit.events (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    company_id uuid NOT NULL REFERENCES core.companies(id),
    actor_user_id uuid,
    module varchar(40) NOT NULL,
    action varchar(80) NOT NULL,
    resource_type varchar(80) NOT NULL,
    resource_id uuid,
    before_data jsonb,
    after_data jsonb,
    created_at timestamptz NOT NULL DEFAULT now(),
    FOREIGN KEY (company_id, actor_user_id) REFERENCES identity.user_companies(company_id, user_id)
);

CREATE INDEX audit_events_company_created_idx ON audit.events (company_id, created_at DESC);
