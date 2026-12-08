# Nexo modular CRM para LIMZA GROUP, C.A.

Esta es la nueva base del proyecto: Flask sirve una aplicación web modular y PostgreSQL conserva los datos de forma relacional. Cada módulo tiene su propio paquete de backend y su propia área de datos; los módulos se integran mediante IDs, permisos y servicios dentro de transacciones SQL. No se crean archivos de base de datos independientes por módulo.

## Módulos incluidos en esta fase

- **Identidad y acceso:** cuentas globales, pertenencia por empresa, roles y permisos por módulo, submódulo y acción. No existe una jerarquía numérica. Las acciones `approve`, `receive`, `adjust` y similares se asignan explícitamente.
- **Proveedores:** alta, edición, búsqueda, filtro, activación/desactivación y exportación CSV. Incluye nombre, RIF, dirección, ciudad, estado, vendedor asignado, teléfono y su estado, y estado del proveedor.
- **Inventario (estructura SQL):** tablas para productos, imágenes externas, costos/precios en USD o VES, existencias, reservas, movimientos y vista de stock disponible. La interfaz operativa de Inventario se implementará después de completar Proveedores.
- **Esquemas reservados:** `sales`, `purchasing` y `audit` para conectar los módulos futuros sin que escriban directamente en las tablas de otros módulos.
- **Empresas:** alta de nuevos espacios vacíos, cambio de empresa y personalización de colores/logo. El mismo usuario maestro queda asociado con acceso total a las empresas que crea.

Cada registro operativo lleva `company_id` o una clave foránea compuesta con la empresa. La sesión fija la empresa activa en el servidor; las rutas no aceptan un `company_id` enviado por el navegador. El administrador maestro inicial conserva todos los permisos.

## Estructura

```text
backend/nexo/
  app.py
  db.py
  security.py
  modules/
    auth/
    identity/
    providers/
database/migrations/
scripts/
web/
  css/
  js/
    modules/
tests/
```

La aplicación anterior `CRM.html` se conserva como prototipo local separado. No migra ni comparte sesiones con este proyecto y contiene credenciales de demostración en texto plano; no la publiques ni la uses con datos reales. Para trabajar con la versión modular utiliza el servidor en `http://localhost:8000`.

## Inicio local en Windows con Docker Desktop

1. Instala Docker Desktop y abre una terminal PowerShell en esta carpeta.
2. Copia la plantilla y edita los valores de desarrollo:

   ```powershell
   Copy-Item .env.example .env
   notepad .env
   ```

   Cambia `POSTGRES_PASSWORD` y `APP_SECRET_KEY` por valores aleatorios. No guardes en `.env` la contraseña del administrador. Activa `COOKIE_SECURE=1` cuando se publique detrás de HTTPS.

3. Inicia PostgreSQL y aplica las migraciones:

   ```powershell
   docker compose up --build -d db
   docker compose run --rm app python scripts/migrate.py
   ```

4. Crea el administrador maestro. El comando pide la contraseña sin mostrarla y almacena únicamente su hash scrypt:

   ```powershell
   docker compose run --rm app python scripts/bootstrap_admin.py
   ```

   El correo inicial está definido en `.env.example`; la empresa y el RIF iniciales se insertan mediante la migración. El comando es idempotente y no restablece una cuenta existente.

5. Inicia la aplicación y abre `http://localhost:8000`:

   ```powershell
   docker compose up --build -d app
   ```

La primera migración crea `LIMZA GROUP, C.A.` con RIF `J-503931205`, moneda base VES, colores iniciales, el rol protegido `Propietario`, el catálogo de permisos y los esquemas SQL. El bootstrap asocia el usuario maestro indicado a esa empresa.

## Pruebas

Con Python 3.12 instalado y dependencias de `requirements.txt` disponibles:

```powershell
$env:PYTHONPATH = "backend"
python -m unittest discover -s tests
```

El workflow [tests.yml](.github/workflows/tests.yml) ejecuta estas pruebas en GitHub Actions en cada `push`, `pull_request` y ejecución manual. Estas pruebas unitarias no necesitan credenciales ni conexión a Supabase; las pruebas de integración futuras deben usar una base de pruebas aislada, no datos reales de producción.

GitHub Pages no puede ejecutar el backend Flask. Para el despliegue elegido, Render alojará Flask y servirá también `web/`; Supabase será PostgreSQL. La cadena `DATABASE_URL` y `APP_SECRET_KEY` se configurarán como variables secretas en Render cuando existan el proyecto y el repositorio. No se deben incluir en el frontend, el repositorio ni los logs de GitHub Actions.

Para inspeccionar las tablas, con PostgreSQL activo:

```powershell
docker compose exec db psql -U nexo_app -d nexo -c "\dn"
```

## Seguridad y alcance

- La contraseña del administrador maestro se ingresa interactivamente durante el bootstrap; no forma parte del proyecto ni de la plantilla `.env`. El prototipo legado `CRM.html` sí conserva una credencial de demostración y no debe publicarse ni usarse con datos reales.
- Los usuarios tienen una identidad global y membresías/roles independientes por empresa. El inicio de sesión pide el RIF de la empresa para fijar el contexto multiempresa.
- La aplicación usa cookies `HttpOnly`, `SameSite=Lax`, token CSRF y permisos comprobados en el servidor. El administrador maestro es la única cuenta que puede conceder permisos fuera de su propio alcance.
- Proveedores se desactivan en vez de borrarse; RIF y asignación de vendedor se validan en backend y SQL.
- Los archivos de imagen no se guardan en la base como blobs; Inventario conserva la clave de almacenamiento para conectar posteriormente un almacenamiento de objetos.
- Este arranque con Docker es una base operativa de desarrollo. Antes de exposición pública se requiere HTTPS, secretos propios, copias de seguridad y política de despliegue/actualización.
